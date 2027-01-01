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
	Level = 11;
	Rank = EMonsterRank::Lord;
	MaxHealth = 7600.f;
	Health = 4800.f;
	PhysicalDefense = 72;
	MagicDefense = 64;
	CriticalResistance = 30;
	PhysicalAttack = 140.f;
	MagicAttack = 0.f;
	ExperienceReward = 900;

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
