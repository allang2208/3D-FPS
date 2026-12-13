// Source/FPSGAME/Dungeons/DungeonEventPoolRouter.cpp | UTF-8 LF SHA-256: a67b4ea2387b3e8b9997482de34587370e86cc2ca36eb901431c8e086a8f9d96

// L68-L131
TArray<FName> GetExclusivePool(EDungeonEventScope Scope)
{
	switch (Scope)
	{
	case EDungeonEventScope::AbandonedMine:
		return {
			FName(TEXT("abandonedOreCart")),
			FName(TEXT("foremanLedger")),
			FName(TEXT("exposedCrystalVein")),
			FName(TEXT("dynamiteMagazine")),
			FName(TEXT("toxicGasVent")),
			FName(TEXT("minersRationCache")),
			FName(TEXT("canaryCage")),
			FName(TEXT("mineSpiritShrine")),
			FName(TEXT("karstMineralSpring")),
			FName(TEXT("lanternCode")),
			FName(TEXT("shoringWinch")),
			FName(TEXT("brokenCrystalDagger")),
			FName(TEXT("lostSpellbook")),
			FName(TEXT("singingMiner")),
			FName(TEXT("resonantStalactite")),
			FName(TEXT("strangeCaveMushroom")),
			FName(TEXT("symbioticAltar")),
			FName(TEXT("lostResearcher")),
			FName(TEXT("treasureVault")),
			FName(TEXT("mimicCaller"))
		};
	default:
		return {};
	}
}

const TCHAR* GetEventEditorLabel(FName EventId)
{
	if (EventId == FName(TEXT("supplyPile")))       return TEXT("SupplyPile");
	if (EventId == FName(TEXT("mysteriousChest")))  return TEXT("MysteryChest");
	if (EventId == FName(TEXT("goddessStatue")))    return TEXT("GoddessStatue");
	if (EventId == FName(TEXT("demonStatue")))      return TEXT("DemonStatue");
	if (EventId == FName(TEXT("eerieMirror")))      return TEXT("EerieMirror");
	if (EventId == FName(TEXT("abandonedOreCart")))    return TEXT("AbandonedOreCart");
	if (EventId == FName(TEXT("foremanLedger")))       return TEXT("ForemanLedger");
	if (EventId == FName(TEXT("exposedCrystalVein")))  return TEXT("ExposedCrystalVein");
	if (EventId == FName(TEXT("dynamiteMagazine")))    return TEXT("DynamiteMagazine");
	if (EventId == FName(TEXT("toxicGasVent")))        return TEXT("ToxicGasVent");
	if (EventId == FName(TEXT("minersRationCache")))   return TEXT("MinersRationCache");
	if (EventId == FName(TEXT("canaryCage")))          return TEXT("CanaryCage");
	if (EventId == FName(TEXT("mineSpiritShrine")))    return TEXT("MineSpiritShrine");
	if (EventId == FName(TEXT("karstMineralSpring")))  return TEXT("KarstMineralSpring");
	if (EventId == FName(TEXT("lanternCode")))         return TEXT("LanternCode");
	if (EventId == FName(TEXT("shoringWinch")))        return TEXT("ShoringWinch");
	if (EventId == FName(TEXT("lostSpellbook"))) return TEXT("LostSpellbook");
	if (EventId == FName(TEXT("brokenCrystalDagger"))) return TEXT("BrokenCrystalDagger");
	if (EventId == FName(TEXT("singingMiner")))        return TEXT("SingingMiner");
	if (EventId == FName(TEXT("cursedBrokenBridge")))  return TEXT("CursedBrokenBridge");
	if (EventId == FName(TEXT("resonantStalactite")))   return TEXT("ResonantStalactite");
	if (EventId == FName(TEXT("strangeCaveMushroom")))  return TEXT("StrangeCaveMushroom");
	if (EventId == FName(TEXT("symbioticAltar")))       return TEXT("SymbioticAltar");
	if (EventId == FName(TEXT("lostResearcher")))       return TEXT("LostResearcher");
	if (EventId == FName(TEXT("treasureVault")))        return TEXT("TreasureVault");
	if (EventId == FName(TEXT("treasureVaultChest")))   return TEXT("TreasureVaultChest");
	if (EventId == FName(TEXT("mimicCaller")))          return TEXT("MimicCaller");
	if (EventId == FName(TEXT("mimicCallerRemains")))   return TEXT("MimicCallerRemains");
	return TEXT("Event");
}
