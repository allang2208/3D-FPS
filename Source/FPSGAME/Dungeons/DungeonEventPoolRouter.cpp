#include "DungeonEventPoolRouter.h"

namespace DungeonEventPoolRouter
{
namespace
{
void ShuffleNames(TArray<FName>& Items, FRandomStream& Rng)
{
	for (int32 i = Items.Num() - 1; i > 0; --i)
	{
		const int32 j = Rng.RandRange(0, i);
		if (i != j)
		{
			Items.Swap(i, j);
		}
	}
}

void ShufflePlanned(TArray<FDungeonPlannedEvent>& Items, FRandomStream& Rng)
{
	for (int32 i = Items.Num() - 1; i > 0; --i)
	{
		const int32 j = Rng.RandRange(0, i);
		if (i != j)
		{
			Items.Swap(i, j);
		}
	}
}

void DrawUniqueWithoutReplacement(
	const TArray<FName>& Pool,
	int32 Count,
	bool bIsUniversal,
	FRandomStream& Rng,
	TArray<FDungeonPlannedEvent>& OutEvents)
{
	if (Pool.Num() == 0 || Count <= 0)
	{
		return;
	}

	TArray<FName> Bag = Pool;
	ShuffleNames(Bag, Rng);
	const int32 Take = FMath::Min(Count, Bag.Num());
	for (int32 k = 0; k < Take; ++k)
	{
		FDungeonPlannedEvent Planned;
		Planned.EventId = Bag[k];
		Planned.bIsUniversal = bIsUniversal;
		Planned.EditorLabel = GetEventEditorLabel(Bag[k]);
		OutEvents.Add(Planned);
	}
}
}

TArray<FName> GetUniversalPool()
{
	return {
		FName(TEXT("supplyPile")),
		FName(TEXT("mysteriousChest")),
		FName(TEXT("goddessStatue")),
		FName(TEXT("demonStatue")),
		FName(TEXT("eerieMirror"))
	};
}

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
			FName(TEXT("lanternCode"))
		};
	case EDungeonEventScope::HedgeMaze:
		return {
			FName(TEXT("hiddenPassage")),
			FName(TEXT("wanderingWatcher")),
			FName(TEXT("eerieGlowDeadTree")),
			FName(TEXT("ghostRose"))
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
	if (EventId == FName(TEXT("hiddenPassage")))         return TEXT("HiddenPassage");
	if (EventId == FName(TEXT("pseudoOmniscienceBook"))) return TEXT("PseudoOmniscienceBook");
	if (EventId == FName(TEXT("wanderingWatcher")))      return TEXT("WanderingWatcher");
	if (EventId == FName(TEXT("eerieGlowDeadTree")))     return TEXT("EerieGlowDeadTree");
	if (EventId == FName(TEXT("ghostRose")))             return TEXT("GhostRose");
	return TEXT("Event");
}

TArray<FDungeonPlannedEvent> PlanRoomEvents(EDungeonEventScope Scope, int32 RoomCount, int32 RunSeed)
{
	TArray<FDungeonPlannedEvent> Result;
	if (RoomCount <= 0)
	{
		return Result;
	}

	FRandomStream Rng(RunSeed ^ 0x51A7E2D3);
	const TArray<FName> UniversalPool = GetUniversalPool();
	const TArray<FName> ExclusivePool = GetExclusivePool(Scope);

	if (ExclusivePool.Num() == 0)
	{
		DrawUniqueWithoutReplacement(UniversalPool, RoomCount, /*bIsUniversal=*/true, Rng, Result);
		while (Result.Num() < RoomCount)
		{
			FDungeonPlannedEvent Empty;
			Empty.EventId = NAME_None;
			Empty.bIsUniversal = false;
			Empty.EditorLabel = TEXT("None");
			Result.Add(Empty);
		}
		ShufflePlanned(Result, Rng);
		return Result;
	}

	// Exact stochastic rounding of RoomCount * 0.30 -> expectation == 30.0% Universal / 70.0% Exclusive for small runs,
	// STRICTLY capped to unique pool sizes so a single dungeon run NEVER generates duplicate random events!
	const float ExactUniversal = static_cast<float>(RoomCount) * UniversalPoolChance;
	int32 UniversalCount = FMath::FloorToInt(ExactUniversal);
	const float Frac = ExactUniversal - static_cast<float>(UniversalCount);
	if (Rng.FRand() < Frac)
	{
		++UniversalCount;
	}
	if (RoomCount >= 2)
	{
		UniversalCount = FMath::Clamp(UniversalCount, 1, RoomCount - 1);
	}

	// Hard zero-duplicate caps: never draw more than pool size from either pool; spill deficit into the other pool's unused events.
	UniversalCount = FMath::Min(UniversalCount, UniversalPool.Num());
	int32 ExclusiveCount = FMath::Min(RoomCount - UniversalCount, ExclusivePool.Num());
	if (UniversalCount + ExclusiveCount < RoomCount && UniversalCount < UniversalPool.Num())
	{
		UniversalCount = FMath::Min(UniversalPool.Num(), RoomCount - ExclusiveCount);
	}

	DrawUniqueWithoutReplacement(UniversalPool, UniversalCount, /*bIsUniversal=*/true, Rng, Result);
	DrawUniqueWithoutReplacement(ExclusivePool, ExclusiveCount, /*bIsUniversal=*/false, Rng, Result);

	// If RoomCount exceeds total distinct events across both pools, leave overflow rooms cleanly empty (EventId=NAME_None)
	// rather than introducing duplicate events into the same dungeon run!
	while (Result.Num() < RoomCount)
	{
		FDungeonPlannedEvent Empty;
		Empty.EventId = NAME_None;
		Empty.bIsUniversal = false;
		Empty.EditorLabel = TEXT("None");
		Result.Add(Empty);
	}

	// Interleave Universal, Exclusive, and any empty overflow rooms deterministically
	ShufflePlanned(Result, Rng);
	return Result;
}

FDungeonPlannedEvent RollSingleEvent(EDungeonEventScope Scope, FRandomStream& Rng)
{
	const TArray<FName> UniversalPool = GetUniversalPool();
	const TArray<FName> ExclusivePool = GetExclusivePool(Scope);

	const bool bUseUniversal = (ExclusivePool.Num() == 0) || (Rng.FRand() < UniversalPoolChance);
	const TArray<FName>& ChosenPool = bUseUniversal ? UniversalPool : ExclusivePool;

	FDungeonPlannedEvent Out;
	Out.bIsUniversal = bUseUniversal;
	if (ChosenPool.Num() > 0)
	{
		Out.EventId = ChosenPool[Rng.RandRange(0, ChosenPool.Num() - 1)];
		Out.EditorLabel = GetEventEditorLabel(Out.EventId);
	}
	return Out;
}
}
