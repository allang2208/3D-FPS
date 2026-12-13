#include "../UI/ColdSteelDungeonFogCheckCommandlet.h"

#if WITH_EDITOR
#include "DungeonRandomEventNode.h"
#include "DungeonAttributeCheck.h"
#include "MineCavernDungeonGenerator.h"
#include "MineCavernProgressionSubsystem.h"
#include "../FPSGAMECharacter.h"
#include "../Monsters/FPSCombatHealthComponent.h"
#include "../Multiplayer/ColdSteelPlayerState.h"
#include "../Multiplayer/ColdSteelProfileTransfer.h"
#include "../Multiplayer/ColdSteelSharedInventorySubsystem.h"
#include "../Skills/SkillNetworkAuditCommandlet.h"
#include "../UI/ColdSteelCurrency.h"
#include "../UI/ColdSteelDungeonMap.h"
#include "../UI/ColdSteelStatusModel.h"
#include "Engine/Engine.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/CommandLine.h"
#include "Misc/ScopeExit.h"
#include "Serialization/JsonSerializer.h"

// -run=ColdSteelDungeonFogCheck -EventSettlement -NullRHI
// Exercises the actual authority handler with a listen host and a non-local pawn, without a NetDriver.
int32 UColdSteelDungeonFogCheckCommandlet::CheckEventSettlement()
{
	const FString Original = FCommandLine::Get();
	const FString Profile = TEXT("EventAudit_") + FGuid::NewGuid().ToString(EGuidFormats::Digits);
	FCommandLine::Set(*(Original + TEXT(" -ColdSteelProfile=") + Profile));
	TStrongObjectPtr<UGameInstance> GI(NewObject<UGameInstance>(GEngine));
	GI->InitializeStandalone(TEXT("EventSettlementAudit"));
	FCommandLine::Set(*Original);
	UWorld* World = GI->GetWorld();
	if (!World) return 2;
	ON_SCOPE_EXIT
	{
		World->NextURL.Reset();
		GI->Shutdown();
		GEngine->DestroyWorldContext(World);
		World->DestroyWorld(false);
	};
	auto* Host = GI->GetSubsystem<UColdSteelStatusModel>();
	if (!Host || !Host->IsAudit() || Host->ProfileSlot() != TEXT("ColdSteel_") + Profile || World->GetNetDriver()) return 2;
	int32 Checks = 0, Failures = 0;
	auto Expect = [&](bool Pass, const TCHAR* Label)
	{
		++Checks;
		if (!Pass) ++Failures;
		UE_LOG(LogTemp, Display, TEXT("[EventSettlement] %s %s"), Pass ? TEXT("PASS") : TEXT("FAIL"), Label);
		return Pass;
	};
	const FString Pool = UDungeonEventSystemTools::RunAttributeCheckAndPoolSelfTest();
	TSharedPtr<FJsonObject> Data;
	UE_LOG(LogTemp, Display, TEXT("[EventSettlement] %s"), *Pool);
	Expect(FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Pool), Data) && Data.IsValid()
		&& Data->GetBoolField(TEXT("soft_bounds_ok")) && Data->GetBoolField(TEXT("pool_ok"))
		&& Data->GetNumberField(TEXT("seeds")) == 1000, TEXT("attribute bounds and 1000 event-pool seeds"));

	FColdSteelDungeonMap Map;
	for (int32 I = 0; I <= 8; ++I)
	{
		auto& Node = Map.RoomNodes.Add(I);
		Node.NodeId = I;
		if (I < 8) Node.AdjacentNodeIds.Add(I + 1);
	}
	Map.RoomNodes[0].Visibility = EDungeonMapNodeVisibility::Visited;
	Map.RoomNodes[1].Visibility = EDungeonMapNodeVisibility::Scouted;
	Expect(Map.RevealNodesByDepth(6) == 6 && Map.RoomNodes[7].bScoutedByEvent
		&& Map.RoomNodes[8].Visibility == EDungeonMapNodeVisibility::Hidden && Map.RevealNodesByDepth(6) == 0,
		TEXT("lantern reveals six new layers beyond adjacency without advancing on replay"));

	auto* Local = World->SpawnActor<APlayerController>();
	auto* Remote = World->SpawnActor<ASkillAuditRemoteController>();
	auto* PS = World->SpawnActor<AColdSteelPlayerState>();
	auto* LocalPawn = World->SpawnActor<AFPSGAMECharacter>(FVector(-85, 0, 100), FRotator::ZeroRotator);
	auto* RemotePawn = World->SpawnActor<AFPSGAMECharacter>(FVector(85, 0, 100), FRotator::ZeroRotator);
	if (!Local || !Remote || !PS || !LocalPawn || !RemotePawn) return 2;
	Local->SetAsLocalPlayerController();
	Local->Possess(LocalPawn);
	Host->AttachPawn(LocalPawn);
	PS->SetOwner(Remote);
	PS->InitializeGuest(Profile + TEXT("_Guest"));
	PS->SetPlayerId(103);
	Remote->SetPlayerState(PS);
	Remote->Possess(RemotePawn);
	RemotePawn->SetPlayerState(PS);
	World->NextURL = TEXT("/Engine/Maps/Entry?listen");
	if (!Expect(World->GetNetMode() == NM_ListenServer && !RemotePawn->IsLocallyControlled()
		&& LocalPawn->IsLocallyControlled(), TEXT("isolated listen authority and remote pawn"))) return 2;
	for (auto* Pawn : { LocalPawn, RemotePawn })
	{
		auto* Vitals = Pawn->FindComponentByClass<UFPSCombatHealthComponent>();
		if (!Vitals) return 2;
		Vitals->Health = Vitals->MaxHealth = 100.f;
	}

	auto SpawnNode = [&](FName Id, int32 Seed = 1)
	{
		auto* Node = World->SpawnActor<ADungeonRandomEventNode>(FVector(0, 0, 100), FRotator::ZeroRotator);
		Node->EventId = Id;
		Node->EventSeed = Seed;
		Node->RoomCode = TEXT("M4");
		return Node;
	};
	auto* Chest = SpawnNode(TEXT("treasureVaultChest"));
	Chest->bVaultChestUnlocked = true;
	const auto BeforeHost = Host->Snapshot();
	Expect(!Chest->ResolveChoiceOnAuthority(Remote, 0).bConsumed && !Chest->bConsumedOnServer
		&& Host->ProfileView().Souls == BeforeHost.Souls, TEXT("unadmitted guest cannot use host profile"));
	auto Seed = BeforeHost;
	Seed.NetworkProfileId = FGuid::NewGuid();
	Seed.Souls = 3000;
	Seed.ServerSoulCredits = Seed.ServerSoulDebits = 0;
	Seed.DungeonRun = {};
	Seed.FormulaBuffs.Reset();
	auto* Guest = Host->CreateShadowModel(Seed);
	if (!Guest) return 2;
	PS->ShadowModel = Guest;
	RemotePawn->NetShadowProfile = Guest;
	ON_SCOPE_EXIT { PS->ShadowModel = nullptr; RemotePawn->NetShadowProfile = nullptr; };
	Expect(!Chest->ResolveChoiceOnAuthority(Remote, 0).bConsumed, TEXT("unattached shadow rejected"));
	Guest->AttachPawn(RemotePawn);
	PS->RoomTransferToken = FGuid::NewGuid();
	Expect(!Chest->ResolveChoiceOnAuthority(Remote, 0).bConsumed, TEXT("room transfer cannot race settlement"));
	PS->RoomTransferToken.Invalidate();
	Chest->bVaultChestUnlocked = false;
	Expect(!Chest->ResolveChoiceOnAuthority(Remote, 0).bConsumed, TEXT("sealed vault rejected"));
	Chest->bVaultChestUnlocked = true;
	Expect(!Chest->ResolveChoiceOnAuthority(Remote, 1).bConsumed && !Chest->ResolveChoiceOnAuthority(Remote, 7).bConsumed,
		TEXT("leave and invalid choices are free"));
	Chest->SetActorLocation(FVector(5000, 0, 100));
	Expect(!Chest->ResolveChoiceOnAuthority(Remote, 0).bConsumed, TEXT("out-of-range interaction rejected"));
	Chest->SetActorLocation(FVector(0, 0, 100));
	const int64 Revision = Guest->InventoryRevision();
	const auto Open = Chest->ResolveChoiceOnAuthority(Remote, 0);
	Expect(Open.bConsumed && Guest->ProfileView().Souls == 5000 && Guest->ProfileView().ServerSoulCredits == 2000
		&& Guest->InventoryRevision() == Revision + 1 && Guest->ProfileView().DungeonRun.Claimed.IsEmpty(),
		TEXT("runless guest chest credits 2000 once, no phantom claim"));
	const auto* Saved = Cast<UColdSteelProfileSave>(UGameplayStatics::LoadGameFromSlot(PS->CampfireGuestSlot(), 0));
	Expect(Saved && Saved->Profile.NetworkProfileId == Seed.NetworkProfileId && Saved->Profile.Souls == 5000
		&& Saved->Profile.CampfireInventoryRevision == Revision + 1, TEXT("guest checkpoint persisted to its own slot"));
	auto Mirror = Seed;
	Expect(ColdSteelCurrency::MergeServerCredits(Mirror, Guest->ProfileView())
		&& ColdSteelCurrency::MergeServerCredits(Mirror, Guest->ProfileView()) && Mirror.Souls == 5000,
		TEXT("replayed mirror does not duplicate currency"));
	Chest->ResolveChoiceOnAuthority(Local, 0);
	Chest->ResolveChoiceOnAuthority(Remote, 0);
	Expect(Host->ProfileView().Souls == BeforeHost.Souls && Guest->ProfileView().Souls == 5000
		&& Guest->InventoryRevision() == Revision + 1, TEXT("host and guest racing the same chest receive only one award"));

	// Run the real chunk handlers directly; the fixture has no NetDriver.
	auto SendChunks = [&](const FColdSteelProfile& State, auto&& Receive)
	{
		auto* Packet = NewObject<UColdSteelProfileSave>();
		Packet->Profile = State;
		TArray<uint8> Blob;
		if (!Expect(ColdSteelProfileTransfer::SaveToBlob(Packet, Blob) && ColdSteelProfileTransfer::BlobToSave(Blob),
			TEXT("profile envelope round-trips"))) return false;
		constexpr int32 Size = ColdSteelProfileTransfer::ChunkSize;
		const int32 Total = FMath::DivideAndRoundUp(Blob.Num(), Size);
		for (int32 I = 0; I < Total; ++I)
		{
			TArray<uint8> Chunk;
			Chunk.Append(Blob.GetData() + I * Size, FMath::Min(Size, Blob.Num() - I * Size));
			Receive(I, Total, Chunk);
		}
		return true;
	};
	// A name change proves an in-flight upload was accepted and merged rather than dropped.
	Expect(PS->GetPawn() == RemotePawn && PS->HasAuthority(), TEXT("upload pawn bound to authority player state"));
	auto SendStaleUpload = [&](FColdSteelProfile Previous, int32 UploadId)
	{
		Previous.Name = FString::Printf(TEXT("Audit%d"), UploadId);
		return SendChunks(Previous, [&](int32 I, int32 Total, const TArray<uint8>& Chunk)
		{
			PS->ServerSubmitProfileChunk_Implementation(UploadId, I, Total, Chunk, 0, RemotePawn, 0, 0, 0);
		}) && PS->GetShadowModel() == Guest && Guest->ProfileView().Name == Previous.Name;
	};
	Expect(SendStaleUpload(Seed, 1) && Guest->ProfileView().Souls == 5000 && Guest->InventoryRevision() == Revision + 1,
		TEXT("stale chunked profile upload cannot erase a guest reward"));

	auto Count = [&](const TCHAR* Id)
	{
		int64 Total = 0;
		for (const auto& Item : Guest->ProfileView().Items)
			if (Item.Definition == Id && (Item.Place == 0 || Item.Place == 5)) Total += Item.Count;
		return Total;
	};
	auto* Winch = SpawnNode(TEXT("shoringWinch"));
	auto Stock = Guest->Snapshot();
	Stock.Items.RemoveAll([](const auto& Item){ return Item.Definition == TEXT("wood"); });
	Guest->AdoptNetMirror(Stock);
	Expect(!Winch->ResolveChoiceOnAuthority(Remote, 2).bConsumed, TEXT("missing materials rejected by authority"));
	if (!ColdSteelInventory::Insert(Stock.Items, Guest->CreateItem(TEXT("wood"), 2))) return 2;
	Stock.Souls = ColdSteelCurrency::MaxSouls;
	Guest->AdoptNetMirror(Stock);
	const int64 Stones = Count(TEXT("enhancement_stone"));
	Expect(!Winch->ResolveChoiceOnAuthority(Remote, 2).bConsumed && !Winch->bConsumedOnServer
		&& Count(TEXT("wood")) == 2 && Count(TEXT("enhancement_stone")) == Stones && Guest->InventoryRevision() == Revision + 1,
		TEXT("failed final currency credit rolls back all items and offering"));
	Stock.Souls = 5000;
	Guest->AdoptNetMirror(Stock);
	const auto WinchResult = Winch->ResolveChoiceOnAuthority(Remote, 2);
	Expect(WinchResult.bConsumed && WinchResult.RevealedMapDepth == 2 && Count(TEXT("wood")) == 0
		&& Count(TEXT("enhancement_stone")) == Stones + 1 && Guest->ProfileView().Souls == 5500
		&& Guest->InventoryRevision() == Revision + 2, TEXT("retry consumes two wood and grants the full winch reward once"));

	auto* Bridge = SpawnNode(TEXT("cursedBrokenBridge"));
	auto* Gen = World->SpawnActor<AMineCavernDungeonGenerator>();
	auto* Progress = UMineCavernProgressionSubsystem::Get(World);
	if (!Gen || !Progress) return 2;
	Progress->BindGenerator(Gen);
	auto& Room = Gen->GetMutableRoomProgress().AddDefaulted_GetRef();
	Room.RoomCode = TEXT("M4");
	Room.bEventCombatLocked = true;
	Expect(!Bridge->CanInteract(Remote) && !Bridge->ResolveChoiceOnAuthority(Remote, 0).bConsumed
		&& Guest->InventoryRevision() == Revision + 2, TEXT("active ambush blocks a second wave"));
	Room.bEventCombatLocked = false;
	Expect(Bridge->CanInteract(Remote), TEXT("bridge retries available after combat"));
	auto Charged = Guest->Snapshot();
	UColdSteelStatusModel::StageDungeonBuff(Charged, TEXT("mirrorInsight"), {{TEXT("eventCheckRateBonusPct"), 15.f}}, 0.f, 3);
	Charged.Souls = 1887;
	Guest->AdoptNetMirror(Charged);
	Expect(!Bridge->ResolveChoiceOnAuthority(Remote, 1).bConsumed && Guest->EventCheckBonusCharges() == 3
		&& Guest->ProfileView().Souls == 1887, TEXT("insufficient souls do not spend an insight charge"));
	Charged.Souls = 5500;
	bool bSawFailure = false;
	for (int32 I = 1; I <= 32 && !bSawFailure; ++I)
	{
		Guest->AdoptNetMirror(Charged);
		auto* Trial = SpawnNode(TEXT("cursedBrokenBridge"), I);
		const auto Res = Trial->ResolveChoiceOnAuthority(Remote, 1);
		if (Res.OutcomeType != EDungeonEventOutcomeType::TrapDebuff) continue;
		bSawFailure = true;
		Expect(!Res.bConsumed && !Trial->bConsumedOnServer && Guest->EventCheckBonusCharges() == 2
			&& Guest->ProfileView().Souls == 3612 && Guest->ProfileView().ServerSoulDebits == 1888,
			TEXT("repeatable bridge failure spends one charge and 1888 souls"));
		auto Owner = Charged;
		Expect(ColdSteelCurrency::MergeServerCredits(Owner, Guest->ProfileView())
			&& ColdSteelCurrency::MergeServerCredits(Owner, Guest->ProfileView()) && Owner.Souls == 3612,
			TEXT("repeated mirror debit applied exactly once"));
		Expect(SendStaleUpload(Charged, 2) && Guest->ProfileView().Souls == 3612 && Guest->EventCheckBonusCharges() == 2,
			TEXT("stale chunked upload cannot refund the bridge debit or charge"));
	}
	Expect(bSawFailure, TEXT("bridge failure path exercised"));
	auto Running = Guest->Snapshot();
	Running.DungeonRun.RunId = Profile;
	Guest->AdoptNetMirror(Running);
	auto* RunChest = SpawnNode(TEXT("treasureVaultChest"), 77);
	RunChest->bVaultChestUnlocked = true;
	Expect(RunChest->ResolveChoiceOnAuthority(Remote, 0).bConsumed && Guest->HasDungeonClaim(RunChest->GetClaimKey())
		&& Guest->ProfileView().Souls == Running.Souls + 2000, TEXT("active run records reward and claim together"));
	auto* RestoredChest = SpawnNode(TEXT("treasureVaultChest"), 77);
	RestoredChest->bVaultChestUnlocked = true;
	RestoredChest->ResolveChoiceOnAuthority(Remote, 0);
	Expect(!RestoredChest->CanInteract(Remote) && Guest->ProfileView().Souls == Running.Souls + 2000,
		TEXT("reconstructed node respects the saved per-run claim"));
	auto* Shared = World->GetSubsystem<UColdSteelSharedInventorySubsystem>();
	if (!Shared || !Shared->InitializeAuthority()) return 2;
	auto Full = Guest->Snapshot();
	Full.Items.RemoveAll([](const auto& Item){ return Item.Place == 0; });
	const auto Filler = Guest->CreateItem(TEXT("ironOre"), 1);
	if (!Expect(Filler.Width == 1 && Filler.Height == 1, TEXT("one-cell inventory fixture"))) return 2;
	const int32 Cells = ColdSteelInventory::BagRows(Full.Items) * 18;
	for (int32 I = 0; I < Cells; ++I)
	{
		auto Item = Guest->CreateItem(TEXT("ironOre"), 1);
		Item.Place = 0;
		Item.Cell = I;
		Full.Items.Add(MoveTemp(Item));
	}
	Guest->AdoptNetMirror(Full);
	const int32 OldDrops = Shared->Data().Drops.Num();
	auto* Remains = SpawnNode(TEXT("mimicCallerRemains"), 78);
	const auto Overflow = Remains->ResolveChoiceOnAuthority(Remote, 0);
	Remains->ResolveChoiceOnAuthority(Local, 0);
	const auto* Disk = Cast<UColdSteelProfileSave>(UGameplayStatics::LoadGameFromSlot(PS->CampfireGuestSlot(), 0));
	const auto* WorldDisk = Cast<UColdSteelSharedInventorySave>(UGameplayStatics::LoadGameFromSlot(Shared->WorldKey(), 0));
	Expect(Overflow.bConsumed && Guest->InventoryRevision() == Full.CampfireInventoryRevision + 1
		&& Disk && Disk->Profile.DungeonRun.Claimed.Contains(Remains->GetClaimKey()) && Disk->Profile.Souls == Full.Souls + 380
		&& Count(TEXT("enhancement_stone")) == 0 && Shared->Data().Drops.Num() == OldDrops + 1
		&& WorldDisk && WorldDisk->Data.Drops.Num() == OldDrops + 1 && WorldDisk->Data.Drops.Last().Count == 3
		&& WorldDisk->Data.Drops.Last().Definition == TEXT("enhancement_stone"),
		TEXT("full backpack commits guest currency, claim and a single shared ground stack"));
	auto* Pact = SpawnNode(TEXT("demonStatue"));
	const auto* LocalVitals = LocalPawn->FindComponentByClass<UFPSCombatHealthComponent>();
	const float BeforePactHp = LocalVitals->Health, BeforePactMana = Host->ProfileView().Mana;
	Host->AuditFailNextSave = true;
	Expect(!Pact->ResolveChoiceOnAuthority(Local, 0).bConsumed && !Pact->bConsumedOnServer && !Host->AuditFailNextSave
		&& LocalVitals->Health == BeforePactHp && Host->ProfileView().Health == BeforePactHp
		&& Host->ProfileView().Mana == BeforePactMana, TEXT("failed demon pact restores nonlethal HP and keeps mana"));
	auto* Shrine = SpawnNode(TEXT("goddessStatue"));
	Host->AuditFailNextSave = true;
	Expect(!Shrine->ResolveChoiceOnAuthority(Local, 0).bConsumed && !Shrine->bConsumedOnServer
		&& !Host->AuditFailNextSave && Host->ProfileView().FormulaBuffs.Num() == BeforeHost.FormulaBuffs.Num(),
		TEXT("injected host save failure leaves the node and buff untouched"));
	Expect(Shrine->ResolveChoiceOnAuthority(Local, 0).bConsumed && Host->ProfileView().FormulaBuffs.ContainsByPredicate(
		[](const auto& Buff){ return Buff.Id == TEXT("goddessWarBless") && Buff.RemainingSeconds == 600.f; }),
		TEXT("host may retry after a failed save"));

	// Use the isolated local profile as the owner receiving the real bridge debit. A slower
	// snapshot from before that event must not subsequently restore either the souls or charge.
	auto* OwnerPS = World->SpawnActor<AColdSteelPlayerState>();
	if (!OwnerPS) return 2;
	OwnerPS->SetOwner(Local);
	Local->SetPlayerState(OwnerPS);
	LocalPawn->SetPlayerState(OwnerPS);
	Host->AdoptNetMirror(Charged);
	auto ReceiveMirror = [&](const FColdSteelProfile& Snapshot, uint32 TransferId)
	{
		return SendChunks(Snapshot, [&](int32 I, int32 Total, const TArray<uint8>& Chunk)
		{
			OwnerPS->ClientReceiveProfileChunk_Implementation(TransferId, I, Total, Chunk, LocalPawn, 0, 0., 0);
		});
	};
	Expect(ReceiveMirror(Running, 1) && Host->InventoryRevision() == Running.CampfireInventoryRevision
		&& Host->ProfileView().Souls == 3612 && Host->EventCheckBonusCharges() == 2
		&& Host->ProfileView().DungeonRun.RunId == Profile, TEXT("owner mirror applies bridge debit, charge and run"));
	Expect(ReceiveMirror(Charged, 2) && Host->InventoryRevision() == Running.CampfireInventoryRevision
		&& Host->ProfileView().Souls == 3612 && Host->EventCheckBonusCharges() == 2
		&& Host->ProfileView().DungeonRun.RunId == Profile, TEXT("older owner mirror cannot restore debit or charge"));
	UE_LOG(LogTemp, Display, TEXT("[EventSettlement] checks=%d failures=%d transport=false"), Checks, Failures);
	return Failures ? 1 : 0;
}
#endif
