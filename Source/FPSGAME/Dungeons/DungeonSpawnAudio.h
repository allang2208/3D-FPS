#pragma once

#include "CoreMinimal.h"

class UWorld;

/**
 * Centralized multiplayer-safe audio cues for Dungeon monster spawns and Dungeon iron portcullis gates.
 *
 * - Monster spawn cue: /Game/Audio/DungeonSpawn20261213/S_DungeonMonsterSpawn (stereo, distance-attenuated, FORCE_INLINE).
 * - Iron portcullis gate cue: /Game/WorldGeneration/TemperateHills/VillageDefenses/GateAudio/S_VillageIronGate
 *   (identical forged-iron open & close cue used by Town's AHighVillageGate).
 * - Zero audio loading/playback overhead on Dedicated Servers (NM_DedicatedServer).
 */
namespace DungeonSpawnAudio
{
	const TCHAR* MonsterSpawnAssetPath();
	const TCHAR* TownIronGateAssetPath();

	/** True when World is currently running an active dungeon (White Cliffs Quarry Cavern or Abandoned Facility). */
	bool IsDungeonWorld(const UWorld* World);

	/**
	 * Authoritative server/standalone broadcast triggered whenever monsters spawn inside a dungeon
	 * (theme rooms, transition-room events/ambushes, boss encounters, facility hall waves, dungeon summons).
	 * Built-in spatial + temporal deduplication prevents multi-monster waves from stacking overlapping copies.
	 */
	void BroadcastMonsterSpawn(UWorld* World, const FVector& WorldLocation, float DedupeCooldownSec = 0.85f);

	/** Local client playback invoked by AFPSGAMEPlayerController::ClientPlayDungeonMonsterSpawnSfx. */
	void PlayLocalMonsterSpawn(UWorld* World, const FVector& WorldLocation);

	/** Local client one-shot playback of Town's iron portcullis sound at a dungeon gate/shutter location. */
	void PlayLocalIronGateSound(UWorld* World, const FVector& WorldLocation);
}
