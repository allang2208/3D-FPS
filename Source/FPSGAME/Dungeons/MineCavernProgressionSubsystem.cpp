#include "MineCavernProgressionSubsystem.h"

#include "DungeonRandomEventNode.h"
#include "DungeonRoomSubsystem.h"
#include "MineCavernDungeonGenerator.h"
#include "MineCavernPortcullisGate.h"
#include "../Monsters/MonsterCombatComponent.h"
#include "../Monsters/FPSCombatHealthComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Dom/JsonObject.h"
#include "Dom/JsonValue.h"
#include "Engine/Engine.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"
#include "Kismet/GameplayStatics.h"
#include "Serialization/JsonSerializer.h"
#include "Serialization/JsonWriter.h"

const FName UMineCavernProgressionSubsystem::MineCavernTaskId(TEXT("mine_cavern.exploration"));

namespace
{
FAutoConsoleCommandWithWorldAndArgs CmdMineCavernClearRoom(
	TEXT("fps.MineCavern.ClearRoom"),
	TEXT("Marks a White Cliffs Quarry Cavern theme room cleared and opens its iron gates. Usage: fps.MineCavern.ClearRoom R10|R11|T1..T5|R12|All"),
	FConsoleCommandWithWorldAndArgsDelegate::CreateStatic([](const TArray<FString>& Args, UWorld* World)
	{
		if (UMineCavernProgressionSubsystem* Sub = UMineCavernProgressionSubsystem::Get(World))
		{
			const FString Target = Args.Num() > 0 ? Args[0] : TEXT("All");
			if (Target.Equals(TEXT("All"), ESearchCase::IgnoreCase))
			{
				Sub->MarkThemeRoomCleared(TEXT("R10"));
				Sub->MarkThemeRoomCleared(TEXT("R11"));
				Sub->MarkThemeRoomCleared(TEXT("T1"));
				Sub->MarkThemeRoomCleared(TEXT("T2"));
				Sub->MarkThemeRoomCleared(TEXT("T3"));
				Sub->MarkThemeRoomCleared(TEXT("T4"));
				Sub->MarkThemeRoomCleared(TEXT("T5"));
				Sub->MarkThemeRoomCleared(TEXT("R12"));
			}
			else
			{
				Sub->MarkThemeRoomCleared(FName(*Target.ToUpper()));
			}
		}
	}));

FAutoConsoleCommandWithWorld CmdMineCavernUnlockAll(
	TEXT("fps.MineCavern.UnlockAllGates"),
	TEXT("Opens all iron portcullis gates inside White Cliffs Quarry Cavern for debug testing."),
	FConsoleCommandWithWorldDelegate::CreateStatic([](UWorld* World)
	{
		if (UMineCavernProgressionSubsystem* Sub = UMineCavernProgressionSubsystem::Get(World))
		{
			Sub->UnlockAllGatesForDebug();
		}
	}));

FAutoConsoleCommandWithWorldAndArgs CmdMineCavernTeleportRoom(
	TEXT("fps.MineCavern.TeleportRoom"),
	TEXT("Teleports the player into a generated White Cliffs Quarry Cavern room on the current seed. Usage: fps.MineCavern.TeleportRoom T1|T2|T3|T4|T5|R8|R10|R11|R_Conv|R12|Crystal|list [center]"),
	FConsoleCommandWithWorldAndArgsDelegate::CreateStatic([](const TArray<FString>& Args, UWorld* World)
	{
		auto EmitMsg = [](const FString& Msg, const FColor& Color)
		{
			UE_LOG(LogTemp, Display, TEXT("[MineCavern] %s"), *Msg);
			if (GEngine)
			{
				GEngine->AddOnScreenDebugMessage(-1, 6.0f, Color, FString::Printf(TEXT("[MineCavern] %s"), *Msg));
			}
		};

		UMineCavernProgressionSubsystem* Sub = UMineCavernProgressionSubsystem::Get(World);
		if (!Sub)
		{
			EmitMsg(TEXT("请先进入白崖深窟（open /Game/GameMaps/Design/L_QuarryCavern_Subject），再执行传送命令。"), FColor::Yellow);
			return;
		}
		if (Args.Num() == 0 || Args[0].Equals(TEXT("list"), ESearchCase::IgnoreCase))
		{
			FString Status;
			Sub->TeleportPlayerToRoomForDebug(TEXT("__LIST__"), false, Status);
			EmitMsg(Status, FColor::Cyan);
			return;
		}
		const bool bPreferCenter = (Args.Num() >= 2 && Args[1].Equals(TEXT("center"), ESearchCase::IgnoreCase));
		FString Status;
		const bool bOk = Sub->TeleportPlayerToRoomForDebug(Args[0], bPreferCenter, Status);
		EmitMsg(Status, bOk ? FColor::Green : FColor::Yellow);
	}));

FString DefaultThemeObjectiveText(const FString& Role, const FName RoomCode, const FString& DisplayName = FString())
{
	if (Role == TEXT("stage_boss") || RoomCode == TEXT("R12"))
	{
		return TEXT("击败断脉矿炉首领（待布置首领）");
	}
	if (Role == TEXT("fixed_theme_1") || RoomCode == TEXT("R10"))
	{
		return TEXT("清理矿工一区守卫怪物（待布置怪物）");
	}
	if (!DisplayName.IsEmpty())
	{
		return FString::Printf(TEXT("清理「%s」守卫怪物（待布置怪物）"), *DisplayName);
	}
	return TEXT("清理主题房间守卫怪物（待布置怪物）");
}

FString DefaultThemeHintText(const FString& Role, bool bCleared)
{
	if (bCleared)
	{
		if (Role == TEXT("stage_boss"))
		{
			return TEXT("首领已击败 · 宝库铁闸门与撤离通路已开启");
		}
		if (Role == TEXT("fixed_theme_1"))
		{
			return TEXT("左(西夹层)/中(主矿轨)/右(东支道)三路铁闸门已同步升起 · 任选一条路线前往断脉总汇玄关");
		}
		return TEXT("区域怪物已肃清 · 两端铁闸门已全部开启，继续前往断脉总汇玄关");
	}
	if (Role == TEXT("stage_boss"))
	{
		return TEXT("决战区域铁闸门已封锁 · 击败首领后开启宝库铁闸门与撤离通路");
	}
	if (Role == TEXT("fixed_theme_1"))
	{
		return TEXT("三路分岔闸门已封锁 · 肃清矿工一区对应怪物后同步开启左/中/右三路出口");
	}
	return TEXT("区域铁闸门已封锁 · 肃清房间对应怪物后自动开启出口");
}
}

void UMineCavernProgressionSubsystem::Initialize(FSubsystemCollectionBase& Collection)
{
	Collection.InitializeDependency<UTaskTrackingSubsystem>();
	Super::Initialize(Collection);
	if (UWorld* World = GetWorld())
	{
		if (UTaskTrackingSubsystem* Tracking = World->GetSubsystem<UTaskTrackingSubsystem>())
		{
			Tracking->RegisterSource(this);
		}
	}
}

void UMineCavernProgressionSubsystem::Deinitialize()
{
	for (auto& Pair : RoomBindings)
	{
		if (ADungeonRandomEventNode* Node = Pair.Value.EventNode.Get())
		{
			if (Pair.Value.ResolvedHandle.IsValid())
			{
				Node->OnEventResolved.Remove(Pair.Value.ResolvedHandle);
			}
		}
	}
	RoomBindings.Reset();
	ViewerLastRoom.Reset();
	BoundGenerator.Reset();
	BossRewardLeafComp.Reset();

	if (UWorld* World = GetWorld())
	{
		if (UTaskTrackingSubsystem* Tracking = World->GetSubsystem<UTaskTrackingSubsystem>())
		{
			Tracking->UnregisterSource(this);
		}
	}
	Super::Deinitialize();
}

UMineCavernProgressionSubsystem* UMineCavernProgressionSubsystem::Get(const UWorld* World)
{
	return World ? World->GetSubsystem<UMineCavernProgressionSubsystem>() : nullptr;
}

TStatId UMineCavernProgressionSubsystem::GetStatId() const
{
	RETURN_QUICK_DECLARE_CYCLE_STAT(UMineCavernProgressionSubsystem, STATGROUP_Tickables);
}

bool UMineCavernProgressionSubsystem::IsTickable() const
{
	return BoundGenerator.IsValid() && BoundGenerator->IsLayoutReady();
}

void UMineCavernProgressionSubsystem::BindGenerator(AMineCavernDungeonGenerator* InGenerator)
{
	for (auto& Pair : RoomBindings)
	{
		if (ADungeonRandomEventNode* Node = Pair.Value.EventNode.Get())
		{
			if (Pair.Value.ResolvedHandle.IsValid())
			{
				Node->OnEventResolved.Remove(Pair.Value.ResolvedHandle);
			}
		}
	}
	RoomBindings.Reset();
	ViewerLastRoom.Reset();
	BossRewardLeafComp.Reset();
	bBossRewardLocCaptured = false;
	BossRewardOpenAlpha = 0.0f;
	PollAccumSec = 0.0f;
	bAutoSelectedLocalTask = false;
	BoundGenerator = InGenerator;

	if (!IsValid(InGenerator))
	{
		return;
	}

	// Build initial authoritative room progress records from the generator's solved map room graph.
	if (InGenerator->HasAuthority() || (GetWorld() && !GetWorld()->IsGameWorld()))
	{
		TArray<FMineCavernRoomProgressRep>& ProgressList = InGenerator->GetMutableRoomProgress();
		ProgressList.Reset();
		for (const FMineCavernMapRoom& MR : InGenerator->GetMapRooms())
		{
			FMineCavernRoomProgressRep Entry;
			Entry.NodeId = MR.NodeId;
			Entry.RoomCode = FName(*MR.Code);
			Entry.DisplayName = MR.DisplayName.IsEmpty() ? MR.Code : MR.DisplayName;
			Entry.Role = MR.Role;
			Entry.BranchTag = MR.BranchTag;
			const bool bTheme = (MR.Role == TEXT("fixed_theme_1") || MR.Role == TEXT("fixed_theme_2") || MR.Role == TEXT("stage_boss"));
			Entry.bIsThemeCombatRoom = bTheme;
			Entry.bUsesMonsterPlaceholder = bTheme;
			Entry.bRoomCleared = !bTheme;
			Entry.bEventResolved = true; // Set to false once RegisterRoomEventNode binds a live event!
			ProgressList.Add(MoveTemp(Entry));
		}
		InGenerator->ForceNetUpdate();
	}

	EnsureLocalTaskSelected();
}

void UMineCavernProgressionSubsystem::UnbindGenerator(AMineCavernDungeonGenerator* InGenerator)
{
	if (BoundGenerator.Get() != InGenerator)
	{
		return;
	}
	for (auto& Pair : RoomBindings)
	{
		if (ADungeonRandomEventNode* Node = Pair.Value.EventNode.Get())
		{
			if (Pair.Value.ResolvedHandle.IsValid())
			{
				Node->OnEventResolved.Remove(Pair.Value.ResolvedHandle);
			}
		}
	}
	RoomBindings.Reset();
	ViewerLastRoom.Reset();
	BossRewardLeafComp.Reset();
	bBossRewardLocCaptured = false;
	BossRewardOpenAlpha = 0.0f;
	BoundGenerator.Reset();
}

void UMineCavernProgressionSubsystem::RegisterRoomGate(FName RoomCode, AMineCavernPortcullisGate* Gate, bool bIsEntryGate)
{
	if (RoomCode.IsNone() || !IsValid(Gate))
	{
		return;
	}
	FRoomRuntimeBinding& Binding = RoomBindings.FindOrAdd(RoomCode);
	Binding.RoomCode = RoomCode;
	if (bIsEntryGate)
	{
		Binding.EntryGate = Gate;
	}
	else
	{
		Binding.ExitGates.AddUnique(Gate);
	}
	// When monsters have not been wired yet (placeholder mode) and open-inspection mode is enabled,
	// ensure theme room gates stay open so players can inspect all 3 routes freely!
	if (const FMineCavernRoomProgressRep* Prog = FindProgressConst(RoomCode))
	{
		if (Prog->bIsThemeCombatRoom && Prog->bUsesMonsterPlaceholder && !Prog->bRoomCleared
			&& BoundGenerator.IsValid() && BoundGenerator->ShouldKeepPlaceholderThemeGatesOpen()
			&& Gate->IsGateLocked())
		{
			Gate->SetGateLocked(false, /*bInstant=*/true);
		}
	}
}

bool UMineCavernProgressionSubsystem::HasRoomEntryGate(FName RoomCode) const
{
	if (const FRoomRuntimeBinding* Binding = RoomBindings.Find(RoomCode))
	{
		return Binding->EntryGate.IsValid();
	}
	return false;
}

bool UMineCavernProgressionSubsystem::HasRoomExitGates(FName RoomCode) const
{
	if (const FRoomRuntimeBinding* Binding = RoomBindings.Find(RoomCode))
	{
		for (const TWeakObjectPtr<AMineCavernPortcullisGate>& G : Binding->ExitGates)
		{
			if (G.IsValid())
			{
				return true;
			}
		}
	}
	return false;
}

void UMineCavernProgressionSubsystem::RegisterBossRewardPortcullis(UStaticMeshComponent* LeafComp)
{
	BossRewardLeafComp = LeafComp;
	if (IsValid(LeafComp))
	{
		BossRewardClosedRelLoc = LeafComp->GetRelativeLocation();
		bBossRewardLocCaptured = true;
		BossRewardOpenAlpha = 0.0f;
	}
}

void UMineCavernProgressionSubsystem::RegisterRoomEventNode(FName RoomCode, ADungeonRandomEventNode* EventNode)
{
	if (RoomCode.IsNone() || !IsValid(EventNode))
	{
		return;
	}
	FRoomRuntimeBinding& Binding = RoomBindings.FindOrAdd(RoomCode);
	Binding.RoomCode = RoomCode;
	if (ADungeonRandomEventNode* OldNode = Binding.EventNode.Get())
	{
		if (Binding.ResolvedHandle.IsValid())
		{
			OldNode->OnEventResolved.Remove(Binding.ResolvedHandle);
			Binding.ResolvedHandle.Reset();
		}
	}
	Binding.EventNode = EventNode;

	const bool bCrimson = EventNode->IsHighRiskCrimsonEvent();
	if (bCrimson)
	{
		EventNode->SetLocksExitGate(true);
		Binding.ResolvedHandle = EventNode->OnEventResolved.AddUObject(
			this, &UMineCavernProgressionSubsystem::HandleCrimsonEventResolvedCallback);
	}
	else
	{
		EventNode->SetLocksExitGate(false);
	}

	if (FMineCavernRoomProgressRep* Prog = FindProgressMutable(RoomCode))
	{
		Prog->bHasCrimsonEventLock = bCrimson;
		Prog->bHasGoldEvent = !bCrimson;
		Prog->EventDisplayName = EventNode->GetDisplayName();
		Prog->bEventResolved = EventNode->bConsumedOnServer;
		PushProgressToGenerator();
	}
}

void UMineCavernProgressionSubsystem::HandleCrimsonEventResolvedCallback(ADungeonRandomEventNode* Node)
{
	if (!IsValid(Node))
	{
		return;
	}
	NotifyCrimsonEventResolved(FName(*Node->RoomCode), Node);
}

void UMineCavernProgressionSubsystem::NotifyCrimsonEventResolved(FName RoomCode, ADungeonRandomEventNode* EventNode)
{
	if (RoomCode.IsNone())
	{
		return;
	}
	bool bStillInEventCombat = false;
	if (FMineCavernRoomProgressRep* Prog = FindProgressMutable(RoomCode))
	{
		Prog->bEventResolved = true;
		bStillInEventCombat = Prog->bEventCombatLocked;
		PushProgressToGenerator();
	}

	// If resolving this crimson event spawned an ambush wave, keep gates sealed until all monsters in the room are cleared!
	if (bStillInEventCombat)
	{
		UE_LOG(LogTemp, Display, TEXT("[MineCavernProgression] Crimson event resolved in %s while event combat active -> keeping gates sealed until room cleared!"),
			*RoomCode.ToString());
		return;
	}

	if (FRoomRuntimeBinding* Binding = RoomBindings.Find(RoomCode))
	{
		for (const TWeakObjectPtr<AMineCavernPortcullisGate>& GateWeak : Binding->ExitGates)
		{
			if (AMineCavernPortcullisGate* ExitGate = GateWeak.Get())
			{
				if (ExitGate->IsGateLocked())
				{
					ExitGate->SetGateLocked(false, /*bInstant=*/false);
					UE_LOG(LogTemp, Display, TEXT("[MineCavernProgression] Crimson event resolved in %s -> unlocked Exit Iron Portcullis!"),
						*RoomCode.ToString());
				}
			}
		}
	}
}

void UMineCavernProgressionSubsystem::LockRoomExitForEventCombat(
	FName RoomCode,
	const FText& ObjectiveText,
	const TArray<AActor*>& TrackedEnemies)
{
	if (RoomCode.IsNone()) return;

	// Ensure BOTH incoming Entry (来路入口) and Exit iron portcullis gates exist before slamming them shut!
	if (BoundGenerator.IsValid())
	{
		BoundGenerator->EnsureRoomCombatGatesSpawned(RoomCode);
	}

	FMineCavernRoomProgressRep* Prog = FindProgressMutable(RoomCode);
	const bool bAlreadyCombatLocked = (Prog && Prog->bEventCombatLocked);

	FRoomRuntimeBinding& Binding = RoomBindings.FindOrAdd(RoomCode);
	Binding.RoomCode = RoomCode;
	if (!bAlreadyCombatLocked)
	{
		Binding.EventCombatMonsters.Reset();
	}
	else
	{
		Binding.EventCombatMonsters.RemoveAll([](const TWeakObjectPtr<AActor>& Ptr) { return !Ptr.IsValid(); });
	}
	for (AActor* Mon : TrackedEnemies)
	{
		if (IsValid(Mon))
		{
			Binding.EventCombatMonsters.AddUnique(Mon);
		}
	}

	// Seal incoming Entry portcullis (来路入口, Entry-Only so inside players & monsters cannot retreat/escape!).
	if (AMineCavernPortcullisGate* EntryGate = Binding.EntryGate.Get())
	{
		if (!EntryGate->IsGateLocked())
		{
			EntryGate->SetGateLocked(true, /*bInstant=*/false);
		}
	}
	// Seal all Exit portcullises until the entire room is cleared.
	for (const TWeakObjectPtr<AMineCavernPortcullisGate>& GateWeak : Binding.ExitGates)
	{
		if (AMineCavernPortcullisGate* ExitGate = GateWeak.Get())
		{
			if (!ExitGate->IsGateLocked())
			{
				ExitGate->SetGateLocked(true, /*bInstant=*/false);
			}
		}
	}

	if (Prog)
	{
		Prog->bEventCombatLocked = true;
		Prog->CustomObjectiveText = ObjectiveText.ToString();
		Prog->TargetKillCount = Binding.EventCombatMonsters.Num();
		if (!bAlreadyCombatLocked)
		{
			Prog->KilledCount = 0;
		}
		PushProgressToGenerator();
	}
	UE_LOG(LogTemp, Display, TEXT("[MineCavernProgression] Event combat sealed Entry & Exit Portcullises in %s (HasEntry=%d Exits=%d Tracked=%d)"),
		*RoomCode.ToString(), Binding.EntryGate.IsValid() ? 1 : 0, Binding.ExitGates.Num(), Binding.EventCombatMonsters.Num());
}

void UMineCavernProgressionSubsystem::UnlockRoomExitForEventCombat(FName RoomCode)
{
	if (RoomCode.IsNone()) return;
	FMineCavernRoomProgressRep* Prog = FindProgressMutable(RoomCode);
	// Repeatable unresolved crimson events (e.g. M4 broken bridge before repair) keep Exit locked until resolved,
	// while Entry (incoming corridor) always reopens once room monsters are cleared!
	const bool bKeepCrimsonExitLocked = (Prog && Prog->bHasCrimsonEventLock && !Prog->bEventResolved);

	if (FRoomRuntimeBinding* Binding = RoomBindings.Find(RoomCode))
	{
		Binding->EventCombatMonsters.Reset();
		if (AMineCavernPortcullisGate* EntryGate = Binding->EntryGate.Get())
		{
			if (EntryGate->IsGateLocked())
			{
				EntryGate->SetGateLocked(false, /*bInstant=*/false);
			}
		}
		if (!bKeepCrimsonExitLocked)
		{
			for (const TWeakObjectPtr<AMineCavernPortcullisGate>& GateWeak : Binding->ExitGates)
			{
				if (AMineCavernPortcullisGate* ExitGate = GateWeak.Get())
				{
					if (ExitGate->IsGateLocked())
					{
						ExitGate->SetGateLocked(false, /*bInstant=*/false);
					}
				}
			}
		}
	}
	if (Prog)
	{
		Prog->bEventCombatLocked = false;
		if (!bKeepCrimsonExitLocked)
		{
			Prog->bEventResolved = true;
		}
		if (Prog->TargetKillCount > 0)
		{
			Prog->KilledCount = Prog->TargetKillCount;
		}
		PushProgressToGenerator();
	}
	UE_LOG(LogTemp, Display, TEXT("[MineCavernProgression] Event combat cleared in %s -> unlocked Entry%s Iron Portcullis!"),
		*RoomCode.ToString(), bKeepCrimsonExitLocked ? TEXT(" (Crimson Exit still awaits event)") : TEXT(" & Exit"));
}

void UMineCavernProgressionSubsystem::ConfigureThemeRoomEncounter(
	FName RoomCode,
	const FText& ObjectiveText,
	const FText& HintText,
	int32 TargetKillCount)
{
	FMineCavernRoomProgressRep* Prog = FindProgressMutable(RoomCode);
	if (!Prog || !Prog->bIsThemeCombatRoom)
	{
		return;
	}
	Prog->CustomObjectiveText = ObjectiveText.ToString();
	Prog->CustomHintText = HintText.ToString();
	if (TargetKillCount > 0)
	{
		Prog->TargetKillCount = TargetKillCount;
		Prog->bUsesMonsterPlaceholder = false;
		// Automatically re-engage combat exit gate locking the instant real monsters/encounters are configured!
		if (!Prog->bRoomCleared)
		{
			if (FRoomRuntimeBinding* Binding = RoomBindings.Find(RoomCode))
			{
				for (const TWeakObjectPtr<AMineCavernPortcullisGate>& GateWeak : Binding->ExitGates)
				{
					if (AMineCavernPortcullisGate* ExitGate = GateWeak.Get())
					{
						if (!ExitGate->IsGateLocked())
						{
							ExitGate->SetGateLocked(true, /*bInstant=*/false);
						}
					}
				}
			}
		}
	}
	PushProgressToGenerator();
	UE_LOG(LogTemp, Display, TEXT("[MineCavernProgression] Configured Theme Room %s | Target=%d | Objective=%s"),
		*RoomCode.ToString(), Prog->TargetKillCount, *Prog->CustomObjectiveText);
}

void UMineCavernProgressionSubsystem::RegisterThemeRoomMonster(FName RoomCode, AActor* Monster, bool bIsBoss)
{
	if (RoomCode.IsNone() || !IsValid(Monster))
	{
		return;
	}
	FMineCavernRoomProgressRep* Prog = FindProgressMutable(RoomCode);
	if (!Prog || !Prog->bIsThemeCombatRoom)
	{
		return;
	}
	FRoomRuntimeBinding& Binding = RoomBindings.FindOrAdd(RoomCode);
	Binding.RoomCode = RoomCode;
	if (!Binding.TrackedMonsters.Contains(Monster))
	{
		Binding.TrackedMonsters.Add(Monster);
	}
	Prog->bUsesMonsterPlaceholder = false;
	Prog->TargetKillCount = FMath::Max(Prog->TargetKillCount, Binding.TrackedMonsters.Num());
	if (!Prog->bRoomCleared)
	{
		for (const TWeakObjectPtr<AMineCavernPortcullisGate>& GateWeak : Binding.ExitGates)
		{
			if (AMineCavernPortcullisGate* ExitGate = GateWeak.Get())
			{
				if (!ExitGate->IsGateLocked())
				{
					ExitGate->SetGateLocked(true, /*bInstant=*/false);
				}
			}
		}
	}
	if (bIsBoss && Prog->CustomObjectiveText.IsEmpty())
	{
		Prog->CustomObjectiveText = FString::Printf(TEXT("击败%s首领"), *Prog->DisplayName);
	}
	PushProgressToGenerator();
}

void UMineCavernProgressionSubsystem::RegisterThemeRoomMonsters(FName RoomCode, const TArray<AActor*>& Monsters)
{
	for (AActor* M : Monsters)
	{
		RegisterThemeRoomMonster(RoomCode, M, false);
	}
}

void UMineCavernProgressionSubsystem::ReportThemeRoomMonsterKilled(FName RoomCode, int32 Delta)
{
	if (Delta <= 0)
	{
		return;
	}
	FMineCavernRoomProgressRep* Prog = FindProgressMutable(RoomCode);
	if (!Prog || !Prog->bIsThemeCombatRoom || Prog->bRoomCleared)
	{
		return;
	}
	Prog->bUsesMonsterPlaceholder = false;
	Prog->KilledCount += Delta;
	if (Prog->TargetKillCount > 0 && Prog->KilledCount >= Prog->TargetKillCount)
	{
		MarkThemeRoomCleared(RoomCode);
		return;
	}
	PushProgressToGenerator();
}

void UMineCavernProgressionSubsystem::MarkThemeRoomCleared(FName RoomCode)
{
	FMineCavernRoomProgressRep* Prog = FindProgressMutable(RoomCode);
	if (!Prog || !Prog->bIsThemeCombatRoom)
	{
		return;
	}
	if (Prog->bRoomCleared)
	{
		return;
	}
	Prog->bRoomCleared = true;
	Prog->bEncounterActive = false;
	if (Prog->TargetKillCount > 0)
	{
		Prog->KilledCount = FMath::Max(Prog->KilledCount, Prog->TargetKillCount);
	}
	else
	{
		Prog->KilledCount = 1;
		Prog->TargetKillCount = 1;
	}
	PushProgressToGenerator();

	if (FRoomRuntimeBinding* Binding = RoomBindings.Find(RoomCode))
	{
		if (AMineCavernPortcullisGate* EntryGate = Binding->EntryGate.Get())
		{
			EntryGate->SetGateLocked(false, /*bInstant=*/false);
		}
		for (const TWeakObjectPtr<AMineCavernPortcullisGate>& GateWeak : Binding->ExitGates)
		{
			if (AMineCavernPortcullisGate* ExitGate = GateWeak.Get())
			{
				ExitGate->SetGateLocked(false, /*bInstant=*/false);
			}
		}
	}

	UE_LOG(LogTemp, Display, TEXT("[MineCavernProgression] Theme Room %s CLEARED -> unlocked Entry & all Exit Iron Portcullises!"),
		*RoomCode.ToString());
}

void UMineCavernProgressionSubsystem::UnlockAllGatesForDebug()
{
	if (!BoundGenerator.IsValid())
	{
		return;
	}
	for (FMineCavernRoomProgressRep& Prog : BoundGenerator->GetMutableRoomProgress())
	{
		if (Prog.bHasCrimsonEventLock && !Prog.bEventResolved)
		{
			Prog.bEventResolved = true;
		}
		if (Prog.bEventCombatLocked)
		{
			Prog.bEventCombatLocked = false;
		}
		if (Prog.bIsThemeCombatRoom && !Prog.bRoomCleared)
		{
			Prog.bRoomCleared = true;
			Prog.bEncounterActive = false;
		}
	}
	for (auto& Pair : RoomBindings)
	{
		if (AMineCavernPortcullisGate* EntryGate = Pair.Value.EntryGate.Get())
		{
			EntryGate->SetGateLocked(false, /*bInstant=*/false);
		}
		for (const TWeakObjectPtr<AMineCavernPortcullisGate>& GateWeak : Pair.Value.ExitGates)
		{
			if (AMineCavernPortcullisGate* ExitGate = GateWeak.Get())
			{
				ExitGate->SetGateLocked(false, /*bInstant=*/false);
			}
		}
	}
	PushProgressToGenerator();
	UE_LOG(LogTemp, Display, TEXT("[MineCavernProgression] Debug: unlocked all cavern portcullis gates."));
}

bool UMineCavernProgressionSubsystem::TeleportPlayerToRoomForDebug(const FString& RoomQuery, bool bPreferCenter, FString& OutStatus)
{
	UWorld* World = GetWorld();
	AMineCavernDungeonGenerator* Gen = BoundGenerator.Get();
	if (!Gen && World)
	{
		for (TActorIterator<AMineCavernDungeonGenerator> It(World); It; ++It)
		{
			if (IsValid(*It))
			{
				Gen = *It;
				break;
			}
		}
	}
	if (!Gen)
	{
		OutStatus = TEXT("当前场景未检测到白崖深窟地牢。请先执行: open /Game/GameMaps/Design/L_QuarryCavern_Subject");
		return false;
	}
	if (RoomQuery == TEXT("__LIST__"))
	{
		OutStatus = FString::Printf(TEXT("用法: fps.MineCavern.TeleportRoom <房间代码> [center] | 可用房间: %s"),
			*Gen->GetAvailableRoomCodesSummary());
		return true;
	}
	APlayerController* PC = World ? World->GetFirstPlayerController() : nullptr;
	return Gen->TeleportPlayerToRoom(PC, RoomQuery, bPreferCenter, OutStatus);
}

bool UMineCavernProgressionSubsystem::IsThemeRoomCleared(FName RoomCode) const
{
	const FMineCavernRoomProgressRep* Prog = FindProgressConst(RoomCode);
	return Prog ? Prog->bRoomCleared : false;
}

bool UMineCavernProgressionSubsystem::IsThemeRoomEncounterActive(FName RoomCode) const
{
	const FMineCavernRoomProgressRep* Prog = FindProgressConst(RoomCode);
	return Prog ? Prog->bEncounterActive : false;
}

bool UMineCavernProgressionSubsystem::IsCrimsonEventResolved(FName RoomCode) const
{
	const FMineCavernRoomProgressRep* Prog = FindProgressConst(RoomCode);
	return Prog ? (!Prog->bHasCrimsonEventLock || Prog->bEventResolved) : true;
}

bool UMineCavernProgressionSubsystem::GetGeneratedRoomBounds(FName RoomCode, FBox& OutBounds, FVector& OutCenter) const
{
	OutBounds = FBox(ForceInit);
	OutCenter = FVector::ZeroVector;
	if (!BoundGenerator.IsValid())
	{
		return false;
	}
	const FString CodeStr = RoomCode.ToString();
	for (const FMineCavernMapRoom& MR : BoundGenerator->GetMapRooms())
	{
		if (MR.Code.Equals(CodeStr, ESearchCase::IgnoreCase))
		{
			OutBounds = MR.WorldBounds;
			OutCenter = MR.InteriorCenter;
			return OutBounds.IsValid != 0;
		}
	}
	return false;
}

void UMineCavernProgressionSubsystem::Tick(float DeltaTime)
{
	Super::Tick(DeltaTime);

	if (!BoundGenerator.IsValid() || !BoundGenerator->IsLayoutReady())
	{
		return;
	}

	EnsureLocalTaskSelected();
	UpdateBossRewardPortcullis(DeltaTime);

	UWorld* World = GetWorld();
	if (!World || !World->IsGameWorld() || !BoundGenerator->HasAuthority())
	{
		return;
	}

	PollAccumSec += DeltaTime;
	if (PollAccumSec < 0.12f)
	{
		return;
	}
	PollAccumSec = 0.0f;
	PollAuthorityEncounters();
}

void UMineCavernProgressionSubsystem::PollAuthorityEncounters()
{
	UWorld* World = GetWorld();
	if (!World || !BoundGenerator.IsValid())
	{
		return;
	}

	const TArray<FMineCavernMapRoom>& MapRooms = BoundGenerator->GetMapRooms();
	TArray<FMineCavernRoomProgressRep>& ProgressList = BoundGenerator->GetMutableRoomProgress();
	bool bDirty = false;

	auto IsMonsterActorDead = [](AActor* Mon) -> bool
	{
		if (!IsValid(Mon)) return true;
		if (const UMonsterCombatComponent* MC = Mon->FindComponentByClass<UMonsterCombatComponent>())
		{
			return MC->IsDead();
		}
		if (const UFPSCombatHealthComponent* Health = Mon->FindComponentByClass<UFPSCombatHealthComponent>())
		{
			return Health->IsDead();
		}
		return false;
	};

	for (FMineCavernRoomProgressRep& Prog : ProgressList)
	{
		// Poll active small-room event combat locks (e.g. Broken Crystal Dagger Option 2: 2 OreSpiders + 1 Researcher -> open gate on clear!)
		if (Prog.bEventCombatLocked)
		{
			if (FRoomRuntimeBinding* EvBinding = RoomBindings.Find(Prog.RoomCode); EvBinding && EvBinding->EventCombatMonsters.Num() > 0)
			{
				int32 DeadEvCount = 0;
				for (const TWeakObjectPtr<AActor>& MonWeak : EvBinding->EventCombatMonsters)
				{
					if (IsMonsterActorDead(MonWeak.Get()))
					{
						++DeadEvCount;
					}
				}
				if (DeadEvCount != Prog.KilledCount)
				{
					Prog.KilledCount = DeadEvCount;
					bDirty = true;
				}
				if (DeadEvCount >= EvBinding->EventCombatMonsters.Num())
				{
					// Guarantee the ENTIRE room is clear (including mid-fight summons such as Foreman Zombie minions!) before reopening gates.
					const FMineCavernMapRoom* EvRoomGeo = MapRooms.FindByPredicate([&](const FMineCavernMapRoom& R)
					{
						return R.NodeId == Prog.NodeId;
					});
					int32 SurvivingRoomAdds = 0;
					if (EvRoomGeo && EvRoomGeo->WorldBounds.IsValid)
					{
						const FBox RoomCheckBox = EvRoomGeo->WorldBounds.ExpandBy(FVector(160.0, 160.0, 220.0));
						for (TActorIterator<APawn> PIt(World); PIt; ++PIt)
						{
							APawn* Cand = *PIt;
							if (!IsValid(Cand) || Cand->IsPlayerControlled() || Cand->ActorHasTag(TEXT("Friendly")) || Cand->ActorHasTag(TEXT("PlayerAlly")))
							{
								continue;
							}
							if (!Cand->FindComponentByClass<UMonsterCombatComponent>())
							{
								continue;
							}
							if (IsMonsterActorDead(Cand) || !RoomCheckBox.IsInsideOrOn(Cand->GetActorLocation()))
							{
								continue;
							}
							EvBinding->EventCombatMonsters.AddUnique(Cand);
							++SurvivingRoomAdds;
						}
					}
					if (SurvivingRoomAdds > 0)
					{
						Prog.TargetKillCount = EvBinding->EventCombatMonsters.Num();
						bDirty = true;
						continue;
					}

					UnlockRoomExitForEventCombat(Prog.RoomCode);
					bDirty = false;
				}
			}
		}

		if (!Prog.bIsThemeCombatRoom || Prog.bRoomCleared)
		{
			continue;
		}

		FRoomRuntimeBinding* Binding = RoomBindings.Find(Prog.RoomCode);
		if (!Binding)
		{
			continue;
		}

		// 1) Detect player full-capsule entry into the theme room -> seal Entry iron portcullis (Entry-Only admission!)
		//    Skip sealing while this room is still in monster-placeholder open-inspection mode!
		if (Prog.bUsesMonsterPlaceholder && BoundGenerator->ShouldKeepPlaceholderThemeGatesOpen())
		{
			continue;
		}
		if (!Prog.bEncounterActive)
		{
			const FMineCavernMapRoom* RoomGeo = MapRooms.FindByPredicate([&](const FMineCavernMapRoom& R)
			{
				return R.NodeId == Prog.NodeId;
			});
			if (RoomGeo && RoomGeo->WorldBounds.IsValid)
			{
				AMineCavernPortcullisGate* EntryGate = Binding->EntryGate.Get();
				bool bPlayerEntered = false;
				for (FConstPlayerControllerIterator It = World->GetPlayerControllerIterator(); It; ++It)
				{
					const APawn* Pawn = It->Get() ? It->Get()->GetPawn() : nullptr;
					if (!IsValid(Pawn))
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
					if (!RoomGeo->WorldBounds.ExpandBy(FVector(0.0, 0.0, 120.0)).IsInsideOrOn(Pawn->GetActorLocation()))
					{
						continue;
					}
					// Wait until the triggering player's entire capsule has crossed clear of the entry portcullis drop zone!
					if (EntryGate && EntryGate->IsSweepOccupied(Pawn))
					{
						continue;
					}
					bPlayerEntered = true;
					break;
				}
				if (bPlayerEntered)
				{
					Prog.bEncounterActive = true;
					bDirty = true;
					if (EntryGate)
					{
						EntryGate->SetGateLocked(true, /*bInstant=*/false);
					}
					for (const TWeakObjectPtr<AMineCavernPortcullisGate>& GateWeak : Binding->ExitGates)
					{
						if (AMineCavernPortcullisGate* ExitGate = GateWeak.Get())
						{
							ExitGate->SetGateLocked(true, /*bInstant=*/false);
						}
					}
					UE_LOG(LogTemp, Display, TEXT("[MineCavernProgression] Theme Room %s entered -> sealed Entry (Entry-Only) & Exit Iron Portcullises!"),
						*Prog.RoomCode.ToString());
				}
			}
		}

		// 2) Poll registered monsters (if any have been attached via RegisterThemeRoomMonster)
		if (Binding->TrackedMonsters.Num() > 0)
		{
			int32 DeadCount = 0;
			for (const TWeakObjectPtr<AActor>& MonWeak : Binding->TrackedMonsters)
			{
				AActor* Mon = MonWeak.Get();
				bool bDead = !IsValid(Mon);
				if (!bDead)
				{
					if (const UFPSCombatHealthComponent* Health = Mon->FindComponentByClass<UFPSCombatHealthComponent>())
					{
						bDead = Health->IsDead();
					}
				}
				if (bDead)
				{
					++DeadCount;
				}
			}
			if (DeadCount != Prog.KilledCount)
			{
				Prog.KilledCount = DeadCount;
				bDirty = true;
			}
			if (DeadCount >= Binding->TrackedMonsters.Num())
			{
				MarkThemeRoomCleared(Prog.RoomCode);
				bDirty = false; // MarkThemeRoomCleared already pushed
			}
		}
	}

	if (bDirty)
	{
		PushProgressToGenerator();
	}
}

void UMineCavernProgressionSubsystem::UpdateBossRewardPortcullis(float DeltaTime)
{
	UStaticMeshComponent* Leaf = BossRewardLeafComp.Get();
	if (!IsValid(Leaf) || !bBossRewardLocCaptured)
	{
		return;
	}
	const bool bBossCleared = IsThemeRoomCleared(TEXT("R12"));
	if (!bBossCleared || BossRewardOpenAlpha >= 1.0f)
	{
		return;
	}
	BossRewardOpenAlpha = FMath::FInterpConstantTo(BossRewardOpenAlpha, 1.0f, DeltaTime, 1.0f / AMineCavernPortcullisGate::TravelSeconds);
	const float Smooth = FMath::SmoothStep(0.0f, 1.0f, BossRewardOpenAlpha);
	Leaf->SetRelativeLocation(BossRewardClosedRelLoc + FVector(0.0, 0.0, Smooth * 315.0));
	if (BossRewardOpenAlpha >= 0.90f && Leaf->GetCollisionEnabled() != ECollisionEnabled::NoCollision)
	{
		Leaf->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	}
}

void UMineCavernProgressionSubsystem::EnsureLocalTaskSelected()
{
	UWorld* World = GetWorld();
	if (!World || !World->IsGameWorld() || World->GetNetMode() == NM_DedicatedServer)
	{
		return;
	}
	const APawn* LocalPawn = UGameplayStatics::GetPlayerPawn(World, 0);
	const FString LogicalName = LocalPawn
		? UDungeonRoomSubsystem::LogicalMap(LocalPawn)
		: UGameplayStatics::GetCurrentLevelName(World, true);
	if (LogicalName != TEXT("L_QuarryCavern_Subject"))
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
	// Auto-select White Cliffs Quarry Cavern task when entering the mine dungeon (never overrides an unrelated quest if already chosen on another map,
	// but DOES replace stale empty or Abandoned-Facility dungeon selection inside L_QuarryCavern_Subject!).
	if (CurSel.IsNone() || CurSel == TEXT("dungeon.exploration"))
	{
		Tracking->SelectTask(MineCavernTaskId);
	}
	bAutoSelectedLocalTask = true;
}

void UMineCavernProgressionSubsystem::PushProgressToGenerator()
{
	if (BoundGenerator.IsValid() && BoundGenerator->HasAuthority())
	{
		BoundGenerator->ForceNetUpdate();
	}
}

FMineCavernRoomProgressRep* UMineCavernProgressionSubsystem::FindProgressMutable(FName RoomCode)
{
	if (!BoundGenerator.IsValid())
	{
		return nullptr;
	}
	for (FMineCavernRoomProgressRep& Entry : BoundGenerator->GetMutableRoomProgress())
	{
		if (Entry.RoomCode == RoomCode)
		{
			return &Entry;
		}
	}
	return nullptr;
}

const FMineCavernRoomProgressRep* UMineCavernProgressionSubsystem::FindProgressConst(FName RoomCode) const
{
	for (const FMineCavernRoomProgressRep& Entry : GetAuthoritativeOrReplicatedProgress())
	{
		if (Entry.RoomCode == RoomCode)
		{
			return &Entry;
		}
	}
	return nullptr;
}

const TArray<FMineCavernRoomProgressRep>& UMineCavernProgressionSubsystem::GetAuthoritativeOrReplicatedProgress() const
{
	if (BoundGenerator.IsValid())
	{
		return BoundGenerator->GetRoomProgress();
	}
	return EmptyProgressFallback;
}

int32 UMineCavernProgressionSubsystem::ResolveRoomNodeAtPosition(const FVector& Pos, int32 FallbackNodeId) const
{
	if (!BoundGenerator.IsValid())
	{
		return FallbackNodeId;
	}
	const TArray<FMineCavernMapRoom>& Rooms = BoundGenerator->GetMapRooms();
	for (const FMineCavernMapRoom& MR : Rooms)
	{
		if (MR.WorldBounds.IsValid && MR.WorldBounds.ExpandBy(FVector(120.0, 120.0, 180.0)).IsInsideOrOn(Pos))
		{
			return MR.NodeId;
		}
	}
	if (FallbackNodeId != INDEX_NONE)
	{
		return FallbackNodeId;
	}
	return Rooms.Num() > 0 ? Rooms[0].NodeId : INDEX_NONE;
}

FString UMineCavernProgressionSubsystem::FindNextThemeRoomName(int32 CurrentNodeId) const
{
	const TArray<FMineCavernRoomProgressRep>& List = GetAuthoritativeOrReplicatedProgress();
	const FMineCavernRoomProgressRep* Cur = List.FindByPredicate([CurrentNodeId](const FMineCavernRoomProgressRep& E)
	{
		return E.NodeId == CurrentNodeId;
	});
	// Inside any of the 3 parallel branches (Left / Main / Right), point to the next uncleared
	// theme room on THIS branch first; once both branch themes are cleared, point to 断脉总汇玄关!
	if (Cur && (Cur->BranchTag == TEXT("Left") || Cur->BranchTag == TEXT("Right") || Cur->BranchTag == TEXT("Main")))
	{
		for (const FMineCavernRoomProgressRep& Entry : List)
		{
			if (Entry.BranchTag == Cur->BranchTag && Entry.NodeId > CurrentNodeId && Entry.bIsThemeCombatRoom && !Entry.bRoomCleared)
			{
				return Entry.DisplayName;
			}
		}
		for (const FMineCavernRoomProgressRep& Entry : List)
		{
			if (Entry.Role == TEXT("convergence_hub"))
			{
				return Entry.DisplayName;
			}
		}
		return TEXT("断脉总汇玄关");
	}
	for (const FMineCavernRoomProgressRep& Entry : List)
	{
		if (Entry.NodeId > CurrentNodeId && Entry.bIsThemeCombatRoom && !Entry.bRoomCleared)
		{
			return Entry.DisplayName;
		}
	}
	for (const FMineCavernRoomProgressRep& Entry : List)
	{
		if (Entry.Role == TEXT("stage_boss") && !Entry.bRoomCleared)
		{
			return Entry.DisplayName;
		}
	}
	return TEXT("断脉矿炉领主殿");
}

bool UMineCavernProgressionSubsystem::AreAllMajorThemeRoomsCleared() const
{
	const TArray<FMineCavernRoomProgressRep>& List = GetAuthoritativeOrReplicatedProgress();
	// Multi-route Rule A2: clearing ANY 1 of the 3 routes reaches R_Conv -> Boss R12.
	// Expedition completes once the Stage Boss Arena (R12) is cleared!
	for (const FMineCavernRoomProgressRep& Entry : List)
	{
		if (Entry.Role == TEXT("stage_boss"))
		{
			return Entry.bRoomCleared;
		}
	}
	bool bFoundAnyTheme = false;
	for (const FMineCavernRoomProgressRep& Entry : List)
	{
		if (Entry.bIsThemeCombatRoom)
		{
			bFoundAnyTheme = true;
			if (!Entry.bRoomCleared)
			{
				return false;
			}
		}
	}
	return bFoundAnyTheme;
}

bool UMineCavernProgressionSubsystem::BuildTrackingView(
	const FVector& PlayerPos,
	int32& InOutLastNodeId,
	FTrackedTaskView& Out) const
{
	Out = {};
	if (!BoundGenerator.IsValid() || !BoundGenerator->IsLayoutReady())
	{
		return false;
	}

	const TArray<FMineCavernRoomProgressRep>& ProgressList = GetAuthoritativeOrReplicatedProgress();
	if (ProgressList.IsEmpty())
	{
		return false;
	}

	const int32 CurNodeId = ResolveRoomNodeAtPosition(PlayerPos, InOutLastNodeId);
	InOutLastNodeId = CurNodeId;

	const FMineCavernRoomProgressRep* CurRoom = ProgressList.FindByPredicate([CurNodeId](const FMineCavernRoomProgressRep& E)
	{
		return E.NodeId == CurNodeId;
	});
	if (!CurRoom)
	{
		CurRoom = &ProgressList[0];
	}

	const bool bRunDone = AreAllMajorThemeRoomsCleared();
	Out.Id = MineCavernTaskId;
	Out.InstanceId = BoundGenerator->GetMapRunId();
	Out.State = bRunDone ? ETrackedTaskState::Completed : ETrackedTaskState::InProgress;
	Out.Title = FText::FromString(TEXT("白崖深窟 · 矿洞探险"));
	FString AreaLabel = CurRoom->DisplayName;
	if (CurRoom->BranchTag == TEXT("Left"))
	{
		AreaLabel = FString::Printf(TEXT("左翼矿道 · %s"), *CurRoom->DisplayName);
	}
	else if (CurRoom->BranchTag == TEXT("Right"))
	{
		AreaLabel = FString::Printf(TEXT("右翼矿道 · %s"), *CurRoom->DisplayName);
	}
	else if (CurRoom->BranchTag == TEXT("Main"))
	{
		AreaLabel = FString::Printf(TEXT("中路主线 · %s"), *CurRoom->DisplayName);
	}
	Out.Area = FText::FromString(AreaLabel);
	Out.Priority = 105;

	if (bRunDone)
	{
		Out.Stage = FText::FromString(TEXT("探索完成"));
		FTrackedObjectiveView& Obj = Out.Objectives.AddDefaulted_GetRef();
		Obj.Id = TEXT("mine_cavern.completed");
		Obj.Text = FText::FromString(TEXT("已击败断脉矿炉领主，完成白崖深窟探险"));
		Obj.State = ETrackedObjectiveState::Completed;
		Out.Hint = FText::FromString(TEXT("宝库铁闸门已开启 · 搜刮宝箱后通过撤离通路返回，或折返探索其余岔路"));
		return true;
	}

	// 1) R8 Exploration Camp
	if (CurRoom->Role == TEXT("camp"))
	{
		Out.Stage = FText::FromString(TEXT("出发准备"));
		FTrackedObjectiveView& Obj = Out.Objectives.AddDefaulted_GetRef();
		Obj.Id = TEXT("mine_cavern.enter_mine");
		Obj.Text = FText::FromString(TEXT("穿过营地矿道入口，深入白崖深窟"));
		Obj.State = ETrackedObjectiveState::Active;
		Out.Hint = FText::FromString(TEXT("肃清矿工一区后开启左/中/右三路岔道 · 任一路径抵达总汇玄关即可挑战首领"));
		return true;
	}

	// 1B) Pre-Boss 3-Route Convergence Chamber (断脉总汇玄关 — Rule A2: free Boss entry on arrival!)
	if (CurRoom->Role == TEXT("convergence_hub"))
	{
		Out.Stage = FText::FromString(TEXT("三路总汇 · 首领殿前"));
		FTrackedObjectiveView& Obj = Out.Objectives.AddDefaulted_GetRef();
		Obj.Id = TEXT("mine_cavern.convergence.boss");
		Obj.Text = FText::FromString(TEXT("穿过正前方领主铁门，迎战断脉矿炉首领"));
		Obj.State = ETrackedObjectiveState::Active;
		Out.Hint = FText::FromString(TEXT("左/中/右三线在此汇合 · 任一路抵达即可直面首领，亦可折返其余支线探索奇遇"));
		return true;
	}

	// 2) Large Theme Combat Rooms (R10, R11, R12) — Abandoned Facility encounter lock pattern + placeholder API
	if (CurRoom->bIsThemeCombatRoom)
	{
		const bool bBoss = (CurRoom->Role == TEXT("stage_boss"));
		const bool bSplitHub = (CurRoom->Role == TEXT("fixed_theme_1"));
		const bool bOpenPlaceholder = CurRoom->bUsesMonsterPlaceholder && !CurRoom->bRoomCleared
			&& BoundGenerator.IsValid() && BoundGenerator->ShouldKeepPlaceholderThemeGatesOpen();

		Out.Stage = FText::FromString(CurRoom->bRoomCleared
			? (bSplitHub ? TEXT("三路岔道已开启") : TEXT("区域已肃清"))
			: (bOpenPlaceholder
				? (bSplitHub ? TEXT("三路岔道 · 巡检开放") : TEXT("主题区域 · 巡检开放"))
				: (bBoss ? TEXT("阶段首领战 · 决战封锁") : TEXT("主题区域 · 闸门封锁"))));

		FTrackedObjectiveView& Obj = Out.Objectives.AddDefaulted_GetRef();
		Obj.Id = FName(*FString::Printf(TEXT("mine_cavern.theme.%s"), *CurRoom->RoomCode.ToString()));
		const FString ObjLabel = (bSplitHub && (CurRoom->bRoomCleared || bOpenPlaceholder))
			? TEXT("任选左翼、中路或右翼矿道，前往断脉总汇玄关（待布置怪物）")
			: (!CurRoom->CustomObjectiveText.IsEmpty()
				? CurRoom->CustomObjectiveText
				: DefaultThemeObjectiveText(CurRoom->Role, CurRoom->RoomCode, CurRoom->DisplayName));
		Obj.Text = FText::FromString(ObjLabel);
		if (!(bSplitHub && (CurRoom->bRoomCleared || bOpenPlaceholder)))
		{
			if (CurRoom->TargetKillCount > 0)
			{
				Obj.Current = CurRoom->KilledCount;
				Obj.Target = CurRoom->TargetKillCount;
			}
			else
			{
				// Structured 0/1 placeholder counter ready for future monster spawner attachment!
				Obj.Current = CurRoom->bRoomCleared ? 1 : 0;
				Obj.Target = 1;
			}
		}
		Obj.State = (bSplitHub && (CurRoom->bRoomCleared || bOpenPlaceholder))
			? ETrackedObjectiveState::Active
			: (CurRoom->bRoomCleared ? ETrackedObjectiveState::Completed : ETrackedObjectiveState::Active);

		FString HintStr;
		if (!CurRoom->CustomHintText.IsEmpty())
		{
			HintStr = CurRoom->CustomHintText;
		}
		else if (bOpenPlaceholder)
		{
			HintStr = bSplitHub
				? TEXT("接入刷怪前左/中/右三路铁闸门均保持敞开 · 可直接检查各路线，接入怪物后自动恢复战斗封锁")
				: (bBoss
					? TEXT("接入首领前入口暂不封锁 · 后续配置首领后自动恢复决战封锁")
					: TEXT("接入刷怪前出口铁闸门已敞开 · 后续配置怪物后自动恢复战斗封锁"));
		}
		else
		{
			HintStr = DefaultThemeHintText(CurRoom->Role, CurRoom->bRoomCleared);
		}
		Out.Hint = FText::FromString(HintStr);
		return true;
	}

	// 3A) Small Transition Room with ACTIVE Event-Triggered Combat Lock (Entry + Exit sealed until all monsters cleared!)
	if (CurRoom->bEventCombatLocked)
	{
		Out.Stage = FText::FromString(TEXT("突发战斗 · 出入口已封锁"));
		FTrackedObjectiveView& Obj = Out.Objectives.AddDefaulted_GetRef();
		Obj.Id = FName(*FString::Printf(TEXT("mine_cavern.event_combat.%s"), *CurRoom->RoomCode.ToString()));
		Obj.Text = FText::FromString(!CurRoom->CustomObjectiveText.IsEmpty()
			? CurRoom->CustomObjectiveText
			: TEXT("清理矿室内的全部怪物以解除门禁封锁"));
		if (CurRoom->TargetKillCount > 0)
		{
			Obj.Current = CurRoom->KilledCount;
			Obj.Target = CurRoom->TargetKillCount;
		}
		Obj.State = ETrackedObjectiveState::Active;
		Out.Hint = FText::FromString(CurRoom->TargetKillCount == 0
			? TEXT("对方恢复清醒后，与其交谈即可开启出入口")
			: TEXT("来路入口与前方出口铁闸门已封锁 · 清理完房内全部怪物后自动开启"));
		return true;
	}

	// 3) Small Transition Room with UNRESOLVED Red-Glow High-Risk Event (Exit Iron Portcullis LOCKED!)
	if (CurRoom->bHasCrimsonEventLock && !CurRoom->bEventResolved)
	{
		Out.Stage = FText::FromString(TEXT("高危抉择 · 出口已封锁"));
		FTrackedObjectiveView& Obj = Out.Objectives.AddDefaulted_GetRef();
		Obj.Id = FName(*FString::Printf(TEXT("mine_cavern.crimson.%s"), *CurRoom->RoomCode.ToString()));
		const FString EvName = CurRoom->EventDisplayName.IsEmpty() ? TEXT("高危异常") : CurRoom->EventDisplayName;
		Obj.Text = FText::FromString(FString::Printf(TEXT("面对红光高危事件：%s 并作出抉择"), *EvName));
		Obj.Current = 0;
		Obj.Target = 1;
		Obj.State = ETrackedObjectiveState::Active;
		Out.Hint = FText::FromString(TEXT("出口铁闸门已被封锁 · 无论成败，作出抉择后立即开启通路"));
		return true;
	}

	// 4) Small Transition Room with Resolved Crimson Event or Optional Gold Event (Open Passage!)
	Out.Stage = FText::FromString(TEXT("矿道探索"));
	FTrackedObjectiveView& Obj = Out.Objectives.AddDefaulted_GetRef();
	const FString NextTheme = FindNextThemeRoomName(CurRoom->NodeId);
	Obj.Id = FName(*FString::Printf(TEXT("mine_cavern.advance.%s"), *CurRoom->RoomCode.ToString()));
	Obj.Text = FText::FromString(FString::Printf(TEXT("继续深入，前往：%s"), *NextTheme));
	Obj.State = ETrackedObjectiveState::Active;

	if (CurRoom->bHasGoldEvent && !CurRoom->bEventResolved)
	{
		const FString EvName = CurRoom->EventDisplayName.IsEmpty() ? TEXT("金光事件") : CurRoom->EventDisplayName;
		Out.Hint = FText::FromString(FString::Printf(TEXT("室内留有金光奇遇「%s」（不锁门，可自由触发或直接前行）"), *EvName));
	}
	else if (CurRoom->bHasCrimsonEventLock && CurRoom->bEventResolved)
	{
		Out.Hint = FText::FromString(TEXT("高危抉择已完成 · 出口铁闸门已升起，可继续前进"));
	}
	else
	{
		Out.Hint = FText::FromString(TEXT("出口矿道畅通 · 沿矿道继续深入"));
	}
	return true;
}

void UMineCavernProgressionSubsystem::AppendTrackedTasks(const APawn* Viewer, TArray<FTrackedTaskView>& Out)
{
	for (auto It = ViewerLastRoom.CreateIterator(); It; ++It)
	{
		if (!It.Key().IsValid())
		{
			It.RemoveCurrent();
		}
	}
	if (!IsValid(Viewer) || !BoundGenerator.IsValid() || !BoundGenerator->IsLayoutReady())
	{
		return;
	}
	if (UDungeonRoomSubsystem::Supports(GetWorld()) && !UDungeonRoomSubsystem::IsDungeonPawn(Viewer))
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

void UMineCavernProgressionSubsystem::AppendJournalTasks(const APawn* Viewer, TArray<FTrackedTaskView>& Out)
{
	const int32 Before = Out.Num();
	AppendTrackedTasks(Viewer, Out);
	if (Out.Num() > Before)
	{
		Out.Last().Area = FText::Format(INVTEXT("白崖深窟 · {0}"), Out.Last().Area);
	}
}

bool UMineCavernProgressionSubsystem::ReadJournalDetails(
	const APawn* Viewer,
	const FTrackedTaskView& Task,
	FTaskJournalDetails& Out) const
{
	if (!Viewer || Task.Id != MineCavernTaskId || !BoundGenerator.IsValid())
	{
		return false;
	}

	Out.Introduction = INVTEXT("自白崖深窟探险营地直入矿洞深处：肃清矿工一区后将同步开启左翼、中路、右翼三条并行矿道，最终于断脉总汇玄关三线合流。任选一条路线抵达玄关即可迎战阶段首领；沿途红光高危事件封锁出口，金光奇遇可自由跳过。");
	Out.Reward = INVTEXT("击败断脉矿炉首领后开启终点宝库铁闸门，可搜刮 24K 领主宝箱并撤离。");

	const TArray<FMineCavernRoomProgressRep>& ProgressList = GetAuthoritativeOrReplicatedProgress();
	int32 CrimsonTotal = 0;
	int32 CrimsonDone = 0;
	for (const FMineCavernRoomProgressRep& Entry : ProgressList)
	{
		if (Entry.bHasCrimsonEventLock)
		{
			++CrimsonTotal;
			if (Entry.bEventResolved)
			{
				++CrimsonDone;
			}
		}
	}

	if (CrimsonTotal > 0)
	{
		FTrackedObjectiveView& Row = Out.Steps.AddDefaulted_GetRef();
		Row.Id = TEXT("mine_cavern.journal.crimson_all");
		Row.Text = INVTEXT("应对沿途红光高危事件抉择，解锁过渡矿道闸门");
		Row.Current = CrimsonDone;
		Row.Target = CrimsonTotal;
		Row.State = (CrimsonDone >= CrimsonTotal) ? ETrackedObjectiveState::Completed : ETrackedObjectiveState::Active;
	}

	for (const FMineCavernRoomProgressRep& Entry : ProgressList)
	{
		if (!Entry.bIsThemeCombatRoom)
		{
			continue;
		}
		FTrackedObjectiveView& Row = Out.Steps.AddDefaulted_GetRef();
		Row.Id = FName(*FString::Printf(TEXT("mine_cavern.theme.%s"), *Entry.RoomCode.ToString()));
		const FString Label = !Entry.CustomObjectiveText.IsEmpty()
			? Entry.CustomObjectiveText
			: DefaultThemeObjectiveText(Entry.Role, Entry.RoomCode, Entry.DisplayName);
		Row.Text = FText::FromString(FString::Printf(TEXT("%s：%s"), *Entry.DisplayName, *Label));
		Row.Current = (Entry.TargetKillCount > 0) ? Entry.KilledCount : (Entry.bRoomCleared ? 1 : 0);
		Row.Target = (Entry.TargetKillCount > 0) ? Entry.TargetKillCount : 1;
		Row.State = Entry.bRoomCleared
			? ETrackedObjectiveState::Completed
			: (Entry.bEncounterActive ? ETrackedObjectiveState::Active : ETrackedObjectiveState::Pending);
	}
	return true;
}

FString UMineCavernProgressionSubsystem::DebugDumpStateJson() const
{
	TSharedRef<FJsonObject> Root = MakeShared<FJsonObject>();
	Root->SetBoolField(TEXT("bound"), BoundGenerator.IsValid() && BoundGenerator->IsLayoutReady());
	Root->SetNumberField(TEXT("seed"), BoundGenerator.IsValid() ? BoundGenerator->GeneratedSeed : 0);
	Root->SetBoolField(TEXT("all_theme_cleared"), AreAllMajorThemeRoomsCleared());

	TArray<TSharedPtr<FJsonValue>> RoomsArr;
	for (const FMineCavernRoomProgressRep& Entry : GetAuthoritativeOrReplicatedProgress())
	{
		TSharedRef<FJsonObject> RO = MakeShared<FJsonObject>();
		RO->SetNumberField(TEXT("node_id"), Entry.NodeId);
		RO->SetStringField(TEXT("code"), Entry.RoomCode.ToString());
		RO->SetStringField(TEXT("name"), Entry.DisplayName);
		RO->SetStringField(TEXT("role"), Entry.Role);
		RO->SetStringField(TEXT("branch"), Entry.BranchTag);
		RO->SetBoolField(TEXT("crimson_lock"), Entry.bHasCrimsonEventLock);
		RO->SetBoolField(TEXT("gold_event"), Entry.bHasGoldEvent);
		RO->SetStringField(TEXT("event_name"), Entry.EventDisplayName);
		RO->SetBoolField(TEXT("event_resolved"), Entry.bEventResolved);
		RO->SetBoolField(TEXT("theme_combat"), Entry.bIsThemeCombatRoom);
		RO->SetBoolField(TEXT("encounter_active"), Entry.bEncounterActive);
		RO->SetBoolField(TEXT("room_cleared"), Entry.bRoomCleared);
		RO->SetBoolField(TEXT("placeholder_mode"), Entry.bUsesMonsterPlaceholder);
		RO->SetNumberField(TEXT("killed"), Entry.KilledCount);
		RO->SetNumberField(TEXT("target"), Entry.TargetKillCount);

		if (const FRoomRuntimeBinding* B = RoomBindings.Find(Entry.RoomCode))
		{
			if (const AMineCavernPortcullisGate* EG = B->EntryGate.Get())
			{
				RO->SetBoolField(TEXT("entry_gate_locked"), EG->IsGateLocked());
				RO->SetBoolField(TEXT("entry_gate_open"), EG->IsGateOpen());
			}
			RO->SetNumberField(TEXT("exit_gate_count"), B->ExitGates.Num());
			if (B->ExitGates.Num() > 0)
			{
				bool bAnyLocked = false;
				bool bAllOpen = true;
				for (const TWeakObjectPtr<AMineCavernPortcullisGate>& GW : B->ExitGates)
				{
					if (const AMineCavernPortcullisGate* XG = GW.Get())
					{
						bAnyLocked |= XG->IsGateLocked();
						bAllOpen &= XG->IsGateOpen();
					}
				}
				RO->SetBoolField(TEXT("exit_gate_locked"), bAnyLocked);
				RO->SetBoolField(TEXT("exit_gate_open"), bAllOpen);
			}
		}
		RoomsArr.Add(MakeShared<FJsonValueObject>(RO));
	}
	Root->SetArrayField(TEXT("rooms"), RoomsArr);

	FString OutStr;
	TSharedRef<TJsonWriter<>> Writer = TJsonWriterFactory<>::Create(&OutStr);
	FJsonSerializer::Serialize(Root, Writer);
	return OutStr;
}
