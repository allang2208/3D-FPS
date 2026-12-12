// Source/FPSGAME/Dungeons/DungeonEventPoolRouter.cpp
// Host SHA-256 (UTF-8, LF) a67b4ea2387b3e8b9997482de34587370e86cc2ca36eb901431c8e086a8f9d96

// L85-86
			FName(TEXT("brokenCrystalDagger")),
			FName(TEXT("lostSpellbook")),

// L118-119
	if (EventId == FName(TEXT("lostSpellbook"))) return TEXT("LostSpellbook");
	if (EventId == FName(TEXT("brokenCrystalDagger"))) return TEXT("BrokenCrystalDagger");
