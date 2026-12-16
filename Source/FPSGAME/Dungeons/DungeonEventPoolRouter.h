#pragma once

#include "CoreMinimal.h"

/** Dungeon theme scope used by the Two-Pool Event Router (matches legacy RESTRICTED_EVENT_META.scope). */
enum class EDungeonEventScope : uint8
{
	UniversalOnly = 0,
	AbandonedMine = 1,
	Zombie = 2,
	Swamp = 3,
	Frozen = 4,
	HedgeMaze = 5
};

/** Single planned event slot returned by PlanRoomEvents(). */
struct FDungeonPlannedEvent
{
	FName EventId = NAME_None;
	bool bIsUniversal = true;
	const TCHAR* EditorLabel = TEXT("Event");
};

namespace DungeonEventPoolRouter
{
	/** Legacy UNIVERSAL_EVENT_CHANCE = 0.30 (30% Universal Pool, 70% Biome Exclusive Pool). */
	inline constexpr float UniversalPoolChance = 0.30f;

	/** Returns the global Universal Event Pool (available in every dungeon). */
	FPSGAME_API TArray<FName> GetUniversalPool();

	/** Returns the biome-exclusive event pool for the requested dungeon scope. */
	FPSGAME_API TArray<FName> GetExclusivePool(EDungeonEventScope Scope);

	/** Human-readable ASCII label used for editor actor naming & telemetry logs. */
	FPSGAME_API const TCHAR* GetEventEditorLabel(FName EventId);

	/**
	 * Deterministic two-pool planner for N transition rooms (e.g. M1..M8 in White Cliffs Quarry Cavern):
	 *  - Target expectation is exactly 30% Universal / 70% Biome Exclusive (e.g. 2-3 Universal + 5-6 Exclusive for N=8).
	 *  - Universal slots never duplicate within a single run (seeded Fisher-Yates draw).
	 *  - Exclusive slots cycle through seeded Fisher-Yates bags with anti-consecutive-repeat protection so every
	 *    implemented biome event appears reliably and scales cleanly to zero-repeat once 5+ biome events exist.
	 *  - Falls back gracefully to the Universal Pool whenever a scope's exclusive pool is empty.
	 */
	FPSGAME_API TArray<FDungeonPlannedEvent> PlanRoomEvents(
		EDungeonEventScope Scope,
		int32 RoomCount,
		int32 RunSeed);

	/** Single-node 30%/70% roll matching legacy rollEventType() for on-demand dynamic spawns. */
	FPSGAME_API FDungeonPlannedEvent RollSingleEvent(EDungeonEventScope Scope, FRandomStream& Rng);
}
