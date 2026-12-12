// Source/FPSGAME/Dungeons/DungeonRandomEventNode.cpp
// Host SHA-256 (UTF-8, LF) 72fb6fb8463240e3ade4e2d8bad087dc7cc3dd01be60de3440984c2a40713102

// L13-15
#include "../Monsters/BlueCrystalKnight.h"
#include "../Monsters/ScorchedFireMage.h"
#include "../Monsters/BlueCrystalKnightAttacks.h"

// L136-143
constexpr TCHAR LostBookAltarPath[] =
	TEXT("/Game/Dungeons/UniversalEvents/MineEvents/Meshes/SM_DungeonEvent_LostSpellbook.SM_DungeonEvent_LostSpellbook");
constexpr TCHAR LostBookMeshPath[] =
	TEXT("/Game/Dungeons/UniversalEvents/MineEvents/Meshes/SM_DungeonEvent_LostSpellbook_Book.SM_DungeonEvent_LostSpellbook_Book");
constexpr TCHAR BrokenCrystalDaggerMeshAssetPath[] =
	TEXT("/Game/Dungeons/UniversalEvents/MineEvents/Meshes/SM_DungeonEvent_BrokenCrystalDagger.SM_DungeonEvent_BrokenCrystalDagger");
constexpr TCHAR BrokenCrystalDaggerWispMeshAssetPath[] =
	TEXT("/Game/Dungeons/UniversalEvents/MineEvents/Meshes/SM_DungeonEvent_BrokenCrystalDagger_Wisp.SM_DungeonEvent_BrokenCrystalDagger_Wisp");

// L589
constexpr float BrokenCrystalDaggerBeaconGlowIntensityCd = 3.8f;

// L1194-1204
	if (UWorld* World = GetWorld())
	{
		World->GetTimerManager().ClearTimer(TrialDialogueSafetyTimer);
		World->GetTimerManager().ClearTimer(TrialRosterTimer);
		if (HasAuthority() && bTrialDialogueOpened && !bTrialDialogueCompleted && EndPlayReason==EEndPlayReason::Destroyed)
			for (auto Previous : TrialParticipants)
				if (auto* PC=Cast<AFPSGAMEPlayerController>(Previous.Get()))
					PC->ClientCloseKeepsakeDialogue(this,FString(),FString());
	}
	SpawnedTrial.Reset();
	TrialParticipants.Reset();

// L3648
	const bool bKeepsake = IsBrokenCrystalDagger() || IsLostSpellbook();

// L3728-3729
																	: (bKeepsake
																		? (IsLostSpellbook() ? LostBookAltarPath : BrokenCrystalDaggerMeshAssetPath)

// L3835-3836
													: (bKeepsake
														? FVector(1.08f, 1.08f, 1.04f)

// L3961-3965
		else if (bKeepsake)
		{
			// Soft cool sapphire-lunar fill framing the 1.35x snapped Crystal Dagger pedestal (Z=64..90 cm) from player +X front.
			BeaconGlowLight->SetRelativeLocation(FVector(36.f, 0.f, 108.f));
			BeaconGlowLight->SetAttenuationRadius(420.f);

// L4045-4060
	RefreshBrokenDaggerVisuals();
	if (IsLostSpellbook() && !SpellbookMesh && PropMesh && GetNetMode() != NM_DedicatedServer)
	{
		SpellbookMesh = NewObject<UStaticMeshComponent>(this, TEXT("PavelSpellbook"));
		SpellbookMesh->SetupAttachment(PropMesh);
		SpellbookMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		SpellbookMesh->SetGenerateOverlapEvents(false);
		SpellbookMesh->SetCanEverAffectNavigation(false);
		SpellbookMesh->SetVisibleInRayTracing(false);
		SpellbookMesh->bAffectDistanceFieldLighting = false;
		SpellbookMesh->SetReceivesDecals(false);
		SpellbookMesh->SetCullDistance(4500.f);
		SpellbookMesh->SetStaticMesh(LoadObject<UStaticMesh>(nullptr, LostBookMeshPath));
		SpellbookMesh->RegisterComponent();
	}
	if (SpellbookMesh) SpellbookMesh->SetHiddenInGame(!IsLostSpellbook() || bConsumedOnServer);

// L4121-4122
														: (bKeepsake
															? BrokenCrystalDaggerBeaconGlowIntensityCd

// L4300
	if (SpellbookMesh && bConsumedOnServer) SpellbookMesh->SetHiddenInGame(true);

// L4363-4364
													: ((IsBrokenCrystalDagger() || IsLostSpellbook())
														? BrokenCrystalDaggerBeaconGlowIntensityCd

// L4518-4522
	if (IsLostSpellbook()) return TEXT("遗失的魔法书");
	if (IsBrokenCrystalDagger())
	{
		return TEXT("折断的晶牙匕首");
	}

// L4628-4632
	if (IsLostSpellbook()) return TEXT("矿洞专属 · 蓝晶石台");
	if (IsBrokenCrystalDagger())
	{
		return TEXT("矿洞专属 · 蓝晶残刃遗迹");
	}

// L4738-4742
	if (IsLostSpellbook()) return bCanAct ? TEXT("翻看") : TEXT("石台已空");
	if (IsBrokenCrystalDagger())
	{
		return bCanAct ? TEXT("查探") : TEXT("残刃已寂");
	}

// L4851-4858
	else if (IsLostSpellbook())
	{
		Intro.Text = TEXT("幽蓝的矿脉绕着八角石台长了半圈。台心搁着一本紫皮金边的魔法书，书脊裂开了，几张松脱的书页却紧紧贴在一起。\n\n你拂去封面上的石粉，露出一行烫金的小字——「给我亲爱的帕维尔」。指尖划过最后一个字，纸页间忽然透出一线火光。岩壁深处，有人跟着你念了一遍这个名字。");
	}
	else if (IsBrokenCrystalDagger())
	{
		Intro.Text = TEXT("幽蓝魔晶簇沿着斑驳风化的八角古石台后侧半环丛生，冷冽幽光映出石台顶面一道深邃的星纹裂隙。半截精锻星纹握柄与断残白晶刃根以斜角深深卡在裂隙之中，崩裂的另一截尖锐晶牙刃尖则静静横卧在右侧石面上，细碎的洁白晶屑沿着断口微弱搏动，一缕冷蓝灵韵仍在断痕之间幽幽低鸣。\n\n凑近细看，斑驳的星纹握柄侧沿刻着一行早已磨得发亮的小字——「给我的最爱，安娜」。你打算如何处置这柄折断的晶牙匕首？");
	}

// L5027-5056
	if (IsLostSpellbook())
	{
		Choices.Add(MakeSimpleChoice(TEXT("修复魔法书"), TEXT(""), TEXT("进入一场极难的战斗"), true, true));
		Choices.Add(MakeSimpleChoice(TEXT("摧毁魔法书"), TEXT(""), TEXT("进入一场简单战斗"), false, true));
		Choices.Add(MakeSimpleChoice(TEXT("暂时离开"), TEXT(""), TEXT("可以稍后折返"), false, false, true));
		return Choices;
	}
	if (IsBrokenCrystalDagger())
	{
		Choices.Add(MakeSimpleChoice(
			TEXT("尝试修复匕首"),
			TEXT(""),
			TEXT("进入一场非常艰难的战斗"),
			true,
			true));
		Choices.Add(MakeSimpleChoice(
			TEXT("尝试销毁匕首"),
			TEXT(""),
			TEXT("进入一场简单的战斗"),
			false,
			true));
		Choices.Add(MakeSimpleChoice(
			TEXT("暂不触碰，转身离开"),
			TEXT(""),
			(bLocksExitGate && !bConsumedOnServer) ? TEXT("出口仍封锁，试试找找别的路") : TEXT("暂不触碰，可稍后折返"),
			false,
			false,
			true));
		return Choices;
	}

// L6348-6496
APawn* ADungeonRandomEventNode::SpawnKeepsakeTrial(APawn* PlayerPawn)
{
	UWorld* World = GetWorld();
	if (!HasAuthority() || !World || !IsValid(PlayerPawn))
	{
		return nullptr;
	}

	const FVector NodeLoc = GetActorLocation();
	const float BaseYawRad = FMath::DegreesToRadians(GetActorRotation().Yaw);
	TArray<FVector> UsedSpots;
	FVector FloorPos = FVector::ZeroVector;
	FString SourceTag;
	bool bFound = PickAmbushSpotForMember(/*bPreferBackSpot=*/true, 55.f, 120.f, PlayerPawn, UsedSpots, FloorPos, SourceTag);
	if (!bFound)
	{
		if (!AmbushSpawnAnchors.IsEmpty())
		{
			FloorPos = AmbushSpawnAnchors[0];
			SourceTag = TEXT("AuthoredAnchorLastResort");
		}
		else
		{
			FloorPos = NodeLoc + FVector(FMath::Cos(BaseYawRad) * 260.f, FMath::Sin(BaseYawRad) * 260.f, 0.f);
			SourceTag = TEXT("GeometricLastResort");
		}
	}

	const FVector SpawnLoc = FloorPos + FVector(0.f, 0.f, 122.f);
	const FVector ToPlayer = PlayerPawn->GetActorLocation() - SpawnLoc;
	const FRotator FacePlayer(0.f, ToPlayer.Rotation().Yaw, 0.f);

	FActorSpawnParameters SP;
	SP.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AdjustIfPossibleButAlwaysSpawn;
	APawn* Trial = nullptr;
	if (IsLostSpellbook())
	{
		auto* Mage = World->SpawnActor<AScorchedFireMage>(SpawnLoc, FacePlayer, SP);
		if (!IsValid(Mage)) return nullptr;
		Mage->ConfigureBookTrial(this);
		Mage->Tags.AddUnique(TEXT("DungeonEvent.LostSpellbookTrialMage"));
		Trial = Mage;
	}
	else
	{
		auto* Knight = World->SpawnActor<ABlueCrystalKnight>(SpawnLoc, FacePlayer, SP);
		if (!IsValid(Knight)) return nullptr;
		Knight->HomeLocation = SpawnLoc;
		Knight->Tags.AddUnique(TEXT("DungeonEvent.BrokenDaggerTrialKnight"));
		Knight->ConfigureForBrokenDaggerTrial(this);
		Trial = Knight;
	}
	Trial->Tags.AddUnique(TEXT("DungeonEvent.AmbushMonster"));
	SpawnedTrial = Trial;
	SpawnedAmbushMonsters.Add(Trial);
	TrialParticipants.Reset();
	bTrialDialogueOpened = bTrialDialogueCompleted = false;
	if (!Trial->GetController()) Trial->SpawnDefaultController();
	if (auto* AI = Cast<AMonsterAIController>(Trial->GetController()))
	{
		AI->SetEncounterTarget(PlayerPawn);
		AI->UpdateKnowledge();
	}
	return Trial;
}

TArray<AActor*> ADungeonRandomEventNode::SpawnKeepsakeDestroySquad(APawn* PlayerPawn)
{
	TArray<AActor*> SpawnedList;
	UWorld* World = GetWorld();
	if (!HasAuthority() || !World || !IsValid(PlayerPawn))
	{
		return SpawnedList;
	}

	const FVector NodeLoc = GetActorLocation();
	const float BaseYawRad = FMath::DegreesToRadians(GetActorRotation().Yaw);
	const TArray<UClass*> SquadClasses = {
		ABlueCrystalOreSpider::StaticClass(),
		ABlueCrystalOreSpider::StaticClass(),
		ABlueCrystalResearcher::StaticClass()
	};

	TArray<FVector> UsedSpots;
	for (int32 i = 0; i < SquadClasses.Num(); ++i)
	{
		const bool bIsSpider = (SquadClasses[i] == ABlueCrystalOreSpider::StaticClass());
		const bool bPreferBackSpot = !bIsSpider;
		const float CapR = bIsSpider ? 60.f : 40.f;
		const float CapH = bIsSpider ? 80.f : 96.f;

		FVector FloorPos = FVector::ZeroVector;
		FString SourceTag;
		bool bFound = PickAmbushSpotForMember(bPreferBackSpot, CapR, CapH, PlayerPawn, UsedSpots, FloorPos, SourceTag);
		if (!bFound)
		{
			if (!AmbushSpawnAnchors.IsEmpty())
			{
				FloorPos = AmbushSpawnAnchors[i % AmbushSpawnAnchors.Num()];
				SourceTag = TEXT("AuthoredAnchorLastResort");
			}
			else
			{
				const float FallbackAng = BaseYawRad + FMath::DegreesToRadians((i - 1) * 58.f);
				FloorPos = NodeLoc + FVector(FMath::Cos(FallbackAng) * 245.f, FMath::Sin(FallbackAng) * 245.f, 0.f);
				SourceTag = TEXT("GeometricLastResort");
			}
		}

		UsedSpots.Add(FloorPos);
		const float HalfHeightZ = bIsSpider ? 82.f : 98.f;
		const FVector SpawnLoc = FloorPos + FVector(0.f, 0.f, HalfHeightZ);
		const FVector ToPlayer = PlayerPawn->GetActorLocation() - SpawnLoc;
		const FRotator FacePlayer(0.f, ToPlayer.Rotation().Yaw, 0.f);

		FActorSpawnParameters SP;
		SP.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AdjustIfPossibleButAlwaysSpawn;

		if (AMinerZombie* Monster = Cast<AMinerZombie>(World->SpawnActor<AActor>(SquadClasses[i], SpawnLoc, FacePlayer, SP)))
		{
			Monster->SpawnPosition = SpawnLoc;
			Monster->Tags.AddUnique(TEXT("DungeonEvent.AmbushMonster"));
			Monster->Tags.AddUnique(IsLostSpellbook() ? TEXT("DungeonEvent.LostSpellbookDestroyAmbush") : TEXT("DungeonEvent.BrokenDaggerDestroyAmbush"));
			if (!Monster->GetController())
			{
				Monster->SpawnDefaultController();
			}
			if (auto* AI = Cast<AMonsterAIController>(Monster->GetController()))
			{
				AI->SetEncounterTarget(PlayerPawn);
				AI->UpdateKnowledge();
			}
			SpawnedList.Add(Monster);
		}
	}

	// A partial keepsake ambush must not spend the one-shot choice or seal the doors.
	if (SpawnedList.Num() != SquadClasses.Num()
		|| SpawnedList.ContainsByPredicate([](AActor* Member) { return !IsValid(Member); }))
	{
		for (AActor* Member : SpawnedList)
			if (IsValid(Member)) Member->Destroy();
		return {};
	}
	for (AActor* Member : SpawnedList) SpawnedAmbushMonsters.Add(Member);
	UE_LOG(LogTemp, Display, TEXT("[DungeonRandomEvent] %s Option 2 spawned %d/3 (2 OreSpiders + 1 Researcher) in room=%s"),
		*EventId.ToString(), SpawnedList.Num(), *RoomCode);
	return SpawnedList;
}

// L6783-6886
bool ADungeonRandomEventNode::EligibleForTrial(APlayerController* PC) const
{
	if (!IsValid(PC) || PC->GetWorld()!=GetWorld()) return false;
	const APawn* Player = PC->GetPawn();
	if (!IsValid(Player)) return false;
	const auto* Vitals = Player->FindComponentByClass<UFPSCombatHealthComponent>();
	if (Vitals && Vitals->IsDead()) return false;
	auto* Progress = UMineCavernProgressionSubsystem::Get(GetWorld());
	FBox Bounds(ForceInit);
	FVector Center;
	if (Progress && Progress->GetGeneratedRoomBounds(FName(*RoomCode),Bounds,Center))
		return Bounds.ExpandBy(150.f).IsInsideOrOn(Player->GetActorLocation());
	return FVector::DistSquared(Player->GetActorLocation(),GetActorLocation())<=FMath::Square(3500.f);
}

void ADungeonRandomEventNode::RefreshTrialParticipants()
{
	if (!HasAuthority() || !GetWorld() || !bTrialDialogueOpened || bTrialDialogueCompleted) return;
	TArray<AFPSGAMEPlayerController*,TInlineAllocator<4>> Open;
	TSet<TWeakObjectPtr<APlayerController>> Present;
	for (auto It=GetWorld()->GetPlayerControllerIterator(); It; ++It)
	{
		auto* PC = Cast<AFPSGAMEPlayerController>(It->Get());
		if (!EligibleForTrial(PC)) continue;
		Present.Add(PC);
		if (!TrialParticipants.Contains(PC)) Open.Add(PC);
	}
	for (auto Previous : TrialParticipants)
	{
		if (!Present.Contains(Previous))
			if (auto* PC=Cast<AFPSGAMEPlayerController>(Previous.Get()))
				PC->ClientCloseKeepsakeDialogue(this,FString(),FString());
	}
	// Publish the full roster before any local RPC can acknowledge synchronously.
	TrialParticipants = MoveTemp(Present);
	for (auto* PC : Open)
	{
		if (bTrialDialogueCompleted) break;
		if (IsValid(PC)) PC->ClientOpenKeepsakeDialogue(this,IsLostSpellbook());
	}
}

void ADungeonRandomEventNode::NotifyTrialReadyForDialogue(APawn* Trial)
{
	UWorld* World = GetWorld();
	if (!HasAuthority() || !World || bTrialDialogueOpened || bTrialDialogueCompleted
		|| !IsValid(Trial) || Trial != SpawnedTrial.Get() || !bConsumedOnServer) return;
	bTrialDialogueOpened = true;
	RefreshTrialParticipants();
	if (bTrialDialogueCompleted) return;
	if (TrialParticipants.IsEmpty())
	{
		CompleteTrialDialogueOnAuthority(nullptr);
		return;
	}
	// No persistent tick. A late join, a disconnect or a death can change the
	// participants only while this room is waiting for the shared confirmation.
	World->GetTimerManager().SetTimer(TrialRosterTimer,this,
		&ADungeonRandomEventNode::RefreshTrialParticipants,.5f,true);
	World->GetTimerManager().SetTimer(TrialDialogueSafetyTimer,
		FTimerDelegate::CreateWeakLambda(this, [this]() { CompleteTrialDialogueOnAuthority(nullptr); }), 60.f, false);
}

void ADungeonRandomEventNode::CompleteTrialDialogueOnAuthority(APlayerController* PC)
{
	UWorld* World = GetWorld();
	if (!HasAuthority() || !World || bTrialDialogueCompleted || !bConsumedOnServer
		|| (!IsLostSpellbook() && !IsBrokenCrystalDagger())) return;
	if (!bTrialDialogueOpened)
	{
		// A destroyed trial must not permanently seal a room or grant an alliance.
		// No player RPC may take this path.
		if (!PC && !IsActorBeingDestroyed())
		{
			bTrialDialogueCompleted = true;
			if (auto* Prog = UMineCavernProgressionSubsystem::Get(World))
				Prog->UnlockRoomExitForEventCombat(FName(*RoomCode));
		}
		return;
	}
	if (PC && (!TrialParticipants.Contains(PC) || !EligibleForTrial(PC))) return;
	bTrialDialogueCompleted = true;
	World->GetTimerManager().ClearTimer(TrialDialogueSafetyTimer);
	World->GetTimerManager().ClearTimer(TrialRosterTimer);
	TrialParticipants.Reset();

	const bool bBook = IsLostSpellbook();
	FString Allies = bBook ? TEXT("帕维尔") : TEXT("安娜");
	if (auto* Prog = UMineCavernProgressionSubsystem::Get(World))
	{
		if (bBook) Prog->SetLostSpellbookMageAllied(true);
		else Prog->SetBrokenDaggerKnightAllied(true);
		if (Prog->IsLostSpellbookMageAllied() && Prog->IsBrokenDaggerKnightAllied())
			Allies = TEXT("安娜和帕维尔");
		Prog->UnlockRoomExitForEventCombat(FName(*RoomCode));
	}
	if (auto* Mage = Cast<AScorchedFireMage>(SpawnedTrial.Get())) Mage->BeginArcaneFadeOut();
	if (auto* Knight = Cast<ABlueCrystalKnight>(SpawnedTrial.Get())) Knight->BeginArcaneFadeOut(2.10f);
	const FString Title = bBook ? TEXT("帕维尔恢复了清醒") : TEXT("安娜恢复了清醒");
	const FString Detail = FString::Printf(TEXT("出入口已开启 · %s将在断脉矿炉与你并肩迎战「魔晶构造体」"), *Allies);
	for (FConstPlayerControllerIterator It = World->GetPlayerControllerIterator(); It; ++It)
		if (auto* FPSPC = Cast<AFPSGAMEPlayerController>(It->Get()))
			FPSPC->ClientCloseKeepsakeDialogue(this, Title, Detail);
}

// L6911
	const bool bKeepsake = IsBrokenCrystalDagger() || IsLostSpellbook();

// L6926
		&& !bShoringWinch && !bKeepsake && !bSingingMiner && !bCursedBridge && !bResonantStalactite

// L6998-6999
			: (bKeepsake
			? IsLostSpellbook() ? TEXT("石台上只剩下几缕余烬，封面上的字迹已随火光消失。") : TEXT("石台裂隙中的冷蓝残光已归于沉寂，折断的晶牙匕首静静安卧在蓝晶丛中。")

// L7044
	const uint32 EventSalt = bChest ? 541u : (bGoddess ? 997u : (bDemon ? 1483u : (bEerieMirror ? 1759u : (bCart ? 2027u : (bLedger ? 2659u : (bCrystal ? 3217u : (bDynamite ? 3823u : (bToxicGas ? 4421u : (bRationCache ? 5003u : (bCanaryCage ? 5641u : (bSpiritShrine ? 6217u : (bKarstSpring ? 6841u : (bLanternCode ? 7457u : (bShoringWinch ? 8089u : (bKeepsake ? (IsLostSpellbook() ? 8893u : 8677u) : (bSingingMiner ? 9011u : (bCursedBridge ? 9293u : (bSymbioticAltar ? 9539u : (bLostResearcher ? 9817u : 131u)))))))))))))))))));

// L7067-7068
	bool bKeepsakeRepairTrial = false;
	bool bKeepsakeDestroyAmbush = false;

// L7184
		if (bKeepsakeRepairTrial) SpawnedTrial.Reset();

// L7187-7200
	auto LockEncounter = [&](const TCHAR* Objective)
	{
		auto* Progress = UMineCavernProgressionSubsystem::Get(GetWorld());
		if (!Progress || RoomCode.IsEmpty()) return;
		TArray<AActor*> Wave;
		// Covenant trials unlock by dialogue completion instead of a kill.
		if (!bKeepsakeRepairTrial)
		{
			for (int32 I = PreviousMonsterCount; I < SpawnedAmbushMonsters.Num(); ++I)
				if (AActor* Member = SpawnedAmbushMonsters[I].Get()) Wave.Add(Member);
		}
		Progress->LockRoomExitForEventCombat(FName(*RoomCode), FText::FromString(Objective), Wave);
	};
	const TCHAR* CombatObjective = TEXT("清理房内全部伏击怪物以开启来路与出口门禁");

// L7755-7788
	else if (IsLostSpellbook())
	{
		Result.OutcomeType = EDungeonEventOutcomeType::TrapAmbush;
		if (ChoiceIndex == 0)
		{
			bKeepsakeRepairTrial = true;
			CustomAmbushNarrative = TEXT("你把散页按回书脊，断开的金线一针针自行缝合。火光从书页间升起，凝成一个手握法杖的人影。他的嘴唇无声地动了动，眼里的蓝晶却先亮了起来。");
			CustomAmbushBadge = TEXT("侵蚀魔法师·帕维尔现身 · 出入口封锁 · 将生命压至51%唤回清醒");
		}
		else
		{
			bKeepsakeDestroyAmbush = true;
			CustomAmbushNarrative = TEXT("你扯断金线，书页在掌心卷成了灰。石台后的矿脉随即迸裂，几道黑影从碎晶间扑了出来。");
			CustomAmbushBadge = TEXT("魔法书已摧毁 · 出入口封锁 · 蓝晶矿石蜘蛛 ×2 + 蓝晶研究员 ×1");
		}
	}
	else if (bKeepsake)
	{
		// Mine-Exclusive Event #12: Broken Crystal Dagger (M18/M20/M22/M24/M26 only, max 1 per run).
		if (ChoiceIndex == 0)
		{
			Result.OutcomeType = EDungeonEventOutcomeType::TrapAmbush;
			bKeepsakeRepairTrial = true;
			CustomAmbushNarrative = TEXT("你将崩断的晶牙刃尖缓缓拼回断口——刺骨蓝辉骤然绽放！被魔晶吞噬心智的「侵蚀骑士·安娜」循着旧刃共鸣降临矿室，来路入口与前方出口铁闸门同时轰然落下！");
			CustomAmbushBadge = TEXT("侵蚀骑士现身 · 出入口门禁封锁 · 压制至 50% 生命唤回清醒并缔结「残刃之约」");
		}
		else
		{
			Result.OutcomeType = EDungeonEventOutcomeType::TrapAmbush;
			bKeepsakeDestroyAmbush = true;
			CustomAmbushNarrative = TEXT("你挥击震碎石台上的晶牙残刃！凄厉晶鸣在蓝晶岩壁间炸响，来路入口与前方出口铁闸门骤然闭锁——盘踞在蓝晶矿脉暗影中的守卫群已循声扑杀而出！");
			CustomAmbushBadge = TEXT("残刃已销毁 · 出入口门禁封锁 · 伏击：蓝晶矿石蜘蛛 ×2 + 蓝晶矿石研究员 ×1");
		}
	}

// L8760-8785
		else if (bKeepsakeRepairTrial)
		{
			if (!SpawnKeepsakeTrial(Pawn))
			{
				Result.bConsumed = false;
				Result.OutcomeType = EDungeonEventOutcomeType::None;
				Result.ResultNarrative = TEXT("石台上的光忽明忽暗。稍后再试一次。");
				return Result;
			}
			CombatObjective = IsLostSpellbook() ? TEXT("将侵蚀魔法师的生命压至51%，唤回帕维尔的清醒") : TEXT("迎战侵蚀骑士，压制其生命至 50% 唤回清醒");
		}
		else if (bKeepsakeDestroyAmbush)
		{
			const TArray<AActor*> DestroySquad = SpawnKeepsakeDestroySquad(Pawn);
			if (DestroySquad.IsEmpty())
			{
				Result.bConsumed = false;
				Result.OutcomeType = EDungeonEventOutcomeType::None;
				Result.ResultNarrative = IsLostSpellbook()
					? TEXT("书脊上的金线骤然收紧，魔法书仍然完好。稍后可以再试。")
					: TEXT("石台上的光忽明忽暗，匕首仍在原处。稍后可以再试。");
				return Result;
			}
			CombatObjective = IsLostSpellbook() ? TEXT("击败蓝晶矿石蜘蛛 ×2 和蓝晶研究员 ×1，开启出入口")
				: TEXT("清理房内蓝晶伏兵（矿石蜘蛛 ×2 · 矿石研究员 ×1）以开启来路与出口门禁");
		}

// L8916
	if (SpellbookMesh) SpellbookMesh->SetHiddenInGame(true);
