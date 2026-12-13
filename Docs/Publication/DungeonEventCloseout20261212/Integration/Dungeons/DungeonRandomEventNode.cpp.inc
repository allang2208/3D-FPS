// Source/FPSGAME/Dungeons/DungeonRandomEventNode.cpp | UTF-8 LF SHA-256: 72fb6fb8463240e3ade4e2d8bad087dc7cc3dd01be60de3440984c2a40713102

// L319-L374
/** Precarious Shoring Gantry & Rope Winch (危梁悬索绞盘) — 2026-12-12 Excel alignment: T3/T2 + wood x2 gate. */
constexpr double ShoringWinchPullBaseRatePct = DungeonCheckTierStandardBasePct;
constexpr double ShoringWinchSlipBaseRatePct = DungeonCheckTierEasyBasePct;
constexpr int64 ShoringWinchPullEnhancementStones = 2;
constexpr int64 ShoringWinchPullMagicOre = 10;
constexpr int64 ShoringWinchPullSouls = 1000;
constexpr float ShoringWinchPullFailDmgRatio = 0.15f;
constexpr int32 ShoringWinchSlipRevealDepth = 2;
constexpr int64 ShoringWinchSlipStones = 1;
constexpr int64 ShoringWinchSlipSouls = 500;
constexpr float ShoringWinchSlipFailDmgRatio = 0.10f;
constexpr int64 ShoringWinchWoodCost = 2;

/** Singing Miner (仍在挥镐的矿工) — 2026-12-12 Excel alignment (T4/T4/T4, Choice 1 Strength, Dirge +25%/-0.5% MaxHP/s). */
constexpr double SingingMinerStealDexBaseRatePct = DungeonCheckTierHardBasePct;
constexpr double SingingMinerPullStrBaseRatePct = DungeonCheckTierHardBasePct;
constexpr double SingingMinerListenSpiritBaseRatePct = DungeonCheckTierHardBasePct;
constexpr float SingingMinerListenSuccessSanityCost = 20.f;
constexpr float SingingMinerListenFailSanityCost = 40.f;
constexpr float SingingMinerDirgeAtkPct = 25.f;
constexpr float SingingMinerDirgeHpDrainMaxHpPctPerSec = -0.5f;

/** M4 Cursed Broken Bridge (诡异的断桥) — 2026-12-12 Excel alignment (T4/T4). */
constexpr double CursedBridgeRepairStrBaseRatePct = DungeonCheckTierHardBasePct;
constexpr float CursedBridgeRepairStrFailDmgRatio = 0.10f;
constexpr double CursedBridgeSacrificeSpiritBaseRatePct = DungeonCheckTierHardBasePct;
constexpr int64 CursedBridgeSacrificeSoulCost = 1888;

/** Resonant Stalactite (共鸣的石钟乳) — 2026-12-12 Excel alignment (T2/T1, SAN +50, fail 10%). */
constexpr double ResonantStalactiteSmashBaseRatePct = DungeonCheckTierEasyBasePct;
constexpr int64 ResonantStalactiteSmashEnhancementStones = 2;
constexpr float ResonantStalactiteSmashFailDmgRatio = 0.15f;
constexpr double ResonantStalactiteMeditateBaseRatePct = DungeonCheckTierTrivialBasePct;
constexpr float ResonantStalactiteMeditateSanityGain = 50.f;
constexpr float ResonantStalactiteMeditateFailDmgRatio = 0.10f;
const FVector ResonantStalactiteAudioLocalPos(22.f, 0.f, 20.f);

/** Strange Cave Mushroom (奇怪的洞穴蘑菇) — 2026-12-12 Excel alignment (T2/T2). */
constexpr double StrangeCaveMushroomIdentifyBaseRatePct = DungeonCheckTierEasyBasePct;
constexpr int64 StrangeCaveMushroomIdentifyRewardCount = 5;
constexpr double StrangeCaveMushroomTasteBaseRatePct = DungeonCheckTierEasyBasePct;
constexpr float StrangeCaveMushroomBuffDurationSec = 600.f;
constexpr float StrangeCaveMushroomMoveSpeedBonusPct = 10.f;
constexpr float StrangeCaveMushroomMaxHpRegenPctPerSec = 0.5f;
constexpr float StrangeCaveMushroomTasteFailDmgRatio = 0.10f;
constexpr float StrangeCaveMushroomTasteFailIntoxication = 70.f;

/** Tunable framework parameters for Symbiotic Altar of Flesh & Crystal (symbioticAltar, Crimson High-Risk #16). */
constexpr float SymbioticAltarPactHpRatio = 0.60f;        // Lethal 60% MaxHP blood tribute!
constexpr float SymbioticAltarPactSanityCost = 40.f;      // SAN -40
constexpr float SymbioticAltarPactDurationSec = 600.f;
constexpr float SymbioticAltarPactAtkPct = 20.f;
constexpr float SymbioticAltarPactMatkPct = 20.f;
constexpr float SymbioticAltarPactCritPct = 10.f;
constexpr float SymbioticAltarPactMovePct = 10.f;

// L385-L392
constexpr double LostResearcherSootheSpiritBaseRatePct = DungeonCheckTierEasyBasePct;
constexpr double LostResearcherStrikeStrBaseRatePct = DungeonCheckTierEasyBasePct;
constexpr int64 LostResearcherStrikeSouls = 320;
// mimicCaller (「模仿声音的求救者」) fire outcome: charred explorer remains loot point.
constexpr int64 MimicCallerRemainsSouls = 380;
constexpr int64 MimicCallerRemainsEnhancementStones = 3;
const TCHAR* const MimicCallerRemainsMeshAssetPath = TEXT("/Game/ForestPathStudy/VillageRegion/QuarryCavern/MimicCaller/Meshes/SM_CAV_MimicCaller_CharredRemains.SM_CAV_MimicCaller_CharredRemains");
constexpr int64 LostResearcherStrikeEnhancementStones = 2;

// L415-L421
constexpr double TreasureVaultMineStrBaseRatePct = DungeonCheckTierHardBasePct;
constexpr double TreasureVaultMagicIntBaseRatePct = DungeonCheckTierHardBasePct;
constexpr int32  TreasureVaultRequiredFireballLevel = 5;
constexpr float  TreasureVaultMineFailMaxHpRatio = 0.15f;
constexpr float  TreasureVaultMagicFailMaxMpRatio = 0.15f;
constexpr int64  TreasureVaultChestSouls = 2000;
constexpr float  TreasureVaultBreachShakeDurationSec = 0.42f;

// L443-L449
bool HasTreasureVaultExplosiveItem(const UColdSteelStatusModel* Model)
{
	// Placeholder hook for future explosive consumable/tool development ("需要爆炸物（占位符后续开发）").
	(void)Model;
	return false;
}

// L654-L677
const TArray<FString>& GetEnchantScrollPool()
{
	static const TArray<FString> Pool = {
		TEXT("enchant_scroll_convergence"),
		TEXT("enchant_scroll_heavy"),
		TEXT("enchant_scroll_sharp"),
		TEXT("enchant_scroll_calm"),
		TEXT("enchant_scroll_boundless_strength"),
		TEXT("enchant_scroll_blood_wolf"),
		TEXT("enchant_scroll_frost_hawk"),
		TEXT("enchant_scroll_azure_dragon"),
		TEXT("enchant_scroll_dealer"),
		TEXT("enchant_scroll_big_blind"),
		TEXT("enchant_scroll_berserk"),
		TEXT("enchant_scroll_cowboy"),
		TEXT("enchant_scroll_rift_slash"),
		TEXT("enchant_scroll_electrified"),
		TEXT("enchant_scroll_shatter_bullet"),
		TEXT("enchant_scroll_skeleton"),
		TEXT("enchant_scroll_tarantula"),
		TEXT("enchant_scroll_turbocharger")
	};
	return Pool;
}

// L896-L898
	SingingMinerMesh = CreateDefaultSubobject<USkeletalMeshComponent>(TEXT("SingingMinerMesh"));
	SingingMinerMesh->PrimaryComponentTick.bStartWithTickEnabled = false;
	SingingMinerMesh->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::OnlyTickPoseWhenRendered;

// L956-L958
	LostResearcherBodyMesh = CreateDefaultSubobject<USkeletalMeshComponent>(TEXT("LostResearcherBodyMesh"));
	LostResearcherBodyMesh->PrimaryComponentTick.bStartWithTickEnabled = false;
	LostResearcherBodyMesh->SetupAttachment(LostResearcherRoot);

// L973-L975
	LostResearcherHeadMesh = CreateDefaultSubobject<USkeletalMeshComponent>(TEXT("LostResearcherHeadMesh"));
	LostResearcherHeadMesh->PrimaryComponentTick.bStartWithTickEnabled = false;
	LostResearcherHeadMesh->SetupAttachment(LostResearcherBodyMesh);

// L1098-L1108
	DOREPLIFETIME(ADungeonRandomEventNode, bSingingMinerDismissed);
	DOREPLIFETIME(ADungeonRandomEventNode, bSymbioticAltarAwakened);
	DOREPLIFETIME(ADungeonRandomEventNode, bStalactiteShattered);
	DOREPLIFETIME(ADungeonRandomEventNode, bMirrorShattered);
	DOREPLIFETIME(ADungeonRandomEventNode, LostResearcherStage);
	DOREPLIFETIME(ADungeonRandomEventNode, LostResearcherLocalOffset);
	DOREPLIFETIME(ADungeonRandomEventNode, LostResearcherWorldYaw);
	DOREPLIFETIME(ADungeonRandomEventNode, bLostResearcherWalking);
	DOREPLIFETIME(ADungeonRandomEventNode, TreasureVaultWallState);
	DOREPLIFETIME(ADungeonRandomEventNode, bVaultChestUnlocked);
	DOREPLIFETIME(ADungeonRandomEventNode, ResonantCeilingRelZ);

// L1164-L1173
	// Only pre-open MysteryChest / TreasureVaultChest if actually consumed/completed — NEVER merely because a locked
	// TreasureVaultChest suppressed its beacon while behind the intact fissure wall!
	if (bAlreadyConsumed && (IsMysteryChest() || IsTreasureVaultChest()))
	{
		StartChestOpenAnimation(/*bInstant=*/true);
	}
	if (bConsumedOnServer && IsCursedBrokenBridge())
	{
		SyncM4BridgeRepairedState();
	}

// L1180-L1188
	if (IsLostResearcher() && LostResearcherStage == 0)
	{
		if (HasAuthority())
		{
			LostResearcherWorldYaw = GetActorRotation().Yaw;
			SetNetUpdateFrequency(8.f);
		}
		SetActorTickEnabled(true);
	}

// L1380-L1416
void ADungeonRandomEventNode::OnRep_EventConfig()
{
	RefreshVisualAssets();
	if (bConsumedOnServer && IsCursedBrokenBridge())
	{
		SyncM4BridgeRepairedState();
	}
	if (IsLostResearcher() && LostResearcherStage == 0)
	{
		SetActorTickEnabled(true);
	}
}

void ADungeonRandomEventNode::OnRep_ConsumedState()
{
	if (bDynamiteDetonated)
	{
		ApplyDynamiteDetonatedVisualState();
		return;
	}
	if (bConsumedOnServer)
	{
		SetBeaconActive(false);
		if (IsMysteryChest() || IsTreasureVaultChest())
		{
			StartChestOpenAnimation(/*bInstant=*/!HasActorBegunPlay());
		}
		if (IsCursedBrokenBridge())
		{
			SyncM4BridgeRepairedState();
		}
		if (const APlayerController* LocalPC = GetWorld() ? GetWorld()->GetFirstPlayerController() : nullptr)
		{
			ColdSteelWorldInteraction::UpdateResidentHighlight(LocalPC, nullptr);
		}
	}
}

// L1599-L1605
	SetNetUpdateFrequency(IsLostResearcher() ? 8.f : 2.f);
	if (IsLostResearcher()) SetActorTickEnabled(true);
	if (IsTreasureVault() && HasAuthority())
	{
		SpawnTreasureVaultInteriorChestAuthority();
	}
	RefreshVisualAssets();

// L2354-L2357
bool ADungeonRandomEventNode::IsHighRiskCrimsonEvent() const
{
	return IsDemonStatue() || IsForemanLedger() || IsDynamiteMagazine() || IsToxicGasVent() || IsSingingMiner() || IsCursedBrokenBridge() || IsSymbioticAltar() || IsMimicCaller();
}

// L2504-L2538
void ADungeonRandomEventNode::ClearLostResearcherAppearance()
{
	if (!bLostResearcherAppearanceApplied && LostResearcherGrooms.IsEmpty()
		&& (!LostResearcherBodyMesh || !LostResearcherBodyMesh->GetSkeletalMeshAsset())
		&& (!LostResearcherHeadMesh || !LostResearcherHeadMesh->GetSkeletalMeshAsset())) return;
	for (TObjectPtr<UGroomComponent>& Groom : LostResearcherGrooms)
	{
		if (IsValid(Groom))
		{
			Groom->DestroyComponent();
		}
	}
	LostResearcherGrooms.Reset();

	if (LostResearcherHeadMesh)
	{
		LostResearcherHeadMesh->SetAnimInstanceClass(nullptr);
		LostResearcherHeadMesh->SetSkeletalMeshAsset(nullptr);
		LostResearcherHeadMesh->SetVisibility(false, true);
		LostResearcherHeadMesh->SetHiddenInGame(true, true);
		LostResearcherHeadMesh->SetComponentTickEnabled(false);
		LostResearcherHeadMesh->MarkRenderStateDirty();
	}
	if (LostResearcherBodyMesh)
	{
		LostResearcherBodyMesh->Stop();
		LostResearcherBodyMesh->SetSkeletalMeshAsset(nullptr);
		LostResearcherBodyMesh->SetVisibility(false, true);
		LostResearcherBodyMesh->SetHiddenInGame(true, true);
		LostResearcherBodyMesh->SetComponentTickEnabled(false);
		LostResearcherBodyMesh->MarkRenderStateDirty();
	}
	bLostResearcherAppearanceApplied = false;
	bLostResearcherAnimPlayingWalk = false;
}

// L2540-L2608
FVector ADungeonRandomEventNode::GetLostResearcherWorldLocation() const
{
	if (LostResearcherRoot)
	{
		return LostResearcherRoot->GetComponentLocation();
	}
	return GetActorLocation() + GetActorTransform().TransformVectorNoScale(FVector(LostResearcherLocalOffset));
}

void ADungeonRandomEventNode::RefreshLostResearcherVisuals()
{
	const UWorld* World = GetWorld();
	const UGameInstance* GI = World ? World->GetGameInstance() : nullptr;
	const bool bDedicated = (GetNetMode() == NM_DedicatedServer)
		|| IsRunningDedicatedServer()
		|| (GI && GI->IsDedicatedServerInstance());

	// LostResearcherStage: 0=Wandering, 1=Soothed (alive & calm), 2=Slain (hidden), 3=Transformed into Elite monster (hidden)
	const bool bIsLost = IsLostResearcher() && !bDynamiteDetonated;
	const bool bAliveNPC = bIsLost && (LostResearcherStage <= 1);

	if (LostResearcherCapsule)
	{
		LostResearcherCapsule->SetCollisionEnabled(bAliveNPC ? ECollisionEnabled::QueryOnly : ECollisionEnabled::NoCollision);
	}

	if (!bAliveNPC)
	{
		ClearLostResearcherAppearance();
		if (bIsLost)
		{
			bBeaconSuppressed = true;
			SetBeaconActive(false);
		}
		return;
	}

	if (LostResearcherStage == 1)
	{
		bBeaconSuppressed = true;
		SetBeaconActive(false);
	}

	// Only hard-snap root on initial setup, authority, or settled Stage != 0 — preserve remote client VInterpTo smoothing while wandering!
	if (LostResearcherRoot && (!bLostResearcherAppearanceApplied || HasAuthority() || LostResearcherStage != 0))
	{
		LostResearcherRoot->SetRelativeLocation(FVector(LostResearcherLocalOffset));
		LostResearcherRoot->SetWorldRotation(FRotator(0.f, LostResearcherWorldYaw, 0.f));
	}

	if (bDedicated || !LostResearcherBodyMesh || !LostResearcherHeadMesh)
	{
		return;
	}

	if (!bLostResearcherAppearanceApplied)
	{
		ClearLostResearcherAppearance();

		USkeletalMesh* BodySK = LoadObject<USkeletalMesh>(nullptr, LostResearcherBodyMeshAssetPath);
		if (!BodySK)
		{
			return;
		}
		LostResearcherBodyMesh->SetSkeletalMeshAsset(BodySK);
		LostResearcherBodyMesh->SetRelativeLocationAndRotation(FVector::ZeroVector, FRotator(0.f, -90.f, 0.f));
		LostResearcherBodyMesh->SetVisibility(true, false);
		LostResearcherBodyMesh->SetHiddenInGame(false, false);
		LostResearcherBodyMesh->SetComponentTickEnabled(true);

// L2640-L2642
			LostResearcherHeadMesh->InitAnim(true);
			LostResearcherHeadMesh->SetComponentTickEnabled(true);
			LostResearcherHeadMesh->AddTickPrerequisiteComponent(LostResearcherBodyMesh);

// L2890-L2935
void ADungeonRandomEventNode::UnlockVaultChestAuthority()
{
	if (!HasAuthority() || !IsTreasureVaultChest() || bVaultChestUnlocked)
	{
		return;
	}
	bVaultChestUnlocked = true;
	RefreshTreasureVaultVisuals();
	ForceNetUpdate();
}

void ADungeonRandomEventNode::OnRep_TreasureVaultState()
{
	RefreshTreasureVaultVisuals();
}

void ADungeonRandomEventNode::SpawnTreasureVaultInteriorChestAuthority()
{
	UWorld* World = GetWorld();
	if (!HasAuthority() || !World || !IsTreasureVault())
	{
		return;
	}
	if (ADungeonRandomEventNode* Old = LinkedVaultChest.Get(); IsValid(Old))
	{
		Old->Destroy();
	}
	LinkedVaultChest.Reset();

	// Place tilted half-buried MysteryChest inside the Treasure Vault gold coin dunes at exact Blender-authored pose!
	const FTransform LocalChestTf(TreasureVaultChestLocalRot, TreasureVaultChestLocalPos, FVector::OneVector);
	const FTransform WorldChestTf = LocalChestTf * GetActorTransform();
	FActorSpawnParameters SP;
	SP.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	if (ADungeonRandomEventNode* ChestNode = World->SpawnActor<ADungeonRandomEventNode>(
		ADungeonRandomEventNode::StaticClass(),
		WorldChestTf.GetLocation(),
		WorldChestTf.GetRotation().Rotator(),
		SP))
	{
		ChestNode->ConfigureEvent(FName(TEXT("treasureVaultChest")), RoomCode, EventSeed ^ 104729, EventGrade);
		ChestNode->bVaultChestUnlocked = (TreasureVaultWallState == 1);
		ChestNode->ForceNetUpdate();
		LinkedVaultChest = ChestNode;
	}
}

// L3195-L3202
void ADungeonRandomEventNode::RefreshSingingMinerVisuals()
{
	const UWorld* World = GetWorld();
	const UGameInstance* GI = World ? World->GetGameInstance() : nullptr;
	const bool bDedicated = (GetNetMode() == NM_DedicatedServer)
		|| IsRunningDedicatedServer()
		|| (GI && GI->IsDedicatedServerInstance());
	const bool bShowMiner = !bDedicated && IsSingingMiner() && !bSingingMinerDismissed;

// L3312-L3315
		if (!MinerAsset) return;
		SingingMinerMesh->SetComponentTickEnabled(true);
		SingingMinerMesh->SetVisibility(true, true);
		SingingMinerMesh->SetHiddenInGame(false, true);

// L3337-L3361
	else
	{
		if (!SingingMinerMesh->GetSkeletalMeshAsset()) return;
		SingingMinerMesh->Stop();
		SingingMinerMesh->SetComponentTickEnabled(false);
		SingingMinerMesh->SetVisibility(false, true);
		SingingMinerMesh->SetHiddenInGame(true, true);
		SingingMinerPickaxeMesh->AttachToComponent(SingingMinerMesh, FAttachmentTransformRules::KeepRelativeTransform);
		if (SingingMinerHelmetMesh)
			SingingMinerHelmetMesh->AttachToComponent(SingingMinerMesh, FAttachmentTransformRules::KeepRelativeTransform);
		SingingMinerMesh->SetSkeletalMeshAsset(nullptr);
		SingingMinerPickaxeMesh->SetVisibility(false, true);
		SingingMinerPickaxeMesh->SetHiddenInGame(true, true);
		SingingMinerPickaxeMesh->SetStaticMesh(nullptr);
		if (SingingMinerHelmetMesh)
		{
			SingingMinerHelmetMesh->SetVisibility(false, true);
			SingingMinerHelmetMesh->SetHiddenInGame(true, true);
			SingingMinerHelmetMesh->SetStaticMesh(nullptr);
			SingingMinerHelmetMesh->MarkRenderStateDirty();
		}
		SingingMinerMesh->MarkRenderStateDirty();
		SingingMinerPickaxeMesh->MarkRenderStateDirty();
	}
}

// L3363-L3379
void ADungeonRandomEventNode::SyncM4BridgeRepairedState()
{
	if (!IsCursedBrokenBridge())
	{
		return;
	}
	if (UWorld* World = GetWorld())
	{
		for (TActorIterator<AMineCavernDungeonGenerator> It(World); It; ++It)
		{
			if (AMineCavernDungeonGenerator* Gen = *It; IsValid(Gen))
			{
				Gen->SetM4BridgeRepaired(true);
			}
		}
	}
}

// L4065-L4071
	RefreshEerieMirrorVisuals();

	// Compute bShouldShowBeacon AFTER all event-specific Refresh*Visuals() so suppressed states (TreasureVault fissure,
	// locked TreasureVaultChest, resolved LostResearcher) are strictly respected and never re-enabled!
	const APlayerController* LocalPC = GetWorld() ? GetWorld()->GetFirstPlayerController() : nullptr;
	const bool bShouldShowBeacon = !bDedicated && !bBeaconSuppressed && !bConsumedOnServer && !IsCompletedFor(LocalPC)
		&& !IsTreasureVault() && !IsMimicCaller() && (!IsTreasureVaultChest() || bVaultChestUnlocked);

// L4208-L4251
bool ADungeonRandomEventNode::IsWithinInteractRange(const APawn* Pawn) const
{
	if (!IsValid(Pawn))
	{
		return false;
	}
	const FVector RefPos = IsLostResearcher() ? GetLostResearcherWorldLocation() : GetActorLocation();
	const float DistSq = FVector::DistSquared(Pawn->GetActorLocation(), RefPos);
	return DistSq <= FMath::Square(EventServerMaxRangeCm);
}

bool ADungeonRandomEventNode::IsBridgeAmbushActive() const
{
	if (!IsCursedBrokenBridge() || bConsumedOnServer || RoomCode.IsEmpty()) return false;
	const auto* Progress = UMineCavernProgressionSubsystem::Get(GetWorld());
	return Progress && Progress->IsEventCombatLocked(FName(*RoomCode));
}

bool ADungeonRandomEventNode::CanInteract(const APlayerController* PC) const
{
	if (!IsValid(PC))
	{
		return false;
	}
	const APawn* Pawn = PC->GetPawn();
	if (!IsValid(Pawn))
	{
		return false;
	}
	const auto* Health = Pawn->FindComponentByClass<UFPSCombatHealthComponent>();
	if (Health && Health->IsDead())
	{
		return false;
	}
	if (IsTreasureVaultChest() && !bVaultChestUnlocked)
	{
		return false;
	}
	if (IsMimicCaller() || IsBridgeAmbushActive())
	{
		return false;
	}
	return !IsCompletedFor(PC);
}

// L4480-L4530
FString ADungeonRandomEventNode::GetDisplayName() const
{
	if (IsMimicCaller())
	{
		return TEXT("模仿声音的求救者");
	}
	if (IsMimicCallerRemains())
	{
		return TEXT("烧焦的探险者骸骨");
	}
	if (IsCursedBrokenBridge())
	{
		return TEXT("诡异的断桥");
	}
	if (IsResonantStalactite())
	{
		return TEXT("共鸣的石钟乳");
	}
	if (IsStrangeCaveMushroom())
	{
		return TEXT("奇怪的洞穴蘑菇");
	}
	if (IsSymbioticAltar())
	{
		return TEXT("共生祭坛");
	}
	if (IsLostResearcher())
	{
		return TEXT("迷路的研究员");
	}
	if (IsTreasureVault())
	{
		return TEXT("藏宝库裂痕");
	}
	if (IsTreasureVaultChest())
	{
		return TEXT("藏宝库宝箱");
	}
	if (IsLostSpellbook()) return TEXT("遗失的魔法书");
	if (IsBrokenCrystalDagger())
	{
		return TEXT("折断的晶牙匕首");
	}
	if (IsSingingMiner())
	{
		return TEXT("仍在挥镐的「矿工」");
	}
	if (IsShoringWinch())
	{
		return TEXT("危梁悬索绞盘");
	}

// L4590-L4640
FString ADungeonRandomEventNode::GetRoleTag() const
{
	if (IsMimicCaller())
	{
		return TEXT("矿洞专属 · 高危支线溶洞");
	}
	if (IsMimicCallerRemains())
	{
		return TEXT("矿洞专属 · 拟态魔晶遗留物");
	}
	if (IsCursedBrokenBridge())
	{
		return TEXT("矿洞专属 · 高危深渊断桥");
	}
	if (IsResonantStalactite())
	{
		return TEXT("矿洞专属 · 晶化共鸣溶洞");
	}
	if (IsStrangeCaveMushroom())
	{
		return TEXT("矿洞专属 · 暗溪异变菌群");
	}
	if (IsSymbioticAltar())
	{
		return TEXT("矿洞专属 · 高危血晶祭坛");
	}
	if (IsLostResearcher())
	{
		return TEXT("矿洞专属 · 迷途学者事件");
	}
	if (IsTreasureVault())
	{
		return TEXT("矿洞专属 · 隐秘岩隙藏宝库");
	}
	if (IsTreasureVaultChest())
	{
		return TEXT("藏宝库 · 沉金古匣");
	}
	if (IsLostSpellbook()) return TEXT("矿洞专属 · 蓝晶石台");
	if (IsBrokenCrystalDagger())
	{
		return TEXT("矿洞专属 · 蓝晶残刃遗迹");
	}
	if (IsSingingMiner())
	{
		return TEXT("矿洞专属 · 高危红标事件");
	}
	if (IsShoringWinch())
	{
		return TEXT("矿洞专属 · 危梁悬索机关");
	}

// L4700-L4750
FString ADungeonRandomEventNode::GetInteractVerb(bool bCanAct) const
{
	if (IsMimicCaller())
	{
		return bCanAct ? TEXT("寻声而去") : TEXT("呼救声已归沉寂");
	}
	if (IsMimicCallerRemains())
	{
		return bCanAct ? TEXT("搜寻") : TEXT("焦骸已搜刮");
	}
	if (IsCursedBrokenBridge())
	{
		return bCanAct ? TEXT("查探") : (IsBridgeAmbushActive() ? TEXT("先击退伏兵") : TEXT("断桥已修复"));
	}
	if (IsResonantStalactite())
	{
		return bCanAct ? TEXT("聆听") : TEXT("回声已寂");
	}
	if (IsStrangeCaveMushroom())
	{
		return bCanAct ? TEXT("观察") : TEXT("菌群已静谧");
	}
	if (IsSymbioticAltar())
	{
		return bCanAct ? TEXT("凝视") : TEXT("祭坛已停搏");
	}
	if (IsLostResearcher())
	{
		return bCanAct ? TEXT("搭话") : (LostResearcherStage == 1 ? TEXT("研究员已恢复清醒") : TEXT("矿室已归沉寂"));
	}
	if (IsTreasureVault())
	{
		return bCanAct ? TEXT("查探") : (TreasureVaultWallState == 1 ? TEXT("裂壁已破开") : TEXT("裂隙已坍塌封死"));
	}
	if (IsTreasureVaultChest())
	{
		return bCanAct ? TEXT("开启") : TEXT("藏宝库宝箱已开启");
	}
	if (IsLostSpellbook()) return bCanAct ? TEXT("翻看") : TEXT("石台已空");
	if (IsBrokenCrystalDagger())
	{
		return bCanAct ? TEXT("查探") : TEXT("残刃已寂");
	}
	if (IsSingingMiner())
	{
		return bCanAct ? TEXT("靠近") : TEXT("矿道已归沉寂");
	}
	if (IsShoringWinch())
	{
		return bCanAct ? TEXT("查探") : TEXT("危梁已稳");
	}

// L4810-L4866
TArray<FColdSteelSpokenPassage> ADungeonRandomEventNode::BuildIntroPassages() const
{
	TArray<FColdSteelSpokenPassage> Passages;

	FColdSteelSpokenPassage Intro;
	if (IsMimicCallerRemains())
	{
		Intro.Text = TEXT("岩缝前的湿冷碎石上蜷缩着一具被烈焰燎得焦黑的探险者骸骨，仍保持着抱膝而坐的姿势。碎裂的暗晶碎片嵌在熻焦的背包里，余烬中透出微弱的光——刚才那个“求救者”，一直在用他的声音说话。");
	}
	else if (IsMimicCaller())
	{
		Intro.Text = TEXT("岔道深处传来断断续续的虚弱呼救声……");
	}
	else if (IsCursedBrokenBridge())
	{
		Intro.Text = TEXT("深不见底的竖井裂隙将前方矿道硬生生劈成两半，横跨深渊的粗木铁桥在中段齐根崩断，残破的木板与锈铁锁链垂坠在幽冷寒雾之间。桥头石墩上孤零零立着一块暗红字迹的旧告示牌——「诡异的桥 · 切勿尝试跳跃」。\n\n一道看不见却坚硬刺骨的诡异屏障从左侧岩壁一直封堵到右侧悬崖，既挡死了强行飞跃的去路，也堵绝了旁侧岩道绕行的可能。若不设法将断桥修复，便绝无可能踏往对岸……");
	}
	else if (IsResonantStalactite())
	{
		Intro.Text = TEXT("洞顶的水滴不断敲打在覆满晶石的钟乳石上，在空旷的溶洞里激荡出催眠般的回声。你的脚步不自觉地慢了下来。\n\n高大湿润的钟乳石柱群环抱在浅口钙华石盆后方，幽蓝晶簇顺着石棱一路蔓生，连洞顶垂落的石幔也缀满微光晶尖。每一滴坠落的岩水都敲出清越空灵的颤音——最粗壮的那根晶化主柱内似乎凝结着精纯矿髓，而那股绵延不绝的奇异节拍，正悄然牵引着你的呼吸与心神。");
	}
	else if (IsStrangeCaveMushroom())
	{
		Intro.Text = TEXT("暗溪漫过的潮湿苔岩与朽木之间，一丛身形诡谲的巨型紫灰洞穴蘑菇静静丛生。高耸母菇开裂的伞盖裂纹与伞下菌褶渗出幽微的紫青荧光，粗壮灰白菌柄上鼓胀着琥珀色孢子瘤，旁侧还斜生着一株蜂窝状奇异菌鳃的伴生菇与几枚圆润幼孢子。\n\n湿冷空气中弥漫着奇特的微甜清香与淡淡辛辣菌气——你打算先辨别一番，还是直接尝尝看？");
	}
	else if (IsSymbioticAltar())
	{
		Intro.Text = TEXT("一座由畸变矿工残骸和巨型魔晶融合而成的祭坛矗立在矿室深处。两名半石化矿工的枯槁上身被暗红肌腱死死焊入玄武岩台座，幽蓝晶簇刺破眼眶与肩胛直冲穹顶；腰高处的胸骨祭盆内，一颗嵌满蓝晶脉络的巨大湿润心核正连同缠绕石柱的血管组织一起，像活体心脏般有规律地剧烈泵动。\n\n低沉潮湿的搏动声直接震荡在你的脑海里——它能听懂你心底最炽热的渴望，却从不白白施舍，唯有用等价的血肉与理智方能换取回应；当然，你也可以铤而走险强行击碎那颗搏动的晶核。暗红高危结界已封锁前方出口，你必须作出抉择。");
	}
	else if (IsLostResearcher())
	{
		Intro.Text = TEXT("昏暗湿冷的矿室内，一名身着山顶天文台深靛蓝星纹学者裙装的年轻女研究员正独自步履蹒跚地缓缓游荡。她垂着双手、脚下不时拖滞踉跄，肩膀与脖颈每隔片刻便诡异地轻颤抽动一下，唇间断断续续地低声呢喃着星象方位与幽蓝矿脉的回声。\n\n走近细看，她苍白的眼底似乎隐约浮着一层微弱而焦躁的冷蓝暗芒——矿脉的侵蚀显然才刚刚爬上她的意识边缘。是试着以清明心神将她唤醒安抚，还是趁她彻底畸变前先下手为强，抑或干脆置之不理径直离开？");
	}
	else if (IsTreasureVault())
	{
		Intro.Text = TEXT("一侧厚重的石灰岩洞壁上撕开了一道布满放射状裂纹的狭窄岩缝，缝隙仅容一掌余宽，常人绝无可能挤身而过。\n\n凑近裂痕向内窥探，幽暗岩腔深处竟折射出阵阵璀璨迷人的暖金微光——几座连绵起伏的闪耀金币堆填满了半间隐秘洞穴，一只铁带加固的沉重矿洞宝箱正歪斜半埋在翻涌的金海之中！不过这面裂壁早已酥脆失稳，一旦强行破拆失手，整片岩顶极可能轰然坍塌将宝库彻底封死。");
	}
	else if (IsTreasureVaultChest())
	{
		Intro.Text = TEXT("你踏着满地叮当作响的璀璨金币步入藏宝库深处。这只歪斜半埋在金堆里的铁带古箱锁扣依旧完好，箱身沾满岁月沉积的矿尘与点点金辉——伸手掀开箱盖，看看这座隐秘宝库尘封了怎样的重宝。");
	}
	else if (IsLostSpellbook())
	{
		Intro.Text = TEXT("幽蓝的矿脉绕着八角石台长了半圈。台心搁着一本紫皮金边的魔法书，书脊裂开了，几张松脱的书页却紧紧贴在一起。\n\n你拂去封面上的石粉，露出一行烫金的小字——「给我亲爱的帕维尔」。指尖划过最后一个字，纸页间忽然透出一线火光。岩壁深处，有人跟着你念了一遍这个名字。");
	}
	else if (IsBrokenCrystalDagger())
	{
		Intro.Text = TEXT("幽蓝魔晶簇沿着斑驳风化的八角古石台后侧半环丛生，冷冽幽光映出石台顶面一道深邃的星纹裂隙。半截精锻星纹握柄与断残白晶刃根以斜角深深卡在裂隙之中，崩裂的另一截尖锐晶牙刃尖则静静横卧在右侧石面上，细碎的洁白晶屑沿着断口微弱搏动，一缕冷蓝灵韵仍在断痕之间幽幽低鸣。\n\n凑近细看，斑驳的星纹握柄侧沿刻着一行早已磨得发亮的小字——「给我的最爱，安娜」。你打算如何处置这柄折断的晶牙匕首？");
	}
	else if (IsSingingMiner())
	{
		Intro.Text = TEXT("昏暗的矿道尽头，一名矿工正对着坚硬的岩壁机械地挥动矿镐，沉闷的敲击声在潮湿石壁间回荡不绝。走近一看，他的脖颈、肩背与凹陷的眼眶里已然刺出泛着幽蓝寒光的魔晶石，干裂发乌的嘴唇却仍不断神经质地念叨着——「它在唱歌……它在唱歌……」\n\n他脚边敞口搁着一只沉甸甸的鼓胀矿袋，袋口满溢着未经打磨的珍贵矿石与幽蓝晶簇。暗红高危结界已封锁前方出口，你必须作出抉择。");
	}
	else if (IsShoringWinch())
	{
		Intro.Text = TEXT("一座高耸吱呀的粗木 A 字支护塔架硬生生撑起半块开裂欲坠的巨型灰岩顶块，塔架中央高悬着一只铁带加固的沉重橡木宝箱——单靠侧柱上老旧的锻铁棘轮绞盘与一根绷到极致的粗编麻绳吊在半空；正下方则是散满尖锐崩岩与断裂木梁的塌落险区，石座左隅压着一只旧黄铜勘探图筒。\n\n危梁吱呀作响、重箱摇摇欲坠，你打算如何处置这座险象环生的支护绞盘？");
	}

// L4991-L5311
	if (IsCursedBrokenBridge())
	{
		const auto StrCheck = DungeonAttributeCheck::EvaluatePreview(Model, EDungeonCheckAttribute::Strength, CursedBridgeRepairStrBaseRatePct);
		const auto WisCheck = DungeonAttributeCheck::EvaluatePreview(Model, EDungeonCheckAttribute::Spirit, CursedBridgeSacrificeSpiritBaseRatePct);
		const int64 CurSouls = Model ? Model->ProfileView().Souls : 0;
		const bool bHasEnoughSouls = (CurSouls >= CursedBridgeSacrificeSoulCost);

		Choices.Add(MakeCheckChoice(
			TEXT("修复桥梁"),
			StrCheck,
			TEXT("动静比较大可能会引来别的麻烦"),
			true,
			true));

		FDungeonEventChoiceSpec SacrificeOpt = MakeCheckChoice(
			TEXT("献祭灵魂"),
			WisCheck,
			TEXT("明码标价1888灵魂，可无限重试"),
			true,
			true);
		if (!bHasEnoughSouls)
		{
			SacrificeOpt.CheckBadge = FString::Printf(TEXT("需灵魂 ≥ %lld（当前 %lld）"), CursedBridgeSacrificeSoulCost, CurSouls);
		}
		SacrificeOpt.bEnabled = bHasEnoughSouls;
		Choices.Add(MoveTemp(SacrificeOpt));

		Choices.Add(MakeSimpleChoice(
			TEXT("暂时离开"),
			TEXT(""),
			TEXT("断桥与空气墙仍封锁去路"),
			false,
			false,
			true));
		return Choices;
	}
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
	if (IsSingingMiner())
	{
		const auto DexCheck = DungeonAttributeCheck::EvaluatePreview(Model, EDungeonCheckAttribute::Agility, SingingMinerStealDexBaseRatePct);
		const auto StrPullCheck = DungeonAttributeCheck::EvaluatePreview(Model, EDungeonCheckAttribute::Strength, SingingMinerPullStrBaseRatePct);
		const auto SprListenCheck = DungeonAttributeCheck::EvaluatePreview(Model, EDungeonCheckAttribute::Spirit, SingingMinerListenSpiritBaseRatePct);
		Choices.Add(MakeCheckChoice(
			TEXT("顺走他脚边的矿袋"),
			DexCheck,
			TEXT("它好像没注意到我"),
			true,
			false));
		Choices.Add(MakeCheckChoice(
			TEXT("强行拔出他身上的晶石"),
			StrPullCheck,
			TEXT("土办法试试"),
			true,
			true));
		Choices.Add(MakeCheckChoice(
			TEXT("凑近倾听他的歌声"),
			SprListenCheck,
			TEXT("它在唱啥"),
			true,
			true));
		Choices.Add(MakeSimpleChoice(
			TEXT("暂退准备"),
			TEXT(""),
			(bLocksExitGate && !bConsumedOnServer) ? TEXT("出口仍封锁，试试找找别的路") : TEXT(""),
			false,
			false,
			true));
		return Choices;
	}
	if (IsResonantStalactite())
	{
		const auto StrCheck = DungeonAttributeCheck::EvaluatePreview(Model, EDungeonCheckAttribute::Strength, ResonantStalactiteSmashBaseRatePct);
		const auto IntCheck = DungeonAttributeCheck::EvaluatePreview(Model, EDungeonCheckAttribute::Intelligence, ResonantStalactiteMeditateBaseRatePct);
		Choices.Add(MakeCheckChoice(
			TEXT("敲碎最大的晶化钟乳石"),
			StrCheck,
			TEXT("没准能获得点好东西"),
			true,
			false));
		Choices.Add(MakeCheckChoice(
			TEXT("闭眼顺着节奏冥想"),
			IntCheck,
			TEXT("安定心神"),
			true,
			false));
		Choices.Add(MakeSimpleChoice(
			TEXT("捂住耳朵快步通过"),
			TEXT(""),
			TEXT("安全离开，可稍后折返"),
			false,
			false,
			true));
		return Choices;
	}
	if (IsSymbioticAltar())
	{
		Choices.Add(MakeSimpleChoice(
			TEXT("我居然会向这种东西献祭"),
			TEXT(""),
			TEXT("献祭生命和理智"),
			true,
			true));
		Choices.Add(MakeSimpleChoice(
			TEXT("攻击心脏"),
			TEXT(""),
			TEXT("进入一场非常艰难的战斗"),
			true,
			true));
		Choices.Add(MakeSimpleChoice(
			TEXT("暂退准备"),
			TEXT(""),
			TEXT("暂时离开"),
			false,
			false,
			true));
		return Choices;
	}
	if (IsTreasureVault())
	{
		const bool bHasExplosive = HasTreasureVaultExplosiveItem(Model);
		const bool bHasPickaxe = CountCarriedItem(Model, TEXT("tool_pickaxe"), /*bAllowEquipped=*/true) > 0;
		const int32 FireballLv = Model ? ColdSteelSkillTree::SkillLevel(Model->ProfileView(), FName(TEXT("fireball"))) : 0;
		const bool bHasFireball5 = (FireballLv >= TreasureVaultRequiredFireballLevel);

		// Choice 0: 【尝试爆破】 — Placeholder prerequisite for future explosive item
		{
			FDungeonEventChoiceSpec Blast = MakeSimpleChoice(
				TEXT("尝试爆破"),
				bHasExplosive ? TEXT("消耗爆炸物") : TEXT("缺少爆炸物"),
				bHasExplosive
					? TEXT("引爆随身爆炸物破壁")
					: TEXT("可改用十字镐或火球术"),
				bHasExplosive,
				false,
				false);
			Blast.bEnabled = bHasExplosive;
			Choices.Add(MoveTemp(Blast));
		}

		// Choice 1: 【尝试挖掘】 — Requires Pickaxe (`tool_pickaxe`) + Strength T4 check
		{
			const auto StrCheck = DungeonAttributeCheck::EvaluatePreview(Model, EDungeonCheckAttribute::Strength, TreasureVaultMineStrBaseRatePct);
			FDungeonEventChoiceSpec Mine = MakeCheckChoice(
				TEXT("尝试挖掘"),
				StrCheck,
				TEXT("需随身十字镐"),
				bHasPickaxe,
				true);
			if (!bHasPickaxe)
			{
				Mine.CheckBadge = TEXT("缺少随身十字镐");
			}
			Mine.bEnabled = bHasPickaxe;
			Choices.Add(MoveTemp(Mine));
		}

		// Choice 2: 【尝试魔法】 — Requires Fireball Lv >= 5 + Intelligence T4 check
		{
			const auto IntCheck = DungeonAttributeCheck::EvaluatePreview(Model, EDungeonCheckAttribute::Intelligence, TreasureVaultMagicIntBaseRatePct);
			FDungeonEventChoiceSpec Magic = MakeCheckChoice(
				TEXT("尝试魔法"),
				IntCheck,
				TEXT("需要火球术5级以上"),
				bHasFireball5,
				true);
			if (!bHasFireball5)
			{
				Magic.CheckBadge = FString::Printf(TEXT("需火球术 Lv.%d（当前 Lv.%d）"), TreasureVaultRequiredFireballLevel, FireballLv);
			}
			Magic.bEnabled = bHasFireball5;
			Choices.Add(MoveTemp(Magic));
		}

		// Choice 3: 【转身离开】 — 有缘再见
		Choices.Add(MakeSimpleChoice(
			TEXT("转身离开"),
			TEXT(""),
			TEXT("有缘再见"),
			false,
			false,
			true));
		return Choices;
	}
	if (IsMimicCallerRemains())
	{
		const FString RemainsHint = TEXT("烧焦的背包里似乎还剩下些什么");
		Choices.Add(MakeSimpleChoice(
			TEXT("翻找焦骸与烧焦背包"),
			TEXT(""),
			*RemainsHint,
			true,
			false));
		Choices.Add(MakeSimpleChoice(TEXT("暂且收手"), TEXT(""), TEXT(""), false, false, true));
		return Choices;
	}
	if (IsMimicCaller())
	{
		return Choices;
	}
	if (IsTreasureVaultChest())
	{
		Choices.Add(MakeSimpleChoice(
			TEXT("开启藏宝库宝箱"),
			TEXT(""),
			TEXT("掀开半埋在金币堆里的古老宝箱"),
			true,
			false));
		Choices.Add(MakeSimpleChoice(TEXT("暂且收手"), TEXT(""), TEXT("不计入节点消耗"), false, false, true));
		return Choices;
	}
	if (IsLostResearcher())
	{
		const auto SpiritCheck = DungeonAttributeCheck::EvaluatePreview(Model, EDungeonCheckAttribute::Spirit, LostResearcherSootheSpiritBaseRatePct);
		const auto StrCheck = DungeonAttributeCheck::EvaluatePreview(Model, EDungeonCheckAttribute::Strength, LostResearcherStrikeStrBaseRatePct);
		Choices.Add(MakeCheckChoice(
			TEXT("尝试安抚"),
			SpiritCheck,
			TEXT("没准能拯救一个迷失的灵魂"),
			true,
			false));
		Choices.Add(MakeCheckChoice(
			TEXT("直接开打"),
			StrCheck,
			TEXT("偷袭！"),
			false,
			true));
		Choices.Add(MakeSimpleChoice(
			TEXT("还是别管她"),
			TEXT(""),
			TEXT("暂时离开"),
			false,
			false,
			true));
		return Choices;
	}
	if (IsStrangeCaveMushroom())
	{
		const auto IntCheck = DungeonAttributeCheck::EvaluatePreview(Model, EDungeonCheckAttribute::Intelligence, StrangeCaveMushroomIdentifyBaseRatePct);
		const auto ConCheck = DungeonAttributeCheck::EvaluatePreview(Model, EDungeonCheckAttribute::Constitution, StrangeCaveMushroomTasteBaseRatePct);
		Choices.Add(MakeCheckChoice(
			TEXT("辨别蘑菇"),
			IntCheck,
			TEXT("能吃吗？"),
			true,
			false));
		Choices.Add(MakeCheckChoice(
			TEXT("鲁莽尝试"),
			ConCheck,
			TEXT("能吃吗？"),
			true,
			false));
		Choices.Add(MakeSimpleChoice(
			TEXT("还是算了"),
			TEXT(""),
			TEXT("应该不能吃吧"),
			false,
			false,
			true));
		return Choices;
	}
	if (IsShoringWinch())
	{
		const auto StrCheck = DungeonAttributeCheck::EvaluatePreview(Model, EDungeonCheckAttribute::Strength, ShoringWinchPullBaseRatePct);
		const auto DexCheck = DungeonAttributeCheck::EvaluatePreview(Model, EDungeonCheckAttribute::Agility, ShoringWinchSlipBaseRatePct);
		Choices.Add(MakeCheckChoice(
			TEXT("咬紧棘轮，稳闸放落重箱"),
			StrCheck,
			TEXT("最好能搬得动"),
			true,
			false));
		Choices.Add(MakeCheckChoice(
			TEXT("贴地钻入危梁阴影抢出图筒"),
			DexCheck,
			TEXT("还是小心为妙"),
			true,
			false));
		const int64 WoodCount = CountCarriedItem(Model, TEXT("wood"), /*bAllowEquipped=*/false);
		const bool bHasWood = (WoodCount >= ShoringWinchWoodCost);
		const FString WoodBadge = bHasWood
			? FString::Printf(TEXT("消耗：木材 ×%lld（余 %lld）"), ShoringWinchWoodCost, WoodCount)
			: FString::Printf(TEXT("缺少随身木材（需 %lld）"), ShoringWinchWoodCost);
		Choices.Add(MakeSimpleChoice(
			TEXT("打入备用木楔稳固脚架"),
			*WoodBadge,
			TEXT("消耗背包木材 ×2"),
			bHasWood,
			false,
			false,
			bHasWood));
		Choices.Add(MakeSimpleChoice(TEXT("暂不触碰危梁绞盘，转身离开"), TEXT(""), TEXT("不计入节点消耗"), false, false, true));
		return Choices;
	}

// L6199-L6346
int32 ADungeonRandomEventNode::SpawnAmbushSquad(APawn* PlayerPawn, bool bEliteForeman, bool bLightSquad, bool bOreSpiderSquad, bool bBruteSquad, bool bBrokenBridgeSquad, bool bEerieMirrorHardSquad, bool bResearcherSquad, bool bDemolisherSquad)
{
	UWorld* World = GetWorld();
	if (!HasAuthority() || !World || !IsValid(PlayerPawn))
	{
		return 0;
	}

	const FVector ChestLoc = GetActorLocation();
	const float BaseYawRad = FMath::DegreesToRadians(GetActorRotation().Yaw);

	// Squad presets:
	// - EerieMirrorHard: 1 ForemanZombie + 1 SupportBeamBrute + 2 MinerZombie (tough combat for smashing the mirror)
	// - BrokenBridge: 1 LanternMinerZombie + 4 random normal miners (AMinerZombie pickaxe / AHammerMinerZombie short hammer)
	// - Demolisher: 2 DemolisherMinerZombie + 1 MinerZombie (shoringWinch failed heavy-box haul)
	// - Researcher: 1 BlueCrystalResearcher (40x96cm capsule, elite ambush for ExposedCrystalVein)
	// - Brute: 1 SupportBeamBrute (42x109cm capsule) + 1 MinerZombie
	// - OreSpider: 1 BlueCrystalOreSpider (60cm capsule, safe in transition rooms!)
	// - EliteForeman: 1 ForemanZombie + 2 MinerZombie
	// - Light: 2 MinerZombie
	// - Normal/Lantern: 2 MinerZombie + 1 LanternMinerZombie
	TArray<UClass*> SquadClasses;
	if (bEerieMirrorHardSquad)
	{
		SquadClasses = {
			AForemanZombie::StaticClass(),
			ASupportBeamBrute::StaticClass(),
			AMinerZombie::StaticClass(),
			AMinerZombie::StaticClass()
		};
	}
	else if (bBrokenBridgeSquad)
	{
		SquadClasses.Reserve(5);
		FRandomStream SquadRng(HashCombine(static_cast<uint32>(EventSeed), static_cast<uint32>(BridgeAttemptCount * 2654435761u)) ^ static_cast<uint32>(FMath::Rand()));
		for (int32 m = 0; m < 4; ++m)
		{
			SquadClasses.Add(SquadRng.RandBool() ? static_cast<UClass*>(AMinerZombie::StaticClass()) : static_cast<UClass*>(AHammerMinerZombie::StaticClass()));
		}
		SquadClasses.Add(ALanternMinerZombie::StaticClass());
	}
	else if (bDemolisherSquad)
	{
		SquadClasses = { ADemolisherMinerZombie::StaticClass(), ADemolisherMinerZombie::StaticClass(), AMinerZombie::StaticClass() };
	}
	else if (bResearcherSquad)
	{
		SquadClasses = { ABlueCrystalResearcher::StaticClass() };
	}
	else if (bBruteSquad)
	{
		SquadClasses = { ASupportBeamBrute::StaticClass(), AMinerZombie::StaticClass() };
	}
	else if (bOreSpiderSquad)
	{
		SquadClasses = { ABlueCrystalOreSpider::StaticClass() };
	}
	else if (bEliteForeman)
	{
		SquadClasses = { AForemanZombie::StaticClass(), AMinerZombie::StaticClass(), AMinerZombie::StaticClass() };
	}
	else if (bLightSquad)
	{
		SquadClasses = { AMinerZombie::StaticClass(), AMinerZombie::StaticClass() };
	}
	else
	{
		SquadClasses = { AMinerZombie::StaticClass(), AMinerZombie::StaticClass(), ALanternMinerZombie::StaticClass() };
	}

	TArray<FVector> UsedSpots;
	TArray<AActor*> SpawnedList;
	int32 SpawnedCount = 0;

	for (int32 i = 0; i < SquadClasses.Num(); ++i)
	{
		const bool bIsForeman = (SquadClasses[i] == AForemanZombie::StaticClass());
		const bool bIsSpider = (SquadClasses[i] == ABlueCrystalOreSpider::StaticClass());
		const bool bIsBrute = (SquadClasses[i] == ASupportBeamBrute::StaticClass());
		const bool bIsResearcher = (SquadClasses[i] == ABlueCrystalResearcher::StaticClass());
		const bool bIsDemolisher = (SquadClasses[i] == ADemolisherMinerZombie::StaticClass());
		const bool bIsLantern = (SquadClasses[i] == ALanternMinerZombie::StaticClass());
		const bool bPreferBackSpot = bIsLantern || bIsDemolisher || (!bEliteForeman && !bBrokenBridgeSquad && i == 2) || bIsForeman || bIsSpider || bIsBrute || bIsResearcher;
		const float CapR = bIsSpider ? 60.f : ((bIsForeman || bIsBrute) ? 42.f : (bIsResearcher ? 40.f : 34.f));
		const float CapH = bIsSpider ? 80.f : (bIsForeman ? 122.f : (bIsBrute ? 109.f : (bIsResearcher ? 96.f : 90.f)));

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
				const float FallbackAng = BaseYawRad + FMath::DegreesToRadians((i - 1) * 52.f);
				FloorPos = ChestLoc + FVector(FMath::Cos(FallbackAng) * 235.f, FMath::Sin(FallbackAng) * 235.f, 0.f);
				SourceTag = TEXT("GeometricLastResort");
			}
		}

		UsedSpots.Add(FloorPos);
		const float HalfHeightZ = bIsSpider ? 82.f : (bIsForeman ? 120.f : (bIsBrute ? 109.f : (bIsResearcher ? 98.f : 94.f)));
		const FVector SpawnLoc = FloorPos + FVector(0.f, 0.f, HalfHeightZ);
		const FVector ToPlayer = PlayerPawn->GetActorLocation() - SpawnLoc;
		const FRotator FacePlayer(0.f, ToPlayer.Rotation().Yaw, 0.f);

		FActorSpawnParameters SP;
		SP.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AdjustIfPossibleButAlwaysSpawn;

		if (AMinerZombie* Monster = Cast<AMinerZombie>(World->SpawnActor<AActor>(SquadClasses[i], SpawnLoc, FacePlayer, SP)))
		{
			Monster->SpawnPosition = SpawnLoc;
			Monster->Tags.AddUnique(TEXT("DungeonEvent.AmbushMonster"));
			if (AForemanZombie* Foreman = Cast<AForemanZombie>(Monster))
			{
				Foreman->SetSafeRoomSummonAnchors(AmbushSpawnAnchors);
			}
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
			++SpawnedCount;
		}
	}

	if (SpawnedCount != SquadClasses.Num() || SpawnedList.ContainsByPredicate([](AActor* Member){ return !IsValid(Member); }))
	{
		for (AActor* Member : SpawnedList) if (IsValid(Member)) Member->Destroy();
		return 0;
	}
	for (AActor* Member : SpawnedList) SpawnedAmbushMonsters.Add(Member);

	UE_LOG(LogTemp, Display, TEXT("[DungeonRandomEvent] %s ambush spawned %d/%d monsters in room=%s (authoredAnchors=%d)"),
		bDemolisherSquad ? TEXT("DemolisherSquad") : (bResearcherSquad ? TEXT("BlueCrystalResearcher") : (bBruteSquad ? TEXT("SupportBeamBrute") : (bOreSpiderSquad ? TEXT("OreSpider") : (bEliteForeman ? TEXT("EliteForeman") : (bLightSquad ? TEXT("LightMiner") : TEXT("NormalMiner")))))),
		SpawnedCount, SquadClasses.Num(), *RoomCode, AmbushSpawnAnchors.Num());
	return SpawnedCount;
}

// L6483-L6496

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

// L6888-L7868
FDungeonEventResolution ADungeonRandomEventNode::ResolveChoiceOnAuthority(APlayerController* PC, int32 ChoiceIndex)
{
	FDungeonEventResolution Result;
	if (!HasAuthority() || !IsValid(PC) || PC->GetWorld() != GetWorld() || bResolvingChoice || IsActorBeingDestroyed())
	{
		return Result;
	}
	TGuardValue<bool> ResolveGuard(bResolvingChoice, true);

	const bool bChest = IsMysteryChest();
	const bool bGoddess = IsGoddessStatue();
	const bool bDemon = IsDemonStatue();
	const bool bCart = IsAbandonedOreCart();
	const bool bLedger = IsForemanLedger();
	const bool bCrystal = IsExposedCrystalVein();
	const bool bDynamite = IsDynamiteMagazine();
	const bool bToxicGas = IsToxicGasVent();
	const bool bRationCache = IsMinersRationCache();
	const bool bCanaryCage = IsCanaryCage();
	const bool bSpiritShrine = IsMineSpiritShrine();
	const bool bKarstSpring = IsKarstMineralSpring();
	const bool bLanternCode = IsLanternCode();
	const bool bShoringWinch = IsShoringWinch();
	const bool bKeepsake = IsBrokenCrystalDagger() || IsLostSpellbook();
	const bool bSingingMiner = IsSingingMiner();
	const bool bCursedBridge = IsCursedBrokenBridge();
	const bool bResonantStalactite = IsResonantStalactite();
	const bool bStrangeMushroom = IsStrangeCaveMushroom();
	const bool bSymbioticAltar = IsSymbioticAltar();
	const bool bLostResearcher = IsLostResearcher();
	const bool bTreasureVault = IsTreasureVault();
	const bool bTreasureVaultChest = IsTreasureVaultChest();
	const bool bEerieMirror = IsEerieMirror();
	const bool bMimicCallerNode = IsMimicCaller();
	const bool bMimicRemains = IsMimicCallerRemains();
	// Supply Pile is normally the generic-tail event; promote it to an explicit branch (2026-12-11).
	const bool bSupplyPile = !bChest && !bGoddess && !bDemon && !bCart && !bLedger && !bCrystal && !bDynamite
		&& !bToxicGas && !bRationCache && !bCanaryCage && !bSpiritShrine && !bKarstSpring && !bLanternCode
		&& !bShoringWinch && !bKeepsake && !bSingingMiner && !bCursedBridge && !bResonantStalactite
		&& !bStrangeMushroom && !bSymbioticAltar && !bLostResearcher && !bTreasureVault && !bTreasureVaultChest
		&& !bEerieMirror && !bMimicCallerNode && !bMimicRemains;

	// Leave option: DemonStatue & ForemanLedger have NO free leave option (Choice 2 forces combat);
	// MineSpiritShrine has 4 active choices (0..2=Offering, 3=Empty prayer; ESC closes without consuming);
	// GoddessStatue, CanaryCage, LanternCode, ShoringWinch, SingingMiner & TreasureVault have 4 choices (0..2=Act, 3=Leave);
	// MysteryChest & TreasureVaultChest have 2 choices (0=Act, 1=Leave);
	// MinersRationCache, KarstMineralSpring, SymbioticAltar, LostResearcher, BrokenCrystalDagger & all other 3-choice events have 3 choices (0..1=Act, 2=Leave).
	const int32 LeaveIndex = (bDemon || bLedger)
		? INDEX_NONE
		: (bSpiritShrine ? 4 : ((bGoddess || bCanaryCage || bLanternCode || bShoringWinch || bSingingMiner || bTreasureVault) ? 3 : ((bChest || bTreasureVaultChest || bMimicRemains) ? 1 : 2)));
	if (bMimicCallerNode)
	{
		// Pure-action crimson event: resolved only by AMimicCallerEncounter (no dialogue choices).
		Result.bConsumed = false;
		return Result;
	}
	if (ChoiceIndex < 0 || ChoiceIndex >= (LeaveIndex == INDEX_NONE ? 3 : LeaveIndex)
		|| (bSupplyPile && !IsSupplyPile()) || (bTreasureVaultChest && !bVaultChestUnlocked) || IsBridgeAmbushActive())
	{
		Result.bConsumed = false;
		return Result;
	}

	APawn* Pawn = PC->GetPawn();
	if (!IsValid(Pawn) || Pawn->GetController() != PC || !IsWithinInteractRange(Pawn)
		|| (UDungeonRoomSubsystem::Supports(GetWorld()) && !UDungeonRoomSubsystem::IsDungeonPawn(Pawn)))
	{
		return Result;
	}

	UFPSCombatHealthComponent* Health = Pawn->FindComponentByClass<UFPSCombatHealthComponent>();
	if (!Health || Health->IsDead())
	{
		return Result;
	}

	UColdSteelStatusModel* Model = ColdSteelAuthority::ForPawn(Pawn);
	AColdSteelPlayerState* Guest = PC->IsLocalController() ? nullptr : PC->GetPlayerState<AColdSteelPlayerState>();
	// During admission/respawn the guest shadow may be absent or still attached to the previous pawn.
	// A remote request must never read or write the listen host's GameInstance profile.
	const auto* PlayerState = PC->GetPlayerState<AColdSteelPlayerState>();
	if (!IsValid(Model) || Model->RuntimePawn() != Pawn || Model->IsCampfireInventoryPending()
		|| (PlayerState && PlayerState->RoomTransferToken.IsValid())
		|| Model->IsStagingNetworkContainer() || Model->HasUnconfirmedTransactionSave()
		|| (!PC->IsLocalController() && (!IsValid(Guest) || Guest->GetShadowModel() != Model
			|| !Model->IsNetShadowProfile() || Guest->CampfireGuestSlot().IsEmpty())))
	{
		Result.ResultNarrative = TEXT("档案暂未就绪，请稍后重试。");
		Result.SummaryBadge = TEXT("未结算");
		return Result;
	}

	if (IsCompletedFor(PC))
	{
		Result.bConsumed = true;
		Result.OutcomeType = EDungeonEventOutcomeType::None;
		Result.ResultNarrative = bTreasureVault
			? (TreasureVaultWallState == 1
				? TEXT("岩壁裂痕已被彻底破开，通往隐秘藏宝库的洞口敞开在眼前。")
				: TEXT("这道岩壁裂痕已在剧烈坍塌中被厚重碎岩彻底封死，再无通路可寻。"))
			: (bTreasureVaultChest
			? TEXT("这只半埋在金币堆里的藏宝库宝箱已经被开启。")
			: (bLostResearcher
			? (LostResearcherStage == 1
				? TEXT("这名山顶天文台的女研究员已然恢复清醒，正静立在矿室中平复呼吸，对你心怀感激。")
				: TEXT("这间幽暗矿室已重归沉寂，地面只余下几片渐渐黯淡的细碎幽蓝晶屑。"))
			: (bSymbioticAltar
			? TEXT("共生祭坛表面的血肉与血管已彻底凝固发暗，胸骨祭盆里的晶核不再搏动，只余下几簇微凉死寂的残晶。")
			: (bCursedBridge
			? TEXT("断桥已在震响中修复完毕，深渊上方的诡异空气墙也彻底消散。「我恨桥。」")
			: (bKeepsake
			? IsLostSpellbook() ? TEXT("石台上只剩下几缕余烬，封面上的字迹已随火光消失。") : TEXT("石台裂隙中的冷蓝残光已归于沉寂，折断的晶牙匕首静静安卧在蓝晶丛中。")
			: (bSingingMiner
			? TEXT("挥镐矿工的刺耳呓语已经停歇，矿道尽头只余下一只散落着碎矿渣的空矿袋。")
			: (bShoringWinch
			? TEXT("这座危梁悬索绞盘的棘轮与支护脚架已处理完毕，宝箱中的贵重物资也已被悉数清理。")
			: (bLanternCode
			? TEXT("信号灯桩上的黑铁遮光门已紧紧合拢，透镜余温尽散，只余下风化石板上静止的旧矿队暗号记号。")
			: (bKarstSpring
			? TEXT("钙华石盆里的泉水重归平静，只有钟乳石尖仍沿着微湿的岩棱滴落细碎水珠，留下一室清凉湿润的回响。")
			: (bSpiritShrine
			? (bShrineBrazierLit
				? TEXT("地灵供龛右侧的铁火盆正燃着温暖的长明火，老矿神铜像在跳动火光中静默守护着这条深井矿道。")
				: TEXT("这座矿道地灵供龛已经受领了你的供奉，雕石供案前弥漫着安宁沉静的地脉微息。"))
			: (bCanaryCage
			? TEXT("黄铜鸟笼的小门已然敞开，金丝雀循着前方矿风振翅远去，只余下笼底清理干净的巡检残图。")
			: (bRationCache
			? TEXT("这处矿工补给篝火箱的干粮与暗格已被取用整理妥当，只剩石圈里的余火静静跳动。")
			: (bToxicGas
			? TEXT("这座毒气泄压阀的压力表指针已落回安全区，刺鼻硫磺毒瘴也已彻底平息。")
			: (bDynamite
				? (bDynamiteDetonated
					? TEXT("这座炸药储藏库已在剧烈爆炸中彻底化为灰烬，原地只剩焦黑烟痕。")
					: TEXT("这架炸药储藏库的引信已被彻底拆封隔离，再也不会突然引爆。"))
				: (bCrystal
					? TEXT("这簇裸露晶矿脉的精纯魔力已经耗散，只剩下黯淡的碎岩与残晶。")
					: (bLedger
						? TEXT("工头的黑账本已被锁链重新合拢，纸页间再无低语传出。")
						: (bCart
							? TEXT("这辆脱轨的矿车已经被彻底翻查过，只剩下些散落碎矿。")
							: (bDemon
								? TEXT("这座恶魔雕像的血石圣杯已黯淡无光，深渊契约早已缔结完毕。")
								: (bEerieMirror
									? (bMirrorShattered
										? TEXT("这面华丽的哥特落地镜已被砸得支离破碎，只余下挂在雕花木框边缘的残缺镜片与散落一地的碎玻璃。")
										: TEXT("诡异的落地镜已恢复一片死寂的灰雾，镜面深处不再有异样的黑影浮现。"))
									: (bGoddess
									? TEXT("这座古老女神像的圣辉已经消散，神佑之力早已赐予了前来祈祷的旅人。")
									: (bChest
										? TEXT("这只神秘宝箱已经被开启，里面空空如也。")
										: TEXT("这堆冒险者遗物已经被仔细搜寻过，里面只剩下些风化的碎布与空瓶。"))))))))))))))))))))));
		Result.SummaryBadge = GetInteractVerb(/*bCanAct=*/false);
		return Result;
	}

	const FString PlayerKey = BuildPlayerCompletionKey(PC);
	const uint32 EventSalt = bChest ? 541u : (bGoddess ? 997u : (bDemon ? 1483u : (bEerieMirror ? 1759u : (bCart ? 2027u : (bLedger ? 2659u : (bCrystal ? 3217u : (bDynamite ? 3823u : (bToxicGas ? 4421u : (bRationCache ? 5003u : (bCanaryCage ? 5641u : (bSpiritShrine ? 6217u : (bKarstSpring ? 6841u : (bLanternCode ? 7457u : (bShoringWinch ? 8089u : (bKeepsake ? (IsLostSpellbook() ? 8893u : 8677u) : (bSingingMiner ? 9011u : (bCursedBridge ? 9293u : (bSymbioticAltar ? 9539u : (bLostResearcher ? 9817u : 131u)))))))))))))))))));
	const uint32 RollSeed = HashCombine(
		HashCombine(static_cast<uint32>(EventSeed), GetTypeHash(RoomCode)),
		HashCombine(GetTypeHash(PlayerKey), static_cast<uint32>(ChoiceIndex * 7919) + EventSalt));
	FRandomStream Rng(static_cast<int32>(RollSeed));
	const float Roll = Rng.FRand();

	TArray<TPair<FString, int64>> Loot;
	FName BlessingBuffId = NAME_None;
	TMap<FName, float> BlessingEffects;
	float StatusDurationSec = GoddessBlessDurationSec;
	int32 EventCheckBuffCharges = 0;
	bool bDemonApplyWarPact = false;
	bool bDemonRefusalFight = false;
	bool bEliteAmbush = false;
	bool bLightAmbush = false;
	bool bOreSpiderAmbush = false;
	bool bBruteAmbush = false;
	bool bResearcherAmbush = false;
	bool bDemolisherAmbush = false;
	bool bEerieMirrorHardAmbush = false;
	bool bMirrorPhantomBossFight = false;
	bool bShatterEerieMirror = false;
	bool bKeepsakeRepairTrial = false;
	bool bKeepsakeDestroyAmbush = false;
	bool bSingingMinerBossFight = false;
	bool bSymbioticAltarBossAwaken = false;
	bool bLostResearcherTransformFight = false;
	float LethalSacrificeMaxHpRatio = 0.f;
	float AmbushCompanionTrueDamageRatio = 0.f;
	bool bTriggerDynamiteBlast = false;
	bool bTriggerToxicGasLeak = false;
	bool bStokeCampfire = false;
	bool bIgniteShrineBrazier = false;
	bool bRepairM4Bridge = false;
	bool bShatterResonantTip = false;
	FString Offering;
	int64 OfferingQuantity = 1;
	bool bAllowEquippedOffering = false;
	int32 RevealMapDepth = 0;
	float RestoreHealthMaxRatio = 0.f;
	float RestoreManaMaxRatio = 0.f;
	float RestoreHydrationAmount = 0.f;
	float RestoreSanityAmount = 0.f;
	float RestoreSanityMaxRatio = 0.f;
	float DrainSanityAmount = 0.f;
	float AddIntoxicationAmount = 0.f;
	bool bClearPoison = false;
	float TrapTrueDamageRatio = TrapMaxHealthTrueDamageRatio;
	FString CustomTrapNarrative;
	FString CustomTrapBadge;
	FString CustomAmbushNarrative;
	FString CustomAmbushBadge;
	bool bConsumeCheckCharge = false;
	auto RollEventCheck = [&](EDungeonCheckAttribute Attribute, double BaseRate, FRandomStream& Stream)
	{
		// The const overload rolls without spending a charge before the reward can be committed.
		const auto Check = DungeonAttributeCheck::ExecuteRoll(static_cast<const UColdSteelStatusModel*>(Model), Attribute, BaseRate, Stream);
		bConsumeCheckCharge = Check.Preview.EventBuffBonusPct > 0.0;
		return Check;
	};
	auto NotSettled = []()
	{
		FDungeonEventResolution Failure;
		Failure.ResultNarrative = TEXT("本次结算未能保存，请稍后重试。");
		Failure.SummaryBadge = TEXT("未结算 · 可重试");
		return Failure;
	};
	float ManaCost = 0.f;
	auto CommitEventProfile = [&](bool bClaim, int64 SoulCost = 0) -> bool
	{
		// ApplyTrueDamage already synchronizes live state, including death/revive callbacks.
		if (Model->RuntimePawn() != Pawn || Pawn->GetController() != PC) return false;
		if (Result.TrueDamageDealt <= 0.f) Model->SyncRuntime();
		FColdSteelProfile State = Model->Snapshot();
		const FName Claim = bClaim && !State.DungeonRun.RunId.IsEmpty() ? GetClaimKey() : NAME_None;
		if (!Offering.IsEmpty() && !StageCarriedOffering(State, Offering, bAllowEquippedOffering, OfferingQuantity)) return false;
		if (SoulCost > 0)
		{
			if (!ColdSteelCurrency::Debit(State, SoulCost)) return false;
			if (Guest)
			{
				if (State.ServerSoulDebits > ColdSteelCurrency::MaxSouls - SoulCost) return false;
				State.ServerSoulDebits += SoulCost;
			}
		}
		if (bConsumeCheckCharge && !UColdSteelStatusModel::StageDungeonCheckCharge(State)) return false;
		if (!BlessingBuffId.IsNone())
		{
			UColdSteelStatusModel::StageDungeonBuff(State, BlessingBuffId, BlessingEffects,
				EventCheckBuffCharges > 0 ? 0.f : StatusDurationSec, EventCheckBuffCharges);
		}
		if (RestoreHealthMaxRatio > 0.f && !Health->IsDead())
		{
			const float Gain = FMath::Max(1.f, FMath::RoundToFloat(Health->MaxHealth * RestoreHealthMaxRatio));
			State.Health = FMath::Min(Health->MaxHealth, Health->Health + Gain);
		}
		if (RestoreManaMaxRatio > 0.f)
		{
			const float MaxMana = static_cast<float>(UColdSteelStatusModel::ResourceMaximum(State, true));
			State.Mana = FMath::Min(MaxMana, State.Mana + FMath::Max(1.f, FMath::RoundToFloat(MaxMana * RestoreManaMaxRatio)));
		}
		State.Mana = FMath::Max(0.f, State.Mana - ManaCost);
		// ApplyColdSteelProfile restores these only after a successful save, including depletion
		// notifications and intoxication timers. A rejected reward must not mutate live vitals.
		auto& Survival = State.Survival;
		Survival.Hydration = FMath::Clamp(Survival.Hydration + RestoreHydrationAmount, 0.f, Survival.MaxHydration);
		Survival.Sanity = FMath::Clamp(Survival.Sanity + RestoreSanityAmount + Survival.MaxSanity * RestoreSanityMaxRatio
			- DrainSanityAmount, 0.f, Survival.MaxSanity);
		if (RestoreHydrationAmount > 0.f && !Survival.IsDeprived()) Survival.DeprivationSeconds = 0.f;
		Survival.Intoxication = FMath::Min(Survival.Intoxication + AddIntoxicationAmount, FFPSSurvivalState::MaxIntoxication);
		if (!Model->CommitDungeonEvent(MoveTemp(State), Claim, Loot, GetActorLocation(), Guest)) return false;
		if (bConsumeCheckCharge || !BlessingBuffId.IsNone()) Model->SyncDungeonBattleTiles();
		if (RestoreHealthMaxRatio > 0.f || RestoreHydrationAmount > 0.f || RestoreSanityAmount > 0.f
			|| RestoreSanityMaxRatio > 0.f || DrainSanityAmount > 0.f || AddIntoxicationAmount > 0.f) Pawn->ForceNetUpdate();
		if (Guest) Guest->NotifyWarehouseUpgradeCommitted();
		return true;
	};
	// One-shot actors keep their roster for EndPlay. A retryable bridge can forget its cleared wave.
	if (bCursedBridge) SpawnedAmbushMonsters.RemoveAll([](const auto& Member){ return !Member.IsValid(); });
	const int32 PreviousMonsterCount = SpawnedAmbushMonsters.Num();
	// Clear only the space required by a replacement actor. Keep the original presentation
	// and replicated state intact until the profile commit succeeds.
	UPrimitiveComponent* ReplacedCollision = nullptr;
	ECollisionEnabled::Type OriginalCollision = ECollisionEnabled::NoCollision;
	auto MakeSpawnSpace = [&](UPrimitiveComponent* Component)
	{
		if (!Component) return;
		ReplacedCollision = Component;
		OriginalCollision = Component->GetCollisionEnabled();
		Component->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	};
	ASymbioticHeartBoss* AwakenedHeart = nullptr;
	AFreshlyCorruptedResearcher* TransformedResearcher = nullptr;
	auto DiscardEncounter = [&]()
	{
		while (SpawnedAmbushMonsters.Num() > PreviousMonsterCount)
		{
			if (AActor* Member = SpawnedAmbushMonsters.Pop(EAllowShrinking::No).Get()) Member->Destroy();
		}
		if (bKeepsakeRepairTrial) SpawnedTrial.Reset();
		if (IsValid(ReplacedCollision)) ReplacedCollision->SetCollisionEnabled(OriginalCollision);
	};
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

	if (bMimicRemains)
	{
		// mimicCaller fire outcome: search the charred explorer remains (glowing loot point).
		Result.OutcomeType = EDungeonEventOutcomeType::RewardEnhancementStone;
		Loot.Add({ FString(ColdSteelCurrency::Definition), MimicCallerRemainsSouls });
		Loot.Add({ TEXT("enhancement_stone"), MimicCallerRemainsEnhancementStones });
		Result.ResultNarrative = TEXT("你拨开仍在冒烟的焦黑碎晶。拟态魔晶退入岩缝时丢下的“伪装”竟是一具真正的探险者骸骨——它一直抱着这具尸骸，模仿着他临终前的呼救。烧焦的背包夹层里，还裹着几件未被烈火吞噬的遗物。");
		Result.SummaryBadge = FString::Printf(TEXT("获得奖励 · 灵魂 ×%d · 强化石 ×%d"),
			static_cast<int32>(MimicCallerRemainsSouls), static_cast<int32>(MimicCallerRemainsEnhancementStones));
	}
	else if (bEerieMirror)
	{
		// Universal Gold Event #5: Eerie Floor Mirror (eerieMirror)
		if (ChoiceIndex == 0)
		{
			// Server-authoritative SAN >= 60 prerequisite gate
			float CurSanity = 100.f;
			if (const UFPSSurvivalComponent* Survival = Pawn->FindComponentByClass<UFPSSurvivalComponent>())
			{
				CurSanity = Survival->GetState().Sanity;
			}
			if (CurSanity < EerieMirrorInspectMinSanity - 0.01f)
			{
				Result.OutcomeType = EDungeonEventOutcomeType::None;
				Result.bConsumed = false;
				Result.ResultNarrative = TEXT("你的心神过于动荡，目光刚触及镜中黑影便一阵眩晕，无法镇定细察。");
				Result.SummaryBadge = FString::Printf(TEXT("理智不足 · 当前 SAN %d / 需要 %d"),
					FMath::FloorToInt(CurSanity), FMath::RoundToInt(EerieMirrorInspectMinSanity));
				return Result;
			}

			const auto CheckRes = RollEventCheck(EDungeonCheckAttribute::Spirit, EerieMirrorInspectSpiritBaseRatePct, Rng);
			const FString CheckLine = DungeonAttributeCheck::FormatResultLine(CheckRes);
			if (CheckRes.bSuccess)
			{
				Result.OutcomeType = EDungeonEventOutcomeType::RewardBlessing;
				RevealMapDepth = EerieMirrorInspectRevealDepth;
				BlessingBuffId = TEXT("mirrorInsight");
				BlessingEffects.Add(TEXT("eventCheckRateBonusPct"), EerieMirrorInsightBonusPct);
				EventCheckBuffCharges = EerieMirrorInsightCheckCharges;
				Result.ResultNarrative = FString::Printf(
					TEXT("%s\n\n你强压住心悸，死死盯住镜中那道模糊的黑影。随着镜面微雾缓缓褪去，黑影背后的空间竟映出了幽深通道的错位倒影——前路轮廓在脑海中清晰浮现，一股冰冷而敏锐的直觉悄然沉淀在心底。"),
					*CheckLine);
				Result.SummaryBadge = FString::Printf(
					TEXT("判定成功 · 侦察前方 %d 层矿室 · 获得「镜中洞察」（后续 %d 次判定 +%d%%）"),
					EerieMirrorInspectRevealDepth,
					EerieMirrorInsightCheckCharges,
					FMath::RoundToInt(EerieMirrorInsightBonusPct));
			}
			else
			{
				float MaxSanity = 100.f;
				if (const UFPSSurvivalComponent* Survival = Pawn->FindComponentByClass<UFPSSurvivalComponent>())
				{
					MaxSanity = FMath::Max(1.f, Survival->GetState().MaxSanity);
				}
				const float SanLoss = FMath::Max(1.f, FMath::RoundToFloat(MaxSanity * EerieMirrorInspectFailMaxSanityRatio));
				Result.OutcomeType = EDungeonEventOutcomeType::TrapDebuff;
				DrainSanityAmount = SanLoss;
				BlessingBuffId = TEXT("mentalWeakness");
				BlessingEffects.Add(TEXT("magicDamagePercent"), EerieMirrorMentalWeaknessMagicDmgPct);
				BlessingEffects.Add(TEXT("magicCooldownPercent"), EerieMirrorMentalWeaknessMagicCdPct);
				StatusDurationSec = EerieMirrorMentalWeaknessDurationSec;
				Result.ResultNarrative = FString::Printf(
					TEXT("%s\n\n镜中的漆黑剪影忽然微微偏过头颅，与你的动作彻底错开。冰冷的深渊凝视直刺识海，一阵尖锐耳鸣猛然炸响，思绪仿佛被寒雾死死扼住。"),
					*CheckLine);
				Result.SummaryBadge = FString::Printf(
					TEXT("判定失败 · 失去 25%% 最大 SAN（-%d）· 精神虚弱（魔法伤害-15%%、魔法冷却+25%%，10 分钟）"),
					FMath::RoundToInt(SanLoss));
			}
		}
		else
		{
			// Option 1: 【砸碎镜子】 — shatter mirror glass across network & awaken Boss 「镜中虚影」
			Result.OutcomeType = EDungeonEventOutcomeType::TrapAmbush;
			bMirrorPhantomBossFight = true;
			bShatterEerieMirror = true;
			CustomAmbushNarrative = TEXT("你毫不犹豫地狠狠砸向古镜！刺耳的碎裂声在房间内回荡，暗银镜片四散崩飞——镜中那道模糊的漆黑倒影竟踏碎镜框缓步走出，周身溢散着令人窒息的灰黑死雾！");
			CustomAmbushBadge = TEXT("镜面碎裂 · 首领战：镜中虚影（封锁出入口）");
		}
	}
	else if (bTreasureVault)
	{
		// Mine-Exclusive Gold Event #18: Hidden Treasure Vault (treasureVault).
		// Any failed attempt immediately collapses & permanently seals the fissure ("一次失败即坍塌封死")!
		if (ChoiceIndex == 0)
		{
			// Option 0: 【尝试爆破】 — Explosive placeholder gate (cannot commit while lacking explosive)
			if (!HasTreasureVaultExplosiveItem(Model))
			{
				Result.bConsumed = false;
				Result.OutcomeType = EDungeonEventOutcomeType::None;
				Result.ResultNarrative = TEXT("你摸遍随身行囊，手头并没有可用于破岩的爆炸物。");
				Result.SummaryBadge = TEXT("缺少爆炸物 · 可改用十字镐或火球术");
				return Result;
			}
			Result.OutcomeType = EDungeonEventOutcomeType::RewardPotion;
			Result.ResultNarrative = TEXT("一声轰隆巨响震荡洞壁！炸药精准崩碎了裂缝两侧的岩栓，烟尘散去后，通往闪耀金海的隐秘藏宝库通道彻底敞开！");
			Result.SummaryBadge = TEXT("爆破成功 · 藏宝库通道已开启，可入内开启宝箱！");
		}
		else if (ChoiceIndex == 1)
		{
			// Option 1: 【尝试挖掘】 — Requires tool_pickaxe (bag or equipped) + Strength T4.
			if (CountCarriedItem(Model, TEXT("tool_pickaxe"), /*bAllowEquipped=*/true) <= 0)
			{
				Result.bConsumed = false;
				Result.OutcomeType = EDungeonEventOutcomeType::None;
				Result.ResultNarrative = TEXT("你试着扳动裂缝边缘的碎石，厚重的石灰岩却纹丝不动。");
				Result.SummaryBadge = TEXT("需要持有十字镐");
				return Result;
			}
			const auto CheckRes = RollEventCheck(EDungeonCheckAttribute::Strength, TreasureVaultMineStrBaseRatePct, Rng);
			const FString CheckLine = DungeonAttributeCheck::FormatResultLine(CheckRes);
			if (CheckRes.bSuccess)
			{
				Result.OutcomeType = EDungeonEventOutcomeType::RewardPotion;
				Result.ResultNarrative = FString::Printf(
					TEXT("%s\n\n你握紧十字镐顺着岩层节理连续猛凿，沉闷的崩裂声陡然化作轰然震响！整面裂痕岩壁应声炸裂崩塌，漫天碎石飞溅四散——闪闪发光的金币堆与半埋其中的矿洞宝箱赫然呈现在眼前！"),
					*CheckLine);
				Result.SummaryBadge = TEXT("判定成功 · 十字镐破壁成功，藏宝库通道已开启");
			}
			else
			{
				Result.OutcomeType = EDungeonEventOutcomeType::TrapTrueDamage;
				TrapTrueDamageRatio = TreasureVaultMineFailMaxHpRatio;
				CustomTrapNarrative = FString::Printf(
					TEXT("%s\n\n十字镐一镐砸偏了受力岩楔！整段脆弱的拱顶瞬间剧烈震颤、巨石如雨轰然倾泻——飞迸的崩岩狠狠砸伤了你的肩背，整道通往藏宝库的裂缝也被厚重塌方死死封死！"),
					*CheckLine);
				CustomTrapBadge = TEXT("判定失败 · 15% 真伤 · 裂痕已坍塌封死");
			}
		}
		else
		{
			// Option 2: 【尝试魔法】 — Requires Fireball Lv >= 5 + Intelligence T4 roll; fail -> -15% MaxMana + permanent collapse!
			const int32 FireballLv = Model ? ColdSteelSkillTree::SkillLevel(Model->ProfileView(), FName(TEXT("fireball"))) : 0;
			if (FireballLv < TreasureVaultRequiredFireballLevel)
			{
				Result.bConsumed = false;
				Result.OutcomeType = EDungeonEventOutcomeType::None;
				Result.ResultNarrative = TEXT("你的火球术造诣尚不足以精准震裂如此厚重的矿岩。");
				Result.SummaryBadge = FString::Printf(TEXT("需要火球术 Lv.%d（当前 Lv.%d）"), TreasureVaultRequiredFireballLevel, FireballLv);
				return Result;
			}
			const auto CheckRes = RollEventCheck(EDungeonCheckAttribute::Intelligence, TreasureVaultMagicIntBaseRatePct, Rng);
			const FString CheckLine = DungeonAttributeCheck::FormatResultLine(CheckRes);
			if (CheckRes.bSuccess)
			{
				Result.OutcomeType = EDungeonEventOutcomeType::RewardPotion;
				Result.ResultNarrative = FString::Printf(
					TEXT("%s\n\n你凝练出一枚炽白灼热的高阶火球直贯裂缝深处！热胀爆燃在岩隙间轰然炸开，焦黑的碎岩向四周崩飞——烈焰散尽后，一条畅通无阻的通道直通堆满闪烁金币的隐秘藏宝库！"),
					*CheckLine);
				Result.SummaryBadge = TEXT("判定成功 · 火球破壁成功，藏宝库通道已开启");
			}
			else
			{
				const float MaxMp = static_cast<float>(UColdSteelStatusModel::ResourceMaximum(Model->ProfileView(), true));
				ManaCost = FMath::Min(Model->ProfileView().Mana, FMath::Max(1.f, FMath::RoundToFloat(MaxMp * TreasureVaultMagicFailMaxMpRatio)));
				const int32 DeductedMp = FMath::RoundToInt(ManaCost);

				Result.OutcomeType = EDungeonEventOutcomeType::None;
				Result.ResultNarrative = FString::Printf(
					TEXT("%s\n\n高阶火球在窄缝内失控反震，狂暴的火系魔力逆冲经脉抽干了你大量魔力！失衡的气浪随即震垮了裂口上方的松动岩层，巨石轰然堆落将整座藏宝库永久封死！"),
					*CheckLine);
				Result.SummaryBadge = FString::Printf(TEXT("判定失败 · 扣除 15%% 最大魔法值（-%d）· 裂痕已坍塌封死"), DeductedMp);
			}
		}
	}
	else if (bTreasureVaultChest)
	{
		// Interior Half-Buried Tilted Treasure Vault Chest — 2026-12-12 Excel alignment: 2000 souls reward!
		if (!bVaultChestUnlocked)
		{
			Result.bConsumed = false;
			return Result;
		}
		Result.OutcomeType = EDungeonEventOutcomeType::RewardSouls;
		Loot.Add({ FString(ColdSteelCurrency::Definition), TreasureVaultChestSouls });
		Result.ResultNarrative = TEXT("你拂去铁带古箱上的矿灰与散落金币，伴随着沉厚清脆的机括回响掀开了拱形箱盖！箱内璀璨金辉映亮整间藏宝库，你将其中尘封的丰厚积蓄尽数收入囊中。");
		Result.SummaryBadge = FString::Printf(TEXT("开启藏宝库宝箱 · 获得灵魂 ×%lld"), TreasureVaultChestSouls);
	}
	else if (bLostResearcher)
	{
		// Mine-Exclusive Gold Event #17: Lost Researcher (lostResearcher) — 2026-12-12 Excel alignment (T2/T2).
		if (ChoiceIndex == 0)
		{
			// Option 0: 【尝试安抚】 — Spirit T2 check: success -> gratitude (reserved future reward); fail -> head crystal erupts into Elite combat!
			const auto CheckRes = RollEventCheck(EDungeonCheckAttribute::Spirit, LostResearcherSootheSpiritBaseRatePct, Rng);
			const FString CheckLine = DungeonAttributeCheck::FormatResultLine(CheckRes);
			if (CheckRes.bSuccess)
			{
				// Clean gratitude resolution (reward hook reserved cleanly for future tuning!)
				Result.OutcomeType = EDungeonEventOutcomeType::None;
				Result.ResultNarrative = FString::Printf(
					TEXT("%s\n\n你压低声音稳住呼吸，以清明坚定的精神力隔断了矿壁间回荡的诡异低鸣。眼前的天文台女研究员猛然一颤，瞳孔深处那抹冷蓝暗芒随之褪去——她长长吐出一口气，拍了拍星纹裙摆上的矿灰，满怀感激地向你致谢：「多亏了你……刚才我的脑子里全是蓝晶的回音，差点就彻底迷失在这座矿洞里了！」"),
					*CheckLine);
				Result.SummaryBadge = TEXT("判定成功 · 迷路的研究员恢复清醒并向你致谢");
			}
			else
			{
				Result.OutcomeType = EDungeonEventOutcomeType::TrapAmbush;
				bLostResearcherTransformFight = true;
				CustomAmbushNarrative = FString::Printf(
					TEXT("%s\n\n你的安抚话音未落，她骤然僵直仰首，发出一声非人的凄厉抽气——刹那间刺目的幽蓝晶光自她颅内轰然炸裂！无数尖锐蓝晶破骨而出取代了她的头颅，异变后的精英研究员狂暴扑来，来路与出口铁闸门随之锁死！"),
					*CheckLine);
				CustomAmbushBadge = TEXT("判定失败 · 迎战精英「刚被侵蚀的研究员」（封锁出入口）");
			}
		}
		else
		{
			// Option 1: 【直接开打】 — Strength T2 check: success -> instant kill + loot; fail -> head crystal erupts into Elite combat!
			const auto CheckRes = RollEventCheck(EDungeonCheckAttribute::Strength, LostResearcherStrikeStrBaseRatePct, Rng);
			const FString CheckLine = DungeonAttributeCheck::FormatResultLine(CheckRes);
			if (CheckRes.bSuccess)
			{
				Result.OutcomeType = EDungeonEventOutcomeType::RewardEnhancementStone;
				Loot.Add({ TEXT("enhancement_stone"), LostResearcherStrikeEnhancementStones });
				Loot.Add({ FString(ColdSteelCurrency::Definition), LostResearcherStrikeSouls });
				Result.ResultNarrative = FString::Printf(
					TEXT("%s\n\n「管它是啥，看起来就不像好东西！」你毫不迟疑地抢先发难，一记势大力沉的凌厉重击趁她颅内蓝晶尚未完全破骨而出便精准砸碎要害！细碎的蓝晶碴与失控灵能轰然溃散，你干净利落地提前终结了这场异变，并顺手收走了她身上凝结的战利品。"),
					*CheckLine);
				Result.SummaryBadge = FString::Printf(
					TEXT("判定成功 · 先手击杀 · 获得强化石 ×%lld、灵魂 ×%lld"),
					LostResearcherStrikeEnhancementStones, LostResearcherStrikeSouls);
			}
			else
			{
				Result.OutcomeType = EDungeonEventOutcomeType::TrapAmbush;
				bLostResearcherTransformFight = true;
				CustomAmbushNarrative = FString::Printf(
					TEXT("%s\n\n你的突袭失了准头，反倒剧烈震荡了她颅内本就濒临爆发的矿脉晶核！「轰」的一声闷响，幽蓝晶簇瞬间炸穿她的头颅化作狰狞晶石脑袋——失控的精英研究员猛扑而来，房间出入口铁闸门轰然落下！"),
					*CheckLine);
				CustomAmbushBadge = TEXT("判定失败 · 迎战精英「刚被侵蚀的研究员」（封锁出入口）");
			}
		}
	}
	else if (bSymbioticAltar)
	{
		// Mine-Exclusive Crimson High-Risk Event #16: Symbiotic Altar of Flesh & Crystal (symbioticAltar).
		if (ChoiceIndex == 0)
		{
			// Option 0: 【我居然会向这种东西献祭】 — Lethal 60% MaxHP + SAN -40 -> 600s symbioticFleshPact (+20/+20/+10/+10)
			LethalSacrificeMaxHpRatio = SymbioticAltarPactHpRatio;
			DrainSanityAmount = SymbioticAltarPactSanityCost;
			Result.OutcomeType = EDungeonEventOutcomeType::RewardDemonPact;
			BlessingBuffId = FName(TEXT("symbioticFleshPact"));
			BlessingEffects.Add(TEXT("atkPercent"), SymbioticAltarPactAtkPct);
			BlessingEffects.Add(TEXT("matkPercent"), SymbioticAltarPactMatkPct);
			BlessingEffects.Add(TEXT("critChanceFlat"), SymbioticAltarPactCritPct);
			BlessingEffects.Add(TEXT("moveSpeedPercent"), SymbioticAltarPactMovePct);
			StatusDurationSec = SymbioticAltarPactDurationSec;
		}
		else
		{
			// Option 1: 【攻击心脏】 — Sheds lower basalt pedestal & awakens Secret Boss 「共生心脏 (ASymbioticHeartBoss)」!
			Result.OutcomeType = EDungeonEventOutcomeType::TrapAmbush;
			bSymbioticAltarBossAwaken = true;
			CustomAmbushNarrative = TEXT("你挥击斩向胸骨祭盆中剧烈搏动的血晶心核！一声震裂洞窟的闷响轰然炸开——祭坛下方的漆黑玄武岩石座瞬间崩裂剥落，无数碎岩四散飞溅！两截森白畸变的巨型骨腿撑地暴起，隐藏高难首领「共生心脏」彻底苏醒，来路与出口铁闸门随之死死封锁！");
			CustomAmbushBadge = TEXT("石座崩落 · 隐藏首领「共生心脏」觉醒（封锁出入口）");
		}
	}
	else if (bStrangeMushroom)
	{
		// Mine-Exclusive Gold Normal Event: Strange Cave Mushroom (strangeCaveMushroom) — 2026-12-12 Excel alignment (T2/T2).
		if (ChoiceIndex == 0)
		{
			const auto CheckRes = RollEventCheck(EDungeonCheckAttribute::Intelligence, StrangeCaveMushroomIdentifyBaseRatePct, Rng);
			const FString CheckLine = DungeonAttributeCheck::FormatResultLine(CheckRes);
			if (CheckRes.bSuccess)
			{
				Result.OutcomeType = EDungeonEventOutcomeType::RewardPotion;
				Loot.Add({ TEXT("cavern_glowing_purple_mushroom"), StrangeCaveMushroomIdentifyRewardCount });
				Result.ResultNarrative = FString::Printf(
					TEXT("%s\n\n你借着幽微荧光仔细比对菌褶纹路与孢子色泽，精准避开带毒的蜂窝伴生株，利落地割下几株菌脉饱满、泛着紫青微光的罕见洞穴紫菇妥善收好。"),
					*CheckLine);
				Result.SummaryBadge = FString::Printf(
					TEXT("判定成功 · 获得洞穴荧光紫蘑菇 ×%lld"),
					StrangeCaveMushroomIdentifyRewardCount);
			}
			else
			{
				Result.OutcomeType = EDungeonEventOutcomeType::None;
				Result.ResultNarrative = FString::Printf(
					TEXT("%s\n\n你俯身端详半晌，却难以分辨这些奇异紫菇的剧毒菌株与可食部分，菌褶间的微光也在潮气里渐趋黯淡。稳妥起见你收手退开，并未贸然采摘。"),
					*CheckLine);
				Result.SummaryBadge = TEXT("判定失败 · 辨识未果，安全退开无损失");
			}
		}
		else
		{
			const auto CheckRes = RollEventCheck(EDungeonCheckAttribute::Constitution, StrangeCaveMushroomTasteBaseRatePct, Rng);
			const FString CheckLine = DungeonAttributeCheck::FormatResultLine(CheckRes);
			if (CheckRes.bSuccess)
			{
				Result.OutcomeType = EDungeonEventOutcomeType::RewardBlessing;
				BlessingBuffId = FName(TEXT("glowingPurpleMushroomBuff"));
				BlessingEffects.Add(TEXT("moveSpeedPercent"), StrangeCaveMushroomMoveSpeedBonusPct);
				BlessingEffects.Add(TEXT("hpRegenMaxHpPercent"), StrangeCaveMushroomMaxHpRegenPctPerSec);
				BlessingEffects.Add(TEXT("clearOnDeath"), 1.f);
				StatusDurationSec = StrangeCaveMushroomBuffDurationSec;
				Result.ResultNarrative = FString::Printf(
					TEXT("%s\n\n你咬牙扯下一块荧光紫菌送入口中，微凉辛甜的汁液顺喉而下。强韧的体魄迅速化解了残余毒素，只余一股轻盈温热的活性脉动流遍四肢百骸。"),
					*CheckLine);
				Result.SummaryBadge = TEXT("判定成功 · 获得「荧光紫蘑菇」（移速+10%、每秒恢复0.5%最大生命，10 分钟，死亡消失）");
			}
			else
			{
				Result.OutcomeType = EDungeonEventOutcomeType::TrapTrueDamage;
				TrapTrueDamageRatio = StrangeCaveMushroomTasteFailDmgRatio;
				AddIntoxicationAmount = StrangeCaveMushroomTasteFailIntoxication;
				CustomTrapNarrative = FString::Printf(
					TEXT("%s\n\n刚咽下那口黏滑菌肉，一股灼烈麻痹的致幻菌毒便直冲天灵！胃腑翻江倒海、眼前洞壁顿时天旋地转，浓烈如烈酒般的眩晕感瞬间灌满全身！"),
					*CheckLine);
				CustomTrapBadge = FString::Printf(
					TEXT("判定失败 · 10%% 真伤 · 叠加 %d 层醉酒度"),
					FMath::RoundToInt(StrangeCaveMushroomTasteFailIntoxication));
			}
		}
	}
	else if (bResonantStalactite)
	{
		// Mine-Exclusive Gold Normal Event: Resonant Stalactite (resonantStalactite) — 2026-12-12 Excel alignment (T2/T1, SAN +50, fail 10%).
		if (ChoiceIndex == 0)
		{
			const auto CheckRes = RollEventCheck(EDungeonCheckAttribute::Strength, ResonantStalactiteSmashBaseRatePct, Rng);
			const FString CheckLine = DungeonAttributeCheck::FormatResultLine(CheckRes);
			if (CheckRes.bSuccess)
			{
				bShatterResonantTip = true;
				Result.OutcomeType = EDungeonEventOutcomeType::RewardEnhancementStone;
				Loot.Add({ TEXT("enhancement_stone"), ResonantStalactiteSmashEnhancementStones });
				Result.ResultNarrative = FString::Printf(
					TEXT("%s\n\n你沉肩蓄力，干脆利落地一击砸在最粗壮那根晶化钟乳石的共振节理上！清越如钟磬的脆响震荡四壁，顶冠晶柱应声整齐崩落——你从碎晶核心剥离出温润沉手的晶髓结晶，洞中催眠般的滴水回声也随之归于平息。"),
					*CheckLine);
				Result.SummaryBadge = FString::Printf(
					TEXT("判定成功 · 敲碎晶化主柱 · 获得强化石 ×%lld"),
					ResonantStalactiteSmashEnhancementStones);
			}
			else
			{
				Result.OutcomeType = EDungeonEventOutcomeType::TrapTrueDamage;
				TrapTrueDamageRatio = ResonantStalactiteSmashFailDmgRatio;
				CustomTrapNarrative = FString::Printf(
					TEXT("%s\n\n发力角度偏了半分，刺耳的失谐巨震沿着石柱直冲洞顶！数块松动的湿重钙华与尖锐石锥轰然坠落，引发局部落石狠狠砸中了你的肩背！"),
					*CheckLine);
				CustomTrapBadge = TEXT("判定失败 · 引发局部落石 · 15% 真伤");
			}
		}
		else
		{
			const auto CheckRes = RollEventCheck(EDungeonCheckAttribute::Intelligence, ResonantStalactiteMeditateBaseRatePct, Rng);
			const FString CheckLine = DungeonAttributeCheck::FormatResultLine(CheckRes);
			if (CheckRes.bSuccess)
			{
				Result.OutcomeType = EDungeonEventOutcomeType::RewardBlessing;
				RestoreSanityAmount = ResonantStalactiteMeditateSanityGain;
				Result.ResultNarrative = FString::Printf(
					TEXT("%s\n\n你闭上双眼，以清明灵台解析着水滴敲击晶柱的奇异节拍，将混乱的低频杂音逐一剥离。宛如圣堂编钟般的清冽回声涤荡过识海，积郁的矿洞压迫与躁动一扫而空。"),
					*CheckLine);
				Result.SummaryBadge = FString::Printf(
					TEXT("判定成功 · 顺拍冥想 · SAN +%d"),
					FMath::RoundToInt(ResonantStalactiteMeditateSanityGain));
			}
			else
			{
				Result.OutcomeType = EDungeonEventOutcomeType::TrapTrueDamage;
				TrapTrueDamageRatio = ResonantStalactiteMeditateFailDmgRatio;
				CustomTrapNarrative = FString::Printf(
					TEXT("%s\n\n你试图顺着回声入定，却在瞬息间被叠加失控的催眠颤音拖入恍惚！尖锐的晶石共振震得气血翻涌，头顶震落的细碎晶碴划破肩背，令你吃痛惊醒。"),
					*CheckLine);
				CustomTrapBadge = TEXT("判定失败 · 共振反噬 · 10% 真伤");
			}
		}
	}
	else if (bCursedBridge)
	{
		// M4-Exclusive Crimson Event: Cursed Broken Bridge (cursedBrokenBridge) — 2026-12-12 Excel alignment (T4/T4, repeatable).
		// An invalid attempt (e.g. insufficient souls) must not advance the shared retry stream.
		FRandomStream BridgeRng(static_cast<int32>(HashCombine(RollSeed, (BridgeAttemptCount + 1u) * 0x9E3779B9u)));

		if (ChoiceIndex == 0)
		{
			const auto CheckRes = RollEventCheck(EDungeonCheckAttribute::Strength, CursedBridgeRepairStrBaseRatePct, BridgeRng);
			const FString CheckLine = DungeonAttributeCheck::FormatResultLine(CheckRes);
			if (CheckRes.bSuccess)
			{
				bRepairM4Bridge = true;
				Result.OutcomeType = EDungeonEventOutcomeType::RewardBlessing;
				Result.ResultNarrative = FString::Printf(
					TEXT("%s\n\n伴随沉闷的木石轰鸣，断裂的橡木纵梁与锈蚀铁链在深渊上空重新咬合拼拢，封锁全室的无形空气墙随之崩散！你望着脚下吱呀作响的桥板长长叹了口气：\n\n「我恨桥。」"),
					*CheckLine);
				Result.SummaryBadge = TEXT("判定成功 · 断桥已合拢、空气墙已解除 · 「我恨桥。」");
			}
			else
			{
				if (!SpawnAmbushSquad(Pawn, false, false, false, false, /*bBrokenBridgeSquad=*/true)) return NotSettled();
				if (bConsumeCheckCharge && !CommitEventProfile(false))
				{
					DiscardEncounter();
					return NotSettled();
				}
				++BridgeAttemptCount;
				LockEncounter(CombatObjective);
				const float RawDamage = FMath::Max(1.f, FMath::RoundToFloat(Health->MaxHealth * CursedBridgeRepairStrFailDmgRatio));
				Result.TrueDamageDealt = Health->ApplyTrueDamage(RawDamage, this);
				Pawn->ForceNetUpdate();
				const int32 RoundedDmg = FMath::RoundToInt(Result.TrueDamageDealt);

				// Repeatable failure: do NOT consume node; player regains combat control immediately via TrapAmbush banner!
				Result.OutcomeType = EDungeonEventOutcomeType::TrapAmbush;
				Result.bConsumed = false;
				Result.ResultNarrative = FString::Printf(
					TEXT("%s\n\n断梁在强拉之下猛然反震崩裂，飞溅的碎木与崩岩狠狠砸伤了你！刺耳的断裂回声更惊动了深处潜伏的矿工群循声扑杀而来——击退伏兵后仍可再次尝试修复。"),
					*CheckLine);
				Result.SummaryBadge = FString::Printf(
					TEXT("判定失败 · 10%% 真伤（%d）· 伏击：随机矿工 ×4 + 提灯矿工 ×1（可再次尝试）"),
					RoundedDmg);
				return Result;
			}
		}
		else if (ChoiceIndex == 1)
		{
			const int64 CurSouls = Model->ProfileView().Souls;
			if (CurSouls < CursedBridgeSacrificeSoulCost)
			{
				Result.bConsumed = false;
				Result.OutcomeType = EDungeonEventOutcomeType::None;
				Result.ResultNarrative = TEXT("你身上残留的灵魂不足以回应深渊断桥的索求……");
				Result.SummaryBadge = FString::Printf(TEXT("灵魂不足 · 当前 %lld / 需要 %lld"), CurSouls, CursedBridgeSacrificeSoulCost);
				return Result;
			}

			const auto CheckRes = RollEventCheck(EDungeonCheckAttribute::Spirit, CursedBridgeSacrificeSpiritBaseRatePct, BridgeRng);
			const FString CheckLine = DungeonAttributeCheck::FormatResultLine(CheckRes);
			if (CheckRes.bSuccess)
			{
				bRepairM4Bridge = true;
				Result.OutcomeType = EDungeonEventOutcomeType::RewardBlessing;
				Result.ResultNarrative = FString::Printf(
					TEXT("%s\n\n你以沉凝的精神意志压过裂隙深处的诡异低语，断桥纵梁应声在半空合拢，封锁左右岩壁的无形空气墙彻底消散！看着终于恢复完整的木桥，你忍不住嘀咕出声：\n\n「我恨桥。」"),
					*CheckLine);
				Result.SummaryBadge = TEXT("判定成功 · 断桥已合拢、空气墙已解除 · 「我恨桥。」");
			}
			else
			{
				if (!CommitEventProfile(false, CursedBridgeSacrificeSoulCost)) return NotSettled();
				++BridgeAttemptCount;
				const int64 RemainingSouls = Model->ProfileView().Souls;
				// Repeatable failure: do NOT consume node; allow immediate retry or temporary leave!
				Result.OutcomeType = EDungeonEventOutcomeType::TrapDebuff;
				Result.bConsumed = false;
				Result.ResultNarrative = FString::Printf(
					TEXT("%s\n\n深渊裂隙间传来刺骨的贪婪回响，一缕缕灵魂被无形诡障硬生生抽离吞噬，但断桥依旧纹丝不动……你仍可再次尝试。"),
					*CheckLine);
				Result.SummaryBadge = FString::Printf(
					TEXT("判定失败 · 损失灵魂 ×%lld（剩余 %lld · 可再次尝试）"),
					CursedBridgeSacrificeSoulCost, RemainingSouls);
				return Result;
			}
		}
	}
	else if (bSingingMiner)
	{
		// Red High-Risk Mine-Exclusive Event #13: 「仍在挥镐的"矿工"」 (singingMiner) — 2026-12-12 Excel alignment (T4/T4/T4, Choice 1 Strength, Dirge +25%/-0.5% MaxHP/s).
		if (ChoiceIndex == 0)
		{
			// Option 1: 【顺走他脚边的矿袋】 — Agility T4
			const auto Check = RollEventCheck(EDungeonCheckAttribute::Agility, SingingMinerStealDexBaseRatePct, Rng);
			const FString CheckLine = DungeonAttributeCheck::FormatResultLine(Check);
			if (Check.bSuccess)
			{
				DrainSanityAmount = 12.f;
				Result.OutcomeType = EDungeonEventOutcomeType::RewardSouls;
				Loot.Add({ TEXT("souls"), 450 });
				Loot.Add({ TEXT("ironOre"), 4 });
				Loot.Add({ TEXT("silverOre"), 3 });
				Loot.Add({ TEXT("goldOre"), 2 });
				Loot.Add({ TEXT("mithrilOre"), 1 });
				Loot.Add({ TEXT("starSapphire"), 1 });
				Result.ResultNarrative = FString::Printf(
					TEXT("%s\n\n你压低呼吸绕过矿镐挥落的轨迹，趁他机械回臂的间隙一把将沉甸甸的矿袋拖入怀中！近距离袭来的刺耳晶石呓语令你一阵心悸眩晕，但袋中满载的矿石与灵魂已悉数到手。"),
					*CheckLine);
				Result.SummaryBadge = TEXT("判定成功 · 获得灵魂 ×450、铁矿 ×4、银矿 ×3、金矿 ×2、秘银矿 ×1、星蓝石 ×1 · SAN -12");
			}
			else
			{
				DrainSanityAmount = 32.f;
				Result.OutcomeType = EDungeonEventOutcomeType::TrapDebuff;
				Result.ResultNarrative = FString::Printf(
					TEXT("%s\n\n你的指尖刚碰到粗麻袋口，矿工那双嵌满蓝晶的眼眶猛地转了过来，喉间挤出一声刺穿耳膜的尖啸——「它在唱歌！」。你骇然松手踉跄后撤，脑中嗡鸣不止、心神剧震，只得空手退开。"),
					*CheckLine);
				Result.SummaryBadge = TEXT("判定失败 · SAN -32 · 一无所获");
			}
		}
		else if (ChoiceIndex == 1)
		{
			// Option 2: 【强行拔出他身上的晶石】 — Strength T4
			const auto Check = RollEventCheck(EDungeonCheckAttribute::Strength, SingingMinerPullStrBaseRatePct, Rng);
			const FString CheckLine = DungeonAttributeCheck::FormatResultLine(Check);
			if (Check.bSuccess)
			{
				const TArray<FString>& Scrolls = GetEnchantScrollPool();
				const int32 ScrollIdx = Scrolls.IsEmpty() ? 0 : Rng.RandRange(0, Scrolls.Num() - 1);
				const FString ChosenScroll = Scrolls.IsValidIndex(ScrollIdx) ? Scrolls[ScrollIdx] : TEXT("enchant_scroll_sharp");
				const FString ScrollName = FriendlyItemDisplayName(ChosenScroll);

				Result.OutcomeType = EDungeonEventOutcomeType::RewardEnhancementStone;
				Loot.Add({ ChosenScroll, 1 });
				Result.ResultNarrative = FString::Printf(
					TEXT("%s\n\n你强忍刺骨的晶鸣反噬，双手发力死死攥住他脖颈与眼眶边缘最深的那根主晶柱猛然连根拔出！幽蓝辉光骤然熄灭，老矿工浑身一颤短暂恢复清醒，沙哑地道谢并将怀中珍藏的一卷古旧卷轴郑重塞入你手中，随后缓缓倒向暗处……"),
					*CheckLine);
				Result.SummaryBadge = FString::Printf(TEXT("判定成功 · 矿工清醒赠礼：%s ×1"), *ScrollName);
			}
			else
			{
				bSingingMinerBossFight = true;
				Result.OutcomeType = EDungeonEventOutcomeType::TrapAmbush;
				CustomAmbushNarrative = FString::Printf(
					TEXT("%s\n\n晶柱根系早已与他的血肉神经融为一体！强行拉扯激起凄厉的晶鸣哀嚎，他眼眶与背脊的魔晶瞬间暴燃幽蓝强光，猛然反手抡起十字镐朝你扑杀而来——来路与出口铁闸门轰然落下！"),
					*CheckLine);
				CustomAmbushBadge = TEXT("判定失败 · 首领战：晶体侵蚀的矿工（封锁出入口）");
			}
		}
		else
		{
			// Option 3: 【凑近倾听他的歌声】 — Spirit T4
			const auto Check = RollEventCheck(EDungeonCheckAttribute::Spirit, SingingMinerListenSpiritBaseRatePct, Rng);
			const FString CheckLine = DungeonAttributeCheck::FormatResultLine(Check);
			if (Check.bSuccess)
			{
				DrainSanityAmount = SingingMinerListenSuccessSanityCost;
				Result.OutcomeType = EDungeonEventOutcomeType::RewardBlessing;
				BlessingBuffId = FName(TEXT("crystalDirgeCurse"));
				BlessingEffects.Add(TEXT("atkPercent"), SingingMinerDirgeAtkPct);
				BlessingEffects.Add(TEXT("matkPercent"), SingingMinerDirgeAtkPct);
				BlessingEffects.Add(TEXT("hpRegenMaxHpPercent"), SingingMinerDirgeHpDrainMaxHpPctPerSec);
				StatusDurationSec = GoddessBlessDurationSec;
				Result.ResultNarrative = FString::Printf(
					TEXT("%s\n\n你咬牙屏息贴近他低哑的呢喃，从杂乱刺耳的石晶颤音里竟捕捉到了一段摄人心魄的深渊共鸣！理智随之剧烈震荡，一股灼烈却不断噬咬生机的狂暴律动已灌入你的血脉。"),
					*CheckLine);
				Result.SummaryBadge = TEXT("判定成功 · SAN -20 · 获得「晶鸣狂歌」（物攻/魔攻+25%、每秒流失0.5%最大生命[不致死]，10 分钟）");
			}
			else
			{
				DrainSanityAmount = SingingMinerListenFailSanityCost;
				bSingingMinerBossFight = true;
				Result.OutcomeType = EDungeonEventOutcomeType::TrapAmbush;
				CustomAmbushNarrative = FString::Printf(
					TEXT("%s\n\n疯狂的晶石低语如尖针般刺入颅骨，你的意识几乎瞬间崩裂！矿工浑身晶簇随之暴涨共鸣，嘶吼着抡起十字镐向你发疯般冲锋——来路与出口铁闸门骤然封锁！"),
					*CheckLine);
				CustomAmbushBadge = TEXT("判定失败 · SAN -40 · 首领战：晶体侵蚀的矿工（封锁出入口）");
			}
		}
	}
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
	else if (bShoringWinch)
	{
		// Mine-Exclusive Event #12: Precarious Shoring Gantry & Rope Winch (shoringWinch) — 2026-12-12 Excel alignment (T3/T2 + wood x2).
		if (ChoiceIndex == 0)
		{
			const auto CheckRes = RollEventCheck(EDungeonCheckAttribute::Strength, ShoringWinchPullBaseRatePct, Rng);
			const FString CheckLine = DungeonAttributeCheck::FormatResultLine(CheckRes);
			if (CheckRes.bSuccess)
			{
				Result.OutcomeType = EDungeonEventOutcomeType::RewardEnhancementStone;
				Loot.Add({ TEXT("enhancement_stone"), ShoringWinchPullEnhancementStones });
				Loot.Add({ TEXT("magic_crystal_ore"), ShoringWinchPullMagicOre });
				Loot.Add({ FString(ColdSteelCurrency::Definition), ShoringWinchPullSouls });
				Result.ResultNarrative = FString::Printf(
					TEXT("%s\n\n你双臂发力死死咬住沉重的锻铁摇把，棘爪「咔咔」逐齿锁紧，高悬半空的铁皮重箱沿着绷紧的麻绳稳稳降落地面！你顺利撬开箱盖，将箱中封存的丰厚矿料与宝藏尽数收起。"),
					*CheckLine);
				Result.SummaryBadge = FString::Printf(
					TEXT("判定成功 · 获得强化石 ×%lld、魔晶矿 ×%lld、灵魂 ×%lld"),
					ShoringWinchPullEnhancementStones, ShoringWinchPullMagicOre, ShoringWinchPullSouls);
			}
			else
			{
				Result.OutcomeType = EDungeonEventOutcomeType::TrapAmbush;
				bDemolisherAmbush = true;
				AmbushCompanionTrueDamageRatio = ShoringWinchPullFailDmgRatio;
				CustomAmbushNarrative = FString::Printf(
					TEXT("%s\n\n「崩」的一声巨响！锈蚀的锻铁棘轮猛然滑齿，顶压的裂岩碎块顺着晃动的支护梁轰然砸落——飞坠的碎石重重砸中肩背，震天塌石巨响更惊动了深处徘徊的爆破专家与矿工循声扑杀而来！"),
					*CheckLine);
				CustomAmbushBadge = TEXT("判定失败 · 15% 真伤 · 伏击：爆破专家 ×2 + 矿工 ×1");
			}
		}
		else if (ChoiceIndex == 1)
		{
			const auto CheckRes = RollEventCheck(EDungeonCheckAttribute::Agility, ShoringWinchSlipBaseRatePct, Rng);
			const FString CheckLine = DungeonAttributeCheck::FormatResultLine(CheckRes);
			if (CheckRes.bSuccess)
			{
				Result.OutcomeType = EDungeonEventOutcomeType::RewardEnhancementStone;
				RevealMapDepth = ShoringWinchSlipRevealDepth;
				Loot.Add({ TEXT("enhancement_stone"), ShoringWinchSlipStones });
				Loot.Add({ FString(ColdSteelCurrency::Definition), ShoringWinchSlipSouls });
				Result.ResultNarrative = FString::Printf(
					TEXT("%s\n\n你放低重心，如灵猫般贴着断梁与落石缝隙滑入高悬重箱正下方的阴影，赶在危梁晃动前利落撤出。虽说抢出来的东西不多，但黄铜图筒里卷着一幅残破的矿区地图，足以辨明前方的矿道走向。"),
					*CheckLine);
				Result.SummaryBadge = FString::Printf(
					TEXT("判定成功 · 获得强化石 ×%lld、灵魂 ×%lld · 侦察前方 %d 层矿室"),
					ShoringWinchSlipStones, ShoringWinchSlipSouls, ShoringWinchSlipRevealDepth);
			}
			else
			{
				Result.OutcomeType = EDungeonEventOutcomeType::TrapTrueDamage;
				TrapTrueDamageRatio = ShoringWinchSlipFailDmgRatio;
				CustomTrapNarrative = FString::Printf(
					TEXT("%s\n\n撤身瞬间肩背剐动了斜撑木料，悬箱剧烈晃荡并震落一捧尖锐碎岩——好在闪避及时只受了些轻微擦伤，但也只得空手退回安全处。"),
					*CheckLine);
				CustomTrapBadge = TEXT("判定失败 · 10% 真伤");
			}
		}
		else
		{
			if (CountCarriedItem(Model, TEXT("wood"), false) < ShoringWinchWoodCost)
			{
				Result.bConsumed = false;
				Result.OutcomeType = EDungeonEventOutcomeType::None;
				Result.ResultNarrative = TEXT("你翻查了随身行囊，手头并没有足够的木材可以削作木楔稳固支护脚架。绞盘仍悬在原处，可备齐木材后再来处置。");
				Result.SummaryBadge = FString::Printf(TEXT("缺少随身木材（需 ×%lld）· 未消耗节点"), ShoringWinchWoodCost);
				return Result;
			}
			Offering = TEXT("wood");
			OfferingQuantity = ShoringWinchWoodCost;
			Result.OutcomeType = EDungeonEventOutcomeType::RewardEnhancementStone;
			RevealMapDepth = ShoringWinchSlipRevealDepth;
			Loot.Add({ TEXT("enhancement_stone"), ShoringWinchSlipStones });
			Loot.Add({ FString(ColdSteelCurrency::Definition), ShoringWinchSlipSouls });
			Result.ResultNarrative = TEXT("你将随身携带的木材削成硬木楔牢牢打入支护柱脚，塔架的吱呀声顿时平息。稳妥上前收拾起压在石座旁的物件——得到的东西不多，但图筒中收着一幅残破的矿区地图，正好能看清前方巷道的走向。");
			Result.SummaryBadge = FString::Printf(
				TEXT("消耗木材 ×%lld · 获得强化石 ×%lld、灵魂 ×%lld · 侦察前方 %d 层矿室"),
				ShoringWinchWoodCost, ShoringWinchSlipStones, ShoringWinchSlipSouls, ShoringWinchSlipRevealDepth);
		}
	}

// L8686-L8717
	if (bTreasureVault && Result.OutcomeType == EDungeonEventOutcomeType::RewardPotion && !LinkedVaultChest.IsValid())
	{
		SpawnTreasureVaultInteriorChestAuthority();
		if (!LinkedVaultChest.IsValid()) return NotSettled();
	}
	const float HealthBefore = Health->Health;
	if (LethalSacrificeMaxHpRatio > 0.f && Health && !Health->IsDead())
	{
		const float RawCost = FMath::Max(1.f, FMath::RoundToFloat(Health->MaxHealth * LethalSacrificeMaxHpRatio));
		Result.TrueDamageDealt = Health->ApplyTrueDamage(RawCost, this);
		Pawn->ForceNetUpdate();
	}

	if (Result.OutcomeType == EDungeonEventOutcomeType::RewardDemonPact && bSymbioticAltar)
	{
		const bool bDiedFromSacrifice = Health && Health->IsDead();
		if (bDiedFromSacrifice) BlessingBuffId = NAME_None;
		const int32 RoundedHp = FMath::RoundToInt(Result.TrueDamageDealt);
		const int32 RoundedSan = FMath::RoundToInt(SymbioticAltarPactSanityCost);
		if (bDiedFromSacrifice)
		{
			Result.ResultNarrative = TEXT("你竟真的将手按上了仍在滚烫搏动的血晶心核。祭坛暗红的血管如饥渴巨蟒般狂暴抽干了你的鲜血与理智——你的生命在契约成形之前便已彻底耗尽！");
			Result.SummaryBadge = FString::Printf(TEXT("血晶献祭致死 · 扣除 %d 生命 / SAN -%d"), RoundedHp, RoundedSan);
		}
		else
		{
			Result.ResultNarrative = TEXT("你按上仍在滚烫搏动的血晶心核。祭坛的暗红血管骤然猛缩，狠狠抽走你的鲜血与理智——下一瞬，冰冷狂暴的蓝晶脉动反灌入四肢百骸，狂躁战意在经脉间奔涌不止！");
			Result.SummaryBadge = FString::Printf(
				TEXT("血晶契约成立 · 扣除 %d 生命 / SAN -%d · 获得「血晶共生」（物攻/魔攻+20%%、暴击率+10%%、移速+10%%，10 分钟）"),
				RoundedHp, RoundedSan);
		}
	}

// L8753-L8825
	else if (Result.OutcomeType == EDungeonEventOutcomeType::TrapAmbush)
	{
		if (bSingingMinerBossFight)
		{
			SpawnSingingMinerBoss(Pawn);
			CombatObjective = TEXT("击败狂暴首领「晶体侵蚀的矿工」以开启来路与出口门禁");
		}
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
		else if (bMirrorPhantomBossFight)
		{
			SpawnMirrorPhantomBoss(Pawn);
			CombatObjective = TEXT("击败首领「镜中虚影」以开启来路与出口门禁");
		}
		else if (bSymbioticAltarBossAwaken)
		{
			MakeSpawnSpace(PropMesh);
			AwakenedHeart = SpawnSymbioticHeartBoss(Pawn);
			CombatObjective = TEXT("击败觉醒的隐藏首领「共生心脏」以开启来路与出口门禁");
		}
		else if (bLostResearcherTransformFight)
		{
			MakeSpawnSpace(LostResearcherCapsule);
			TransformedResearcher = SpawnFreshlyCorruptedResearcher(Pawn);
			CombatObjective = TEXT("击败异变的精英「刚被侵蚀的研究员」以开启来路与出口门禁");
		}
		else if (bDemonRefusalFight)
		{
			// 「拒绝契约」— statue forces a 2-miner encounter; gates seal until the room is cleared.
			SpawnDemonRefusalSquad(Pawn);
			CombatObjective = TEXT("击杀深渊契约驱使的 2 只矿工以开启来路与出口门禁");
		}
		else
		{
			SpawnAmbushSquad(Pawn, bEliteAmbush, bLightAmbush, bOreSpiderAmbush, bBruteAmbush, /*bBrokenBridgeSquad=*/false, bEerieMirrorHardAmbush, bResearcherAmbush, bDemolisherAmbush);
		}

		if (SpawnedAmbushMonsters.Num() == PreviousMonsterCount
			|| (bDemonRefusalFight && SpawnedAmbushMonsters.Num() - PreviousMonsterCount != DemonRefusalMinerCount)
			|| !SpawnedAmbushMonsters.Last().IsValid())
		{
			DiscardEncounter();
			return NotSettled();
		}
		if (AmbushCompanionTrueDamageRatio > 0.f)
		{
			const float RawDamage = FMath::Max(1.f, FMath::RoundToFloat(Health->MaxHealth * AmbushCompanionTrueDamageRatio));
			Result.TrueDamageDealt = Health->ApplyTrueDamage(RawDamage, this);
		}

// L8855-L8930
	if (!CommitEventProfile(true))
	{
		UE_LOG(LogTemp, Warning, TEXT("[DungeonRandomEvent] Profile commit rejected: %s in %s"), *EventId.ToString(), *RoomCode);
		if (Result.OutcomeType == EDungeonEventOutcomeType::TrapAmbush) DiscardEncounter();
		// Only undo this event's nonlethal loss. Do not rewind death, revival or a different pawn.
		if (Result.TrueDamageDealt > 0.f && Model->RuntimePawn() == Pawn && !Health->IsDead()
			&& FMath::IsNearlyEqual(Health->Health, HealthBefore - Result.TrueDamageDealt, 0.01f))
		{
			Health->Health = HealthBefore;
			Model->SyncRuntime();
			Pawn->ForceNetUpdate();
		}
		return NotSettled();
	}

	bConsumedOnServer = true;
	if (Result.OutcomeType == EDungeonEventOutcomeType::TrapAmbush) LockEncounter(CombatObjective);
	if (bClearPoison)
	{
		if (auto* Poison = Pawn->FindComponentByClass<UMaggotPoisonComponent>())
		{
			Poison->ClearPoison();
			Pawn->ForceNetUpdate();
		}
	}
	if (bTreasureVault)
	{
		const bool bBreached = Result.OutcomeType == EDungeonEventOutcomeType::RewardPotion;
		TreasureVaultWallState = bBreached ? 1 : 2;
		if (bBreached && LinkedVaultChest.IsValid()) LinkedVaultChest->UnlockVaultChestAuthority();
		MulticastPlayTreasureVaultWallFX(bBreached, ChoiceIndex != 1);
	}
	if (IsValid(AwakenedHeart))
	{
		bSymbioticAltarAwakened = true;
		RefreshSymbioticAltarVisuals();
		AwakenedHeart->TriggerAwakeningFromAltar(Pawn);
	}
	if (bLostResearcher) SetNetUpdateFrequency(2.f);
	if (IsValid(TransformedResearcher))
	{
		LostResearcherStage = 3;
		bLostResearcherWalking = false;
		RefreshLostResearcherVisuals();
		TransformedResearcher->TriggerHeadEruptionTransform(Pawn);
	}
	else if (bLostResearcher && !bLostResearcherTransformFight)
	{
		const FVector ResearcherPos = GetLostResearcherWorldLocation();
		LostResearcherStage = ChoiceIndex == 0 ? 1 : 2;
		bLostResearcherWalking = false;
		const FVector ToPlayer = (Pawn->GetActorLocation() - ResearcherPos).GetSafeNormal2D();
		if (ChoiceIndex == 0 && !ToPlayer.IsNearlyZero()) LostResearcherWorldYaw = ToPlayer.Rotation().Yaw;
		RefreshLostResearcherVisuals();
		if (ChoiceIndex == 1) MulticastPlayLostResearcherSlainFX(ResearcherPos + FVector(0.f, 0.f, 152.f));
	}
	if (bSingingMiner && (ChoiceIndex == 1 || bSingingMinerBossFight))
	{
		bSingingMinerDismissed = true;
		RefreshSingingMinerVisuals();
	}
	if (SpellbookMesh) SpellbookMesh->SetHiddenInGame(true);
	if (bRepairM4Bridge)
	{
		SyncM4BridgeRepairedState();
	}
	if (bShatterResonantTip)
	{
		bStalactiteShattered = true;
		RefreshResonantStalactiteVisuals();
	}
	if (bShatterEerieMirror)
	{
		bMirrorShattered = true;
		RefreshEerieMirrorVisuals(/*bJustShattered=*/true);
	}
