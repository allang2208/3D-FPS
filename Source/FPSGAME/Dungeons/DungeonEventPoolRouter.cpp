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

void DrawFromShuffleBag(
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

	TArray<FName> Bag;
	FName LastPicked = NAME_None;

	for (int32 k = 0; k < Count; ++k)
	{
		if (Bag.Num() == 0)
		{
			Bag = Pool;
			ShuffleNames(Bag, Rng);
			// Prevent back-to-back repeat across bag refill when pool has >= 2 distinct events
			if (Bag.Num() >= 2 && Bag[0] == LastPicked)
			{
				Bag.Swap(0, Bag.Num() - 1);
			}
		}

		const FName Pick = Bag[0];
		Bag.RemoveAt(0);
		LastPicked = Pick;

		FDungeonPlannedEvent Planned;
		Planned.EventId = Pick;
		Planned.bIsUniversal = bIsUniversal;
		Planned.EditorLabel = GetEventEditorLabel(Pick);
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
		FName(TEXT("demonStatue"))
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
		DrawFromShuffleBag(UniversalPool, RoomCount, /*bIsUniversal=*/true, Rng, Result);
		return Result;
	}

	// Exact stochastic rounding of RoomCount * 0.30 -> expectation == 30.0% Universal / 70.0% Exclusive across seeds!
	// For RoomCount=8: 2.4 -> 60% of seeds draw 2 Universal + 6 Exclusive; 40% draw 3 Universal + 5 Exclusive.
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
	const int32 ExclusiveCount = RoomCount - UniversalCount;

	DrawFromShuffleBag(UniversalPool, UniversalCount, /*bIsUniversal=*/true, Rng, Result);
	DrawFromShuffleBag(ExclusivePool, ExclusiveCount, /*bIsUniversal=*/false, Rng, Result);

	// Interleave Universal and Exclusive rooms across M1..M8 deterministically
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
