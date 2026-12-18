#include "EyelessWatcherMonster.h"

namespace
{
constexpr TCHAR EyelessWatcherMeshPath[]       = TEXT("/Game/Monsters/ChainWatcher/Eyeless/SK_EyelessWatcher.SK_EyelessWatcher");
constexpr TCHAR EyelessWatcherCorpseMeshPath[] = TEXT("/Game/Monsters/ChainWatcher/Eyeless/CorpseFollow/SK_EyelessWatcher_CorpseFollow.SK_EyelessWatcher_CorpseFollow");
}

AEyelessWatcherMonster::AEyelessWatcherMonster(const FObjectInitializer& ObjectInitializer)
	: Super(ObjectInitializer)
{
	DisplayName = FText::FromString(TEXT("无眼观者"));
	Level = 8;
	Rank = EMonsterRank::Lord;
	MaxHealth = 2000.f;
	Health = 2000.f;
	ExperienceReward = 580;

	// Eyeless variant strictly disables Attack 2 (Eyeball Void Laser) & has no eyeball to drop
	bCanUseEyeLaser = false;
	bDropsHorrificEyeballOnDeath = false;

	Tags.AddUnique(TEXT("EyelessWatcher"));
}

const TCHAR* AEyelessWatcherMonster::GetBodyMeshPath() const
{
	return EyelessWatcherMeshPath;
}

const TCHAR* AEyelessWatcherMonster::GetCorpseMeshPath() const
{
	return EyelessWatcherCorpseMeshPath;
}

void AEyelessWatcherMonster::GatherAssetPaths(TArray<FSoftObjectPath>& Out, bool bIncludeVisuals)
{
	AChainWatcherMonster::GatherAssetPaths(Out, bIncludeVisuals);
	Out.AddUnique(FSoftObjectPath(EyelessWatcherMeshPath));
	if (bIncludeVisuals)
	{
		Out.AddUnique(FSoftObjectPath(EyelessWatcherCorpseMeshPath));
	}
}
