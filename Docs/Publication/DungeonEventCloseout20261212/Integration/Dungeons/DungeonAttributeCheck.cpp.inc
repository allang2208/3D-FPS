// Source/FPSGAME/Dungeons/DungeonAttributeCheck.cpp | UTF-8 LF SHA-256: 80618a1ea7a436c5fee0b2555c7ef3bd4931de6cad579de6d7ae0f4acf7dd0dd

// L294-L448
FString UDungeonEventSystemTools::RunAttributeCheckAndPoolSelfTest()
{
	using namespace DungeonAttributeCheck;
	using namespace DungeonEventPoolRouter;

	// 1) Verify F-CHECK-RATE exponential soft-bounds & C1 continuity
	const double R_Neg20 = ApplySoftBounds(-20.0);
	const double R_20    = ApplySoftBounds(20.0);
	const double R_50    = ApplySoftBounds(50.0);
	const double R_80    = ApplySoftBounds(80.0);
	const double R_110   = ApplySoftBounds(110.0);
	const double R_300   = ApplySoftBounds(300.0);

	const bool bSoftBoundsOk =
		(R_Neg20 >= 10.0 && R_Neg20 < 12.0)   // new floor 10: 10 + 10*exp(-2) ~= 11.35
		&& FMath::IsNearlyEqual(R_20, 20.0, 1e-6)
		&& FMath::IsNearlyEqual(R_50, 50.0, 1e-6)
		&& FMath::IsNearlyEqual(R_80, 80.0, 1e-6)
		&& (R_110 > 94.5 && R_110 < 95.5)     // 99 - 19*exp(-2) ~= 95.08
		&& (R_300 <= 99.0 && R_300 > 98.99);

	// 2) Verify 1000-seed 8-room AbandonedMine two-pool distribution (expected ~30% Universal / ~70% Exclusive)
	constexpr int32 NumSeeds = 1000;
	constexpr int32 RoomsPerRun = 8;
	int64 TotalUniversal = 0;
	int64 TotalExclusive = 0;
	int64 CartCount = 0;
	int64 LedgerCount = 0;
	int64 CrystalCount = 0;
	int64 DynamiteCount = 0;
	int64 ToxicGasCount = 0;
	int64 RationCacheCount = 0;
	int64 CanaryCageCount = 0;
	int64 SpiritShrineCount = 0;
	int64 KarstSpringCount = 0;
	int64 LanternCodeCount = 0;
	int64 ShoringWinchCount = 0;
	int64 BrokenDaggerCount = 0;
	int64 LostSpellbookCount = 0;
	int64 SingingMinerCount = 0;
	int64 ResonantStalactiteCount = 0;
	int64 StrangeCaveMushroomCount = 0;
	int64 SymbioticAltarCount = 0;
	int64 LostResearcherCount = 0;
	int64 TreasureVaultCount = 0;
	int64 MimicCallerCount = 0;
	int64 EerieMirrorCount = 0;
	int32 UniversalDupRuns = 0;
	int32 ExclusiveDupRuns = 0;

	for (int32 s = 0; s < NumSeeds; ++s)
	{
		const int32 Seed = 48000 + s * 17;
		const TArray<FDungeonPlannedEvent> Plan = PlanRoomEvents(EDungeonEventScope::AbandonedMine, RoomsPerRun, Seed);
		TSet<FName> SeenUniversal;
		TSet<FName> SeenExclusive;
		bool bUnivDup = false;
		bool bExclDup = false;

		for (const FDungeonPlannedEvent& E : Plan)
		{
			if (E.bIsUniversal)
			{
				++TotalUniversal;
				if (SeenUniversal.Contains(E.EventId))
				{
					bUnivDup = true;
				}
				SeenUniversal.Add(E.EventId);
				if (E.EventId == FName(TEXT("eerieMirror"))) { ++EerieMirrorCount; }
			}
			else
			{
				++TotalExclusive;
				if (SeenExclusive.Contains(E.EventId))
				{
					bExclDup = true;
				}
				SeenExclusive.Add(E.EventId);
				if (E.EventId == FName(TEXT("abandonedOreCart"))) { ++CartCount; }
				if (E.EventId == FName(TEXT("foremanLedger"))) { ++LedgerCount; }
				if (E.EventId == FName(TEXT("exposedCrystalVein"))) { ++CrystalCount; }
				if (E.EventId == FName(TEXT("dynamiteMagazine"))) { ++DynamiteCount; }
				if (E.EventId == FName(TEXT("toxicGasVent"))) { ++ToxicGasCount; }
				if (E.EventId == FName(TEXT("minersRationCache"))) { ++RationCacheCount; }
				if (E.EventId == FName(TEXT("canaryCage"))) { ++CanaryCageCount; }
				if (E.EventId == FName(TEXT("mineSpiritShrine"))) { ++SpiritShrineCount; }
				if (E.EventId == FName(TEXT("karstMineralSpring"))) { ++KarstSpringCount; }
				if (E.EventId == FName(TEXT("lanternCode"))) { ++LanternCodeCount; }
				if (E.EventId == FName(TEXT("shoringWinch"))) { ++ShoringWinchCount; }
				if (E.EventId == FName(TEXT("lostSpellbook"))) ++LostSpellbookCount;
				if (E.EventId == FName(TEXT("brokenCrystalDagger"))) { ++BrokenDaggerCount; }
				if (E.EventId == FName(TEXT("singingMiner"))) { ++SingingMinerCount; }
				if (E.EventId == FName(TEXT("resonantStalactite"))) { ++ResonantStalactiteCount; }
				if (E.EventId == FName(TEXT("strangeCaveMushroom"))) { ++StrangeCaveMushroomCount; }
				if (E.EventId == FName(TEXT("symbioticAltar"))) { ++SymbioticAltarCount; }
				if (E.EventId == FName(TEXT("lostResearcher"))) { ++LostResearcherCount; }
				if (E.EventId == FName(TEXT("treasureVault"))) { ++TreasureVaultCount; }
				if (E.EventId == FName(TEXT("mimicCaller"))) { ++MimicCallerCount; }
			}
		}
		if (bUnivDup) { ++UniversalDupRuns; }
		if (bExclDup) { ++ExclusiveDupRuns; }
	}

	const double UnivPct = (100.0 * static_cast<double>(TotalUniversal)) / static_cast<double>(NumSeeds * RoomsPerRun);
	const double ExclPct = (100.0 * static_cast<double>(TotalExclusive)) / static_cast<double>(NumSeeds * RoomsPerRun);
	const bool bBalancedCounts =
		CartCount >= 225 && LedgerCount >= 225 && CrystalCount >= 225
		&& DynamiteCount >= 225 && ToxicGasCount >= 225 && RationCacheCount >= 225
		&& CanaryCageCount >= 225 && SpiritShrineCount >= 225 && KarstSpringCount >= 225
		&& LanternCodeCount >= 225 && ShoringWinchCount >= 225 && BrokenDaggerCount >= 225 && LostSpellbookCount >= 225
		&& SingingMinerCount >= 225 && ResonantStalactiteCount >= 225 && StrangeCaveMushroomCount >= 225
		&& SymbioticAltarCount >= 225 && LostResearcherCount >= 225 && TreasureVaultCount >= 225 && MimicCallerCount >= 225
		&& EerieMirrorCount >= 350;
	// 3) Verify 1000-seed full-pool 3-route zero-duplicate guarantee
	int32 LargeDupRuns = 0;
	int32 LargeFullPoolRuns = 0;
	int32 LargeMirrorRuns = 0;
	for (int32 s = 0; s < NumSeeds; ++s)
	{
		const int32 Seed = 90000 + s * 31;
		const TArray<FDungeonPlannedEvent> LargePlan = PlanRoomEvents(EDungeonEventScope::AbandonedMine, GetUniversalPool().Num() + GetExclusivePool(EDungeonEventScope::AbandonedMine).Num(), Seed);
		TSet<FName> Seen;
		bool bDup = false;
		bool bHasMirror = false;
		for (const FDungeonPlannedEvent& E : LargePlan)
		{
			if (E.EventId.IsNone()) continue;
			if (Seen.Contains(E.EventId)) bDup = true;
			Seen.Add(E.EventId);
			if (E.EventId == FName(TEXT("eerieMirror"))) bHasMirror = true;
		}
		if (bDup) ++LargeDupRuns;
		if (Seen.Num() == (GetUniversalPool().Num() + GetExclusivePool(EDungeonEventScope::AbandonedMine).Num())) ++LargeFullPoolRuns;
		if (bHasMirror) ++LargeMirrorRuns;
	}

	const bool bPoolOk =
		(UnivPct >= 27.0 && UnivPct <= 33.0)
		&& (ExclPct >= 67.0 && ExclPct <= 73.0)
		&& (UniversalDupRuns == 0)
		&& (ExclusiveDupRuns == 0)
		&& (LargeDupRuns == 0)
		&& (LargeFullPoolRuns == NumSeeds)
		&& (LargeMirrorRuns == NumSeeds)
		&& bBalancedCounts;

	return FString::Printf(
		TEXT("{\"soft_bounds_ok\":%s,\"rates\":{\"r_m20\":%.3f,\"r_20\":%.3f,\"r_50\":%.3f,\"r_80\":%.3f,\"r_110\":%.3f,\"r_300\":%.3f},\"pool_ok\":%s,\"seeds\":%d,\"univ_pct\":%.2f,\"excl_pct\":%.2f,\"eerie_mirror_total\":%lld,\"cart_total\":%lld,\"ledger_total\":%lld,\"crystal_total\":%lld,\"dynamite_total\":%lld,\"toxic_gas_total\":%lld,\"ration_cache_total\":%lld,\"canary_cage_total\":%lld,\"mine_spirit_shrine_total\":%lld,\"karst_spring_total\":%lld,\"lantern_code_total\":%lld,\"shoring_winch_total\":%lld,\"broken_crystal_dagger_total\":%lld,\"lost_spellbook_total\":%lld,\"singing_miner_total\":%lld,\"resonant_stalactite_total\":%lld,\"strange_cave_mushroom_total\":%lld,\"symbiotic_altar_total\":%lld,\"lost_researcher_total\":%lld,\"treasure_vault_total\":%lld,\"mimic_caller_total\":%lld,\"univ_dup_runs\":%d,\"excl_dup_runs\":%d,\"large_pool_dup_runs\":%d,\"large_full_pool_runs\":%d,\"large_pool_mirror_runs\":%d}"),
		bSoftBoundsOk ? TEXT("true") : TEXT("false"),
		R_Neg20, R_20, R_50, R_80, R_110, R_300,
		bPoolOk ? TEXT("true") : TEXT("false"),
		NumSeeds, UnivPct, ExclPct, EerieMirrorCount, CartCount, LedgerCount, CrystalCount, DynamiteCount, ToxicGasCount, RationCacheCount, CanaryCageCount, SpiritShrineCount, KarstSpringCount, LanternCodeCount, ShoringWinchCount, BrokenDaggerCount, LostSpellbookCount, SingingMinerCount, ResonantStalactiteCount, StrangeCaveMushroomCount, SymbioticAltarCount, LostResearcherCount, TreasureVaultCount, MimicCallerCount, UniversalDupRuns, ExclusiveDupRuns, LargeDupRuns, LargeFullPoolRuns, LargeMirrorRuns);
}

// L640-L652
	// 5-6: NPC Dialogue (Chapel Nun main page at 1080p & 720p PIE)
	auto RenderNpcCase = [&](const TCHAR* Name, int32 W, int32 H)
	{
		AActor* Owner = World->SpawnActor<AActor>();
		auto* Conv = NewObject<UChapelDialogueComponent>(Owner);
		Owner->AddInstanceComponent(Conv);
		Conv->RegisterComponent();
		TStrongObjectPtr<UColdSteelNpcDialogue> NpcDlg(NewObject<UColdSteelNpcDialogue>(World));
		NpcDlg->Initialize();
		NpcDlg->Configure(Conv, /*bInResumeFromExternalPanel=*/true);
		RenderCase(Name, NpcDlg.Get(), W, H);
		Owner->Destroy();
	};

// L1184-L1215
	if (bAllEventCards)
	{
		TArray<FName> Events = DungeonEventPoolRouter::GetUniversalPool();
		Events.Append(DungeonEventPoolRouter::GetExclusivePool(EDungeonEventScope::AbandonedMine));
		Events.AddUnique(TEXT("cursedBrokenBridge"));
		Events.AddUnique(TEXT("treasureVaultChest"));
		Events.AddUnique(TEXT("mimicCallerRemains"));
		// Reuse the isolated preview actor. Only change dialogue inputs, without spawning room props.
		for (const FName Id : Events)
		{
			if (Id == TEXT("supplyPile") || Id == TEXT("mimicCaller")) continue;
			SupplyNode->EventId = Id;
			SupplyNode->SetLocksExitGate(SupplyNode->IsHighRiskCrimsonEvent());
			const int32 NumChoices = SupplyNode->BuildChoices(nullptr).Num();
			auto RenderAt = [&](const FIntPoint Size)
			{
				TStrongObjectPtr<UColdSteelDungeonEventDialogue> Dlg(NewObject<UColdSteelDungeonEventDialogue>(World));
				Dlg->Initialize();
				Dlg->Configure(SupplyNode, [](int32) {}, [] {});
				const FString Name = FString::Printf(TEXT("%s_%dx%d"), *Id.ToString(), Size.X, Size.Y);
				RenderWidgetCase(*Name, Dlg.Get(), Size.X, Size.Y, NumChoices);
			};
			RenderAt({1280, 720});
			RenderAt({1920, 1080});
			if (Id == TEXT("shoringWinch"))
			{
				// Four choices, long prose and a missing prerequisite at the narrow-window breakpoint.
				RenderAt({640, 420});
				RenderAt({480, 320});
			}
		}
	}
