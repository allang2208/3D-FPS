// Source/FPSGAME/Dungeons/DungeonAttributeCheck.cpp
// Host SHA-256 (UTF-8, LF) 42dccac9f84be247325105fcaf357c0fc4619a1c948abc8e5f9b58ff712cd93e

// L331-332
	int64 BrokenDaggerCount = 0;
	int64 LostSpellbookCount = 0;

// L384-385
				if (E.EventId == FName(TEXT("lostSpellbook"))) ++LostSpellbookCount;
				if (E.EventId == FName(TEXT("brokenCrystalDagger"))) { ++BrokenDaggerCount; }

// L405
		&& LanternCodeCount >= 225 && ShoringWinchCount >= 225 && BrokenDaggerCount >= 225 && LostSpellbookCount >= 225

// L446-447
		bPoolOk ? TEXT("true") : TEXT("false"),
		NumSeeds, UnivPct, ExclPct, EerieMirrorCount, CartCount, LedgerCount, CrystalCount, DynamiteCount, ToxicGasCount, RationCacheCount, CanaryCageCount, SpiritShrineCount, KarstSpringCount, LanternCodeCount, ShoringWinchCount, BrokenDaggerCount, LostSpellbookCount, SingingMinerCount, ResonantStalactiteCount, StrangeCaveMushroomCount, SymbioticAltarCount, LostResearcherCount, TreasureVaultCount, UniversalDupRuns, ExclusiveDupRuns, LargeDupRuns, LargeFullPoolRuns, LargeMirrorRuns);
