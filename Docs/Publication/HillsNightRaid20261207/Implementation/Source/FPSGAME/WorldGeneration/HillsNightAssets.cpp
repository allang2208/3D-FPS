#include "HillsNightRaidSubsystem.h"
#include "HillsRaidRoster.h"
#include "HillsNightPortal.h"
#include "../Dungeons/DungeonMonsterRenderPreparation.h"
#include "../Monsters/NurseZombie.h"
#include "../Monsters/UnknownHumanoid.h"
#include "../Development/DevelopmentSpawnComponent.h"
#include "../Monsters/MonsterCoreStats.h"
#include "../Monsters/HumanoidKnockdownComponent.h"
#include "../Monsters/MonsterCombatComponent.h"
#include "Animation/AnimSequence.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/AssetManager.h"
#include "Engine/NetDriver.h"
#include "Engine/PackageMapClient.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StreamableManager.h"
#include "Engine/World.h"

namespace HillsRaidAssets
{
void Paths(TArray<FSoftObjectPath>& Out)
{
    AHillsNightPortal::AddAssetPaths(Out);
    for (int32 Index = 0; Index < int32(EHillsRaidKind::Count); ++Index)
    {
        const auto Path = HillsRaidRoster::ClassPath(static_cast<EHillsRaidKind>(Index));
        if (Path.IsValid()) Out.AddUnique(Path);
    }
    // FatZombie's native CDO and BeginPlay use these hard references. Include
    // them in the shared request, before accessing defaults or spawning a wave.
    Out.Emplace(TEXT("/Game/Monsters/FatZombieMeshy/SK_FatZombie_Meshy.SK_FatZombie_Meshy"));
    for(const TCHAR* Clip:{TEXT("Idle"),TEXT("Walk"),TEXT("Attack"),TEXT("Death"),TEXT("Stagger")})
        Out.Emplace(FString::Printf(TEXT("/Game/Monsters/FatZombieMeshy/Animations/A_FatZombie_%s.A_FatZombie_%s"),Clip,Clip));
    Out.Emplace(TEXT("/Game/Monsters/AI/BP_MonsterAIController.BP_MonsterAIController_C"));
    Out.Emplace(TEXT("/Game/Monsters/Mutant3Meshy/Animations/A_Mutant3_Stagger.A_Mutant3_Stagger"));
    Out.Emplace(TEXT("/Game/Monsters/HundredEyedSlag/RagdollGroundV17/PA_HundredEyedSlag_Ground_V17.PA_HundredEyedSlag_Ground_V17"));
    // These component defaults are runtime soft loads, not dependencies of the
    // monster Blueprint. Include the same manifests used by BeginPlay so both
    // first spawn and an existing-wave join avoid synchronous animation loads.
    for(const TCHAR* Role:{TEXT("Nurse"),TEXT("FatZombie"),TEXT("Mutant3"),TEXT("Witch")})
    {
        Out.Append(UHumanoidKnockdownComponent::DefaultAnimationPaths(Role));
        Out.Add(UMonsterCombatComponent::DefaultStunAnimationPath(Role));
    }
}
}

void UHillsNightRaidSubsystem::OnWorldBeginPlay(UWorld& InWorld)
{
    Super::OnWorldBeginPlay(InWorld);
    if(!bEnabled && InWorld.GetNetMode()!=NM_Client)return;
    // LoadMap attaches the listen/pending driver before world BeginPlay and
    // before its first actor replication tick. Both endpoints must opt in: the
    // server exports MustBeMapped GUIDs, the client queues those actor bunches
    // while packages load. This closes the existing-wave late-join race.
    if(auto* Driver=InWorld.GetNetDriver();Driver&&Driver->GuidCache.IsValid())
    {
        PreparedNetCache=Driver->GuidCache;PreviousNetLoadMode=uint8(Driver->GuidCache->AsyncLoadMode);
        Driver->GuidCache->SetAsyncLoadMode(FNetGUIDCache::EAsyncLoadMode::ForceEnable);
        UE_LOG(LogTemp,Display,TEXT("HILLS_RAID async network loading enabled mode=%d"),int32(InWorld.GetNetMode()));
    }
    if(bEnabled)PrepareAssets();
}

bool UHillsNightRaidSubsystem::PrepareClientAdmission()
{
    // Only a raid-enabled authority sends an owner gate. Its policy also applies
    // to a joining machine whose local Game.ini disables single-player raids.
    if(!bEnabled)
    {
        bEnabled=true;
        PrepareAssets();
    }
    return bAssetsReady;
}

void UHillsNightRaidSubsystem::RecordAssetFailure(const FString& Asset)
{
    ++AssetLoadFailures;
    Preload.Reset();
    bAssetPreparationFailed=AssetLoadFailures>=3;
    UE_LOG(LogTemp,Error,TEXT("HILLS_RAID resource preparation failed asset=%s attempt=%d"),*Asset,AssetLoadFailures);
}

void UHillsNightRaidSubsystem::RetryAssetPreparation()
{
    if(!bAssetPreparationFailed)return;
    AssetLoadFailures=0;
    bAssetPreparationFailed=false;
    NextAssetAttempt=0.;
    PrepareAssets();
}

void UHillsNightRaidSubsystem::ReleaseNetworkLoadingPolicy()
{
    // Do not change the process-wide CVar or overwrite a later owner's policy.
    if(auto Cache=PreparedNetCache.Pin();Cache&&Cache->AsyncLoadMode==FNetGUIDCache::EAsyncLoadMode::ForceEnable)
        Cache->SetAsyncLoadMode(FNetGUIDCache::EAsyncLoadMode(PreviousNetLoadMode));
    PreparedNetCache.Reset();
}

void UHillsNightRaidSubsystem::PrioritizeArrivalAssets()
{
    if(bEnabled)PrepareAssets(true);
}

void UHillsNightRaidSubsystem::PrepareAssets(bool bPrioritize)
{
    if(bAssetsReady||bAssetPreparationFailed)return;
    if(Preload && Preload->WasCanceled())
    {
        RecordAssetFailure(TEXT("canceled request"));
        return;
    }
    if(Preload)
    {
        // Package completion is not skeletal compilation completion.
        // Poll the existing request; never flush async work or reload it per tick.
        if(bPrioritize)
        {
            if(!Preload->HasLoadCompleted() && Preload->GetPriority()<FStreamableManager::AsyncLoadHighPriority)
                Preload->SetPriority(FStreamableManager::AsyncLoadHighPriority);
        }
        else if(Preload->HasLoadCompleted())AssetsReady();
        return;
    }
    const double Now=GetWorld()->GetTimeSeconds();if(Now<NextAssetAttempt)return;
    NextAssetAttempt=Now+30.;Preload.Reset();
    TArray<FSoftObjectPath> Requested;HillsRaidAssets::Paths(Requested);
    // Tick owns completion, including late mesh compilation. A second completion
    // delegate could otherwise count the same failed request twice.
    Preload=UAssetManager::GetStreamableManager().RequestAsyncLoad(Requested,FStreamableDelegate(),
        bPrioritize?FStreamableManager::AsyncLoadHighPriority:FStreamableManager::DefaultAsyncLoadPriority);
    if(!Preload)RecordAssetFailure(TEXT("no streamable request"));
}

void UHillsNightRaidSubsystem::AssetsReady()
{
    if(bAssetsReady||bAssetPreparationFailed)return;
    TArray<FSoftObjectPath> Requested;HillsRaidAssets::Paths(Requested);
    for(const auto& Path:Requested)if(!Path.ResolveObject()){RecordAssetFailure(Path.ToString());return;}
    TArray<TSubclassOf<ACharacter>> ReadyClasses;
    TArray<EHillsRaidKind> ReadyNormals;
    TArray<EHillsRaidKind> ReadyElites;
    TArray<EHillsRaidKind> ReadyLords;
    ReadyClasses.Reserve(int32(EHillsRaidKind::Count));
    for (int32 Index = 0; Index < int32(EHillsRaidKind::Count); ++Index)
    {
        const auto Kind = static_cast<EHillsRaidKind>(Index);
        const auto Path = HillsRaidRoster::ClassPath(Kind);
        UClass* Type = Cast<UClass>(Path.ResolveObject());
        if (!Type || !Type->IsChildOf(ACharacter::StaticClass()) || Type->HasAnyClassFlags(CLASS_Abstract))
        {
            RecordAssetFailure(HillsRaidRoster::SaveName(Kind).ToString());
            return;
        }
        const auto* Defaults = Type->GetDefaultObject<ACharacter>();
        FMonsterCoreStats Stats;
        if (const auto* Unknown = Cast<AUnknownHumanoid>(Defaults))
        {
            // The four roles share one native class. A configured loadout supplies
            // its body and gear asynchronously; its CDO has no single body mesh.
            const auto* Entry = HillsRaidRoster::CatalogEntry(Kind);
            if (!Entry || Entry->WeaponGroup.IsNone() || Entry->SpawnLevel<=0)
            {
                RecordAssetFailure(HillsRaidRoster::SaveName(Kind).ToString());
                return;
            }
            // Only the invariant rank is needed here. Defense and level belong
            // to the configured instance and are not taken from this CDO.
            Unknown->CoreStats(Stats);
        }
        else
        {
            const USkeletalMesh* Mesh = FDungeonMonsterRenderPreparation::BodyMesh(Defaults);
            const auto* Nurse = Cast<ANurseZombie>(Defaults);
            if (!Mesh || (Nurse && (!Nurse->IdleClip || !Nurse->WalkClip || !Nurse->AttackClip)) ||
                !MonsterCoreStats::Get(Defaults, Stats))
            {
                RecordAssetFailure(Type->GetPathName());
                return;
            }
            if (Mesh->IsCompiling()) return;
        }
        if (Stats.Rank == EMonsterRank::Normal) ReadyNormals.Add(Kind);
        else if (Stats.Rank == EMonsterRank::Elite) ReadyElites.Add(Kind);
        else if (Stats.Rank == EMonsterRank::Lord) ReadyLords.Add(Kind);
        ReadyClasses.Add(Type);
    }
    if (ReadyNormals.IsEmpty())
    {
        RecordAssetFailure(TEXT("outdoor raid roster has no normal-ranked combatants"));
        return;
    }
    if (ReadyElites.IsEmpty())
    {
        RecordAssetFailure(TEXT("outdoor raid roster has no elite-ranked combatants"));
        return;
    }
    if (ReadyLords.IsEmpty())
    {
        RecordAssetFailure(TEXT("outdoor raid roster has no lord-ranked combatants"));
        return;
    }
    MonsterClasses = MoveTemp(ReadyClasses);
    NormalPool = MoveTemp(ReadyNormals);
    ElitePool = MoveTemp(ReadyElites);
    LordPool = MoveTemp(ReadyLords);
    bAssetsReady=true;
    // Prewarm optional combat effects after admission. Their load/fallback does not gate entry.
    TArray<FSoftObjectPath> EffectPaths;
    EffectPaths.Emplace(TEXT("/Game/Monsters/IncineratorBossM66/NetworkAudioV19/NS_M66HistorySoot.NS_M66HistorySoot"));
    for (const TCHAR* Name : {TEXT("M_ForemanRallyWave"), TEXT("M_ForemanInspireFootRing"),
        TEXT("M_ForemanSummonFissure"), TEXT("M_ForemanSummonBlackSmoke")})
        EffectPaths.Emplace(FString::Printf(TEXT("/Game/Monsters/ForemanZombie/VFX/%s.%s"),Name,Name));
    LordEffectPreload=UAssetManager::GetStreamableManager().RequestAsyncLoad(EffectPaths);
    // Retain the successful handle for the entire hills session, not just until
    // entry. GC must not turn a later sunset into another cold network load.
    const FString EliteNames=FString::JoinBy(ElitePool,TEXT(","),
        [](EHillsRaidKind Kind){return HillsRaidRoster::SaveName(Kind).ToString();});
    const FString NormalNames=FString::JoinBy(NormalPool,TEXT(","),
        [](EHillsRaidKind Kind){return HillsRaidRoster::SaveName(Kind).ToString();});
    const FString LordNames=FString::JoinBy(LordPool,TEXT(","),
        [](EHillsRaidKind Kind){return HillsRaidRoster::SaveName(Kind).ToString();});
    UE_LOG(LogTemp,Display,TEXT("HILLS_RAID resources ready mode=%d species=%d normals=%d normal_pool=%s elites=%d elite_pool=%s lords=%d lord_pool=%s"),
        int32(GetWorld()->GetNetMode()),MonsterClasses.Num(),NormalPool.Num(),*NormalNames,ElitePool.Num(),*EliteNames,LordPool.Num(),*LordNames);
}
