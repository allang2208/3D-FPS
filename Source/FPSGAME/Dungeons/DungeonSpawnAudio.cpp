#include "DungeonSpawnAudio.h"
#include "../Audio/ColdSteelSpatialAudio.h"

#include "DungeonRoomSubsystem.h"
#include "DungeonRunSubsystem.h"
#include "MineCavernProgressionSubsystem.h"
#include "../FPSGAMEPlayerController.h"
#include "../Multiplayer/ColdSteelPlayerState.h"
#include "Engine/World.h"
#include "Kismet/GameplayStatics.h"
#include "Sound/SoundBase.h"
#include "Sound/SoundWave.h"

namespace DungeonSpawnAudio
{
namespace
{
constexpr TCHAR kMonsterSpawnPath[] = TEXT("/Game/Audio/DungeonSpawn20261213/S_DungeonMonsterSpawn.S_DungeonMonsterSpawn");
constexpr TCHAR kTownIronGatePath[] = TEXT("/Game/WorldGeneration/TemperateHills/VillageDefenses/GateAudio/S_VillageIronGate.S_VillageIronGate");
constexpr double kDedupeRadiusCm    = 2600.0;
constexpr double kLocalDedupeSec    = 0.30;

struct FRecentCue
{
	double TimeSec = 0.0;
	FVector Location = FVector::ZeroVector;
};

bool ShouldSkipDuplicate(TMap<TWeakObjectPtr<UWorld>, TArray<FRecentCue>>& HistoryMap, UWorld* World, const FVector& Loc, double CooldownSec)
{
	if (!World)
	{
		return true;
	}
	const double Now = World->GetTimeSeconds();
	for (auto It = HistoryMap.CreateIterator(); It; ++It)
	{
		if (!It.Key().IsValid())
		{
			It.RemoveCurrent();
		}
	}

	TArray<FRecentCue>& Entries = HistoryMap.FindOrAdd(World);
	const double PruneCutoff = Now - FMath::Max(CooldownSec, 3.0);
	Entries.RemoveAllSwap([PruneCutoff](const FRecentCue& E) { return E.TimeSec < PruneCutoff; });

	const double RadiusSq = FMath::Square(kDedupeRadiusCm);
	for (const FRecentCue& E : Entries)
	{
		if ((Now - E.TimeSec) < CooldownSec && FVector::DistSquared(E.Location, Loc) <= RadiusSq)
		{
			return true;
		}
	}

	Entries.Add({ Now, Loc });
	return false;
}

USoundWave* ResolveCachedSound(TWeakObjectPtr<USoundWave>& Cache, const TCHAR* AssetPath)
{
	if (USoundWave* Existing = Cache.Get())
	{
		return Existing;
	}
	if (USoundWave* Loaded = Cast<USoundWave>(StaticLoadObject(USoundWave::StaticClass(), nullptr, AssetPath)))
	{
		Cache = Loaded;
		return Loaded;
	}
	return nullptr;
}
} // namespace

const TCHAR* MonsterSpawnAssetPath()
{
	return kMonsterSpawnPath;
}

const TCHAR* TownIronGateAssetPath()
{
	return kTownIronGatePath;
}

bool IsDungeonWorld(const UWorld* World)
{
	if (!World)
	{
		return false;
	}
	if (const UMineCavernProgressionSubsystem* MineSub = UMineCavernProgressionSubsystem::Get(World))
	{
		if (MineSub->HasActiveMineDungeon())
		{
			return true;
		}
	}
	if (const UDungeonRunSubsystem* RunSub = UDungeonRunSubsystem::Get(World))
	{
		if (RunSub->IsRunActive())
		{
			return true;
		}
	}
	const FString LevelName = UGameplayStatics::GetCurrentLevelName(World, true);
	return LevelName == TEXT("L_QuarryCavern_Subject")
		|| LevelName.Contains(TEXT("Dungeon"))
		|| LevelName.Contains(TEXT("Facility"));
}

void BroadcastMonsterSpawn(UWorld* World, const FVector& WorldLocation, float DedupeCooldownSec)
{
	if (!World || !World->IsGameWorld() || World->GetNetMode() == NM_Client)
	{
		return;
	}

	static TMap<TWeakObjectPtr<UWorld>, TArray<FRecentCue>> ServerHistory;
	if (ShouldSkipDuplicate(ServerHistory, World, WorldLocation, static_cast<double>(FMath::Max(0.15f, DedupeCooldownSec))))
	{
		return;
	}

	const bool bRoomWorld = UDungeonRoomSubsystem::Supports(World);
	const FVector_NetQuantize QuantizedLoc(WorldLocation);
	for (FConstPlayerControllerIterator It = World->GetPlayerControllerIterator(); It; ++It)
	{
		if (AFPSGAMEPlayerController* PC = Cast<AFPSGAMEPlayerController>(It->Get()))
		{
			if (bRoomWorld)
			{
				const AColdSteelPlayerState* PS = PC->GetPlayerState<AColdSteelPlayerState>();
				if (!PS || !PS->bInDungeonRoom) continue;
			}
			PC->ClientPlayDungeonMonsterSpawnSfx(QuantizedLoc);
		}
	}
}

void PlayLocalMonsterSpawn(UWorld* World, const FVector& WorldLocation)
{
	if (!World || !World->IsGameWorld() || World->GetNetMode() == NM_DedicatedServer)
	{
		return;
	}

	static TMap<TWeakObjectPtr<UWorld>, TArray<FRecentCue>> ClientHistory;
	if (ShouldSkipDuplicate(ClientHistory, World, WorldLocation, kLocalDedupeSec))
	{
		return;
	}

	static TWeakObjectPtr<USoundWave> CachedSpawnWave;
	if (USoundWave* Wave = ResolveCachedSound(CachedSpawnWave, kMonsterSpawnPath))
	{
		ColdSteelSpatialAudio::PlayAtLocation(World, Wave, WorldLocation, EColdSteelAudioTier::SkillAndMagic, 1.0f, 1.0f);
	}
}

void PlayLocalIronGateSound(UWorld* World, const FVector& WorldLocation)
{
	if (!World || !World->IsGameWorld() || World->GetNetMode() == NM_DedicatedServer)
	{
		return;
	}

	static TWeakObjectPtr<USoundWave> CachedGateWave;
	if (USoundWave* Wave = ResolveCachedSound(CachedGateWave, kTownIronGatePath))
	{
		ColdSteelSpatialAudio::PlayAtLocation(World, Wave, WorldLocation, EColdSteelAudioTier::SkillAndMagic, 1.0f, 1.0f);
	}
}
} // namespace DungeonSpawnAudio
