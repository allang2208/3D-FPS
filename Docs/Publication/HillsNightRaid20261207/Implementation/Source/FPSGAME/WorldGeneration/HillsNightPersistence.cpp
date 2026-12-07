#include "HillsNightRaidSubsystem.h"
#include "HillsEntryTrace.h"
#include "HillsNightRaidSave.h"
#include "HillsRaidRoster.h"
#include "TemperateHillsWorld.h"
#include "ChapelShrine.h"
#include "HillsNightPortal.h"
#include "HillsNavigationSystem.h"
#include "../Monsters/NurseZombie.h"
#include "../Monsters/UnknownHumanoid.h"
#include "../Development/DevelopmentSpawnComponent.h"
#include "../Monsters/MonsterAIController.h"
#include "../Monsters/MonsterCombatComponent.h"
#include "UObject/UnrealType.h"
#include "Components/CapsuleComponent.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/GameStateBase.h"
#include "Kismet/GameplayStatics.h"
#include "NavigationSystem.h"
#include "NavigationData.h"

namespace
{
// Every registered family replicates its own float Health; read the live maximum after BeginPlay scaling.
bool RestoreRaiderHealth(ACharacter& Monster, const UMonsterCombatComponent& Combat, float SavedHealth)
{
    const auto* HealthField=FindFProperty<FFloatProperty>(Monster.GetClass(),GET_MEMBER_NAME_CHECKED(ANurseZombie,Health));
    float Current=0.f, Maximum=0.f;
    FText Name;
    if (!HealthField || !FMath::IsFinite(SavedHealth) || !Combat.GetVitals(Current,Maximum,Name) || Maximum<=0.f) return false;
    HealthField->SetPropertyValue_InContainer(&Monster,FMath::Clamp(SavedHealth,.01f,Maximum));
    return true;
}
}

bool UHillsNightRaidSubsystem::IsQuietForRemoteArrival() const
{
    if(!bEnabled)return true;
    if(!bClockRestored || !bSaveWritable || !Weather.IsValid() || !AreAssetsReady())return false;
    const float Hour=Weather->NormalizedDayTime*24.f;
    if(Hour>=NightStart || Hour<NightEnd || HasUnresolvedInvasion())return false;
    return !PendingSave || (!PendingSave->Night && !PendingSave->PortalActive && PendingSave->WaveRemaining==0 &&
        PendingSave->PendingElites==0 && PendingSave->Raiders.IsEmpty() && PendingSave->DeferredRaiders.IsEmpty());
}

bool UHillsNightRaidSubsystem::RestoreSession()
{
    if(!Hills.IsValid())for(TActorIterator<ATemperateHillsWorld> It(GetWorld());It;++It){Hills=*It;break;}
    if(!Weather.IsValid())for(TActorIterator<AFPSWeatherManager> It(GetWorld());It;++It){Weather=*It;break;}
    if(!Hills.IsValid()||!Hills->WorldId.IsValid()||!Weather.IsValid()||!Weather->HasActorBegunPlay())return false;
    if(!bClockRestored)
    {
        if(Hills->IsTransientNewPlayerTest())
        {
            bSaveWritable=false;
            PendingSave=nullptr;
            // Start the new-player test in crisp daylight (09:30, Clear) with zero disk I/O.
            FFPSWeatherNetworkState Morning=Weather->CapturePersistentState();
            Morning.Day=0;
            Morning.DayTime=9.5f/24.f;
            Morning.Weather=EFPSWeatherState::Clear;
            Morning.Pending=EFPSWeatherState::Clear;
            Morning.RainPending=false;
            Morning.RainIntensity=0.f;
            Morning.SurfaceWetness=0.f;
            Morning.Ready=true;
            Weather->RestorePersistentState(Morning);
            bClockRestored=true;
        }
        else
        {
            SaveSlot=TEXT("HillsNight_")+Hills->WorldId.ToString(EGuidFormats::Digits);
            PendingSave=Cast<UHillsNightRaidSave>(UGameplayStatics::LoadGameFromSlot(SaveSlot,0));
            if(PendingSave&&(PendingSave->Version<1||PendingSave->Version>UHillsNightRaidSave::CurrentVersion||
                PendingSave->WorldId!=Hills->WorldId||PendingSave->Seed!=Hills->Seed))
            {PendingSave=nullptr;bSaveWritable=false;UE_LOG(LogTemp,Error,TEXT("HILLS_RAID incompatible sidecar retained: %s"),*SaveSlot);}
            else if(!PendingSave&&UGameplayStatics::DoesSaveGameExist(SaveSlot,0))
            {bSaveWritable=false;UE_LOG(LogTemp,Error,TEXT("HILLS_RAID unreadable sidecar retained: %s"),*SaveSlot);}
            if(PendingSave)Weather->RestorePersistentState(PendingSave->Weather);
            else if(bSaveWritable && Hills->PlaythroughSeed) Weather->ApplyWeatherSeed(Hills->PlaythroughSeed);
            bClockRestored=true;
        }
    }
    // The saved clock and invasion state authorize the one early, authoritative shrine.
    // An active portal, wave or survivor still requires the assembled village.
    if(!Hills->bReady && !(IsQuietForRemoteArrival() && Hills->PrepareQuietRemoteRaidRestore()))return false;
    if(!Shrine.IsValid())
        for(TActorIterator<AChapelShrine> It(GetWorld());It;++It)
        {
            if(Hills->IsForestVillage() && (It->GetOwner()!=Hills.Get() || It->WorldId!=Hills->WorldId))continue;
            Shrine=*It;
            break;
        }
    if(!Shrine.IsValid())return false;
    if(!bSessionReady)
    {
        if(PendingSave)
        {
            bNight=PendingSave->Night;NightSerial=PendingSave->NightSerial;
            SpawnedThisNight=FMath::Max(0,PendingSave->Spawned);WaveRemaining=FMath::Max(0,PendingSave->WaveRemaining);
            NormalSpawnedThisNight=PendingSave->Version==1 ? SpawnedThisNight : FMath::Max(0,PendingSave->NormalSpawned);
            NormalDraw=PendingSave->Version<5 ? uint32(NormalSpawnedThisNight) : PendingSave->NormalDraw;
            // v1 had neither confirmed kills nor a birth night for its survivors.
            // Its tagged fields therefore load as zero progress and unknown origin.
            NormalKills=FMath::Max(0,PendingSave->NormalKills);
            EliteKills=FMath::Max(0,PendingSave->EliteKills);
            PendingElites=FMath::Max(0,PendingSave->PendingElites);
            bLordSpawned=PendingSave->bLordSpawned;
            bLordKilled=PendingSave->bLordKilled;
            EliteDraw=PendingSave->EliteDraw;
            LastEliteSpawned=PendingSave->LastEliteSpawned;
            LordDraw=PendingSave->LordDraw;
            LastLordSpawned=PendingSave->LastLordSpawned;
            if (PendingSave->Version<4 && bLordSpawned)
                LastLordSpawned=HillsRaidRoster::SaveName(EHillsRaidKind::BlindSupplicant);
            if (PendingSave->Version==2)
            {
                // All successful elite admissions in v2 were the mantis.
                EliteDraw=uint32(FMath::Max(0,SpawnedThisNight-NormalSpawnedThisNight-int32(bLordSpawned)));
                if (EliteDraw>0) LastEliteSpawned=HillsRaidRoster::SaveName(EHillsRaidKind::Mantis);
            }
            Random.Initialize(PendingSave->RandomSeed);PortalSite=PendingSave->PortalSite;PortalFacing=PendingSave->PortalFacing;
            bSiteChosen=PendingSave->SiteChosen;
            if(Hills->IsForestVillage() && (bSiteChosen || PendingSave->PortalActive))
            {
                // Older forest saves can point to a gate on the village's former hill.
                const auto& Site=Hills->GetVillageSite();
                const FVector2D Local=Site.Local(PortalSite.X,PortalSite.Y);
                const double Side=Local.X<0.?-1.:1.;
                const FVector2D Gate(Side*Site.WallHalfSize().X,Site.GateY(Side));
                if(FVector2D::DistSquared(Local,Gate)>FMath::Square(5000.))
                {
                    bSiteChosen=false;
                    PendingSave->SiteChosen=false;
                    PendingSave->PortalActive=false;
                }
            }
            Shrine->RestoreWard(PendingSave->ShrineHealth,PendingSave->ShrineMaximum,bNight);
            const double Now=GetWorld()->GetTimeSeconds();
            NextSpawn=Now+FMath::Max(0.,PendingSave->SpawnDelay);
            NextWave=Now+FMath::Max(0.,PendingSave->WaveDelay);
            NextPortalAttempt=Now+FMath::Max(0.,PendingSave->PortalDelay);
            PendingSave->Raiders.RemoveAll([](const FHillsSavedRaider& Saved){return !(Saved.Health>0.f);});
            bClockInitialized=true;bRestorePending=true;
            UE_LOG(LogTemp,Display,TEXT("HILLS_RAID restore world=%s day=%d hour=%.4f night=%d spawned=%d remaining=%d alive=%d ward=%.1f"),
                *Hills->WorldId.ToString(),Weather->GetScheduleDay(),Weather->NormalizedDayTime*24.,NightSerial,SpawnedThisNight,WaveRemaining,PendingSave->Raiders.Num(),Shrine->Durability);
        }
        bSessionReady=true;NextCheckpoint=GetWorld()->GetTimeSeconds()+5.;
        if(!Hills->bReady && bRestorePending && IsQuietForRemoteArrival())RestoreActors();
        if(HillsEntryTrace::Enabled(Hills.Get()))
        {
            const TCHAR* Stage=Hills->bReady?TEXT("village_ready"):
                (Hills->HasRemoteForestGround()?TEXT("settlement_assembled"):TEXT("before_settlement_assembly"));
            HillsEntryTrace::Mark(Hills.Get(),TEXT("RaidSessionRestored"),Stage);
            HillsEntryTrace::Mark(Hills.Get(),TEXT("RestoredShrineWard"),
                FString::Printf(TEXT("shrine=%s world=%s seed=%d ward=%.2f/%.2f night=%d serial=%d"),
                    *Shrine->GetName(),*Shrine->WorldId.ToString(EGuidFormats::Digits),Shrine->WorldSeed,
                    Shrine->Durability,Shrine->MaxDurability,bNight,NightSerial));
        }
        FWorldDelegates::OnWorldTickEnd.AddWeakLambda(this,[this](UWorld* TickedWorld,ELevelTick,float)
        {
            if (bFrameCheckpointPending && TickedWorld==GetWorld()) Checkpoint();
        });
    }
    return true;
}

ACharacter* UHillsNightRaidSubsystem::CreateRaider(EHillsRaidKind Kind,const FTransform& Transform,int32 OriginSerial,float SavedHealth,int32 SavedLoadoutSeed)
{
    const int32 Index=static_cast<int32>(Kind);
    if(!MonsterClasses.IsValidIndex(Index)||!MonsterClasses[Index]||!Shrine.IsValid())return nullptr;
    auto* Monster=GetWorld()->SpawnActorDeferred<ACharacter>(MonsterClasses[Index],Transform,Portal.Get(),nullptr,ESpawnActorCollisionHandlingMethod::DontSpawnIfColliding);
    if(!Monster)return nullptr;
    Monster->Tags.AddUnique(TEXT("HillsNightRaider"));
    // Configure before BeginPlay, which would otherwise choose the default level-10 melee sheet.
    if (auto* Unknown=Cast<AUnknownHumanoid>(Monster))
    {
        const auto* Entry=HillsRaidRoster::CatalogEntry(Kind);
        const uint32 WorldSeed=uint32(Hills->PlaythroughSeed ? Hills->PlaythroughSeed : Hills->Seed);
        const int32 Seed=SavedHealth>=0.f ? SavedLoadoutSeed : int32(HashCombineFast(WorldSeed,HashCombineFast(uint32(OriginSerial),NormalDraw)));
        if (!Entry || !Unknown->ConfigureRaidPreset(Entry->Id,Seed))
        {
            Monster->Destroy();
            return nullptr;
        }
    }
    if (Kind==EHillsRaidKind::Nurse || Kind==EHillsRaidKind::Fat || Kind==EHillsRaidKind::Mantis || Kind==EHillsRaidKind::BlindSupplicant)
    {
        if (auto* Humanoid=Cast<ANurseZombie>(Monster)) Humanoid->AggroRadius=2200.f;
    }
    const FNavAgentProperties Agent=HillsRaidRoster::NavAgent(*MonsterClasses[Index]->GetDefaultObject<ACharacter>(),Kind);
    auto* Move=Monster->GetCharacterMovement();
    Move->SetUpdateNavAgentWithOwnersCollisions(false);
    Move->NavAgentProps.AgentRadius=Agent.AgentRadius;
    Move->NavAgentProps.AgentHeight=Agent.AgentHeight;
    UGameplayStatics::FinishSpawningActor(Monster,Transform);
    if(!IsValid(Monster)||Monster->IsActorBeingDestroyed())return nullptr;
    auto* AI=Cast<AMonsterAIController>(Monster->GetController());
    auto* Combat=Monster->FindComponentByClass<UMonsterCombatComponent>();
    if(!AI||!Combat||Combat->IsDead()||(SavedHealth>=0.f&&!RestoreRaiderHealth(*Monster,*Combat,SavedHealth)))
    {
        Monster->Destroy();
        return nullptr;
    }
    Raiders.Add(FRaider{Monster,Combat,Kind,OriginSerial,false});
    Monster->OnTakeAnyDamage.AddDynamic(this,&UHillsNightRaidSubsystem::RaiderDamaged);
    AI->SetNightRaidObjective(Shrine.Get());AI->SetEncounterArea(Shrine.Get());
    UNavigationSystemV1::RegisterNavigationInvoker(*Monster,5000,6500);Monster->ForceNetUpdate();
    return Monster;
}

ACharacter* UHillsNightRaidSubsystem::RestoreRaider(const FHillsSavedRaider& Saved)
{
    const auto Kind=HillsRaidRoster::FromSaveName(Saved.Kind);
    if(!Kind.IsSet())return nullptr;
    const int32 Index=static_cast<int32>(Kind.GetValue());
    if(!MonsterClasses.IsValidIndex(Index)||!MonsterClasses[Index])return nullptr;
    const auto* Defaults=MonsterClasses[Index]->GetDefaultObject<ACharacter>();
    const float Half=Defaults->GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
    auto PlaceOnFloor=[&](FVector Probe,double TopZ,double BottomZ)->ACharacter*
    {
        FHitResult Floor;
        FCollisionQueryParams Query(SCENE_QUERY_STAT(HillsRaidRestore),false);
        if(!GetWorld()->LineTraceSingleByChannel(Floor,FVector(Probe.X,Probe.Y,TopZ),FVector(Probe.X,Probe.Y,BottomZ),ECC_Visibility,Query)
            ||Floor.ImpactNormal.Z<.5f)return nullptr;
        Probe.Z=Floor.ImpactPoint.Z+Half+3.;
        return CreateRaider(Kind.GetValue(),FTransform(Saved.Transform.GetRotation(),Probe,Saved.Transform.GetScale3D()),Saved.OriginSerial,Saved.Health,Saved.LoadoutSeed);
    };
    for(int32 I=0;I<25;++I)
    {
        const float Angle=((I-1)%8)*PI*.25f;
        FVector P=Saved.Transform.GetLocation();
        if(I)P+=FVector(FMath::Cos(Angle),FMath::Sin(Angle),0)*(((I-1)/8+1)*180.);
        // Include the ground below a saved knockback arc and support on upper floors.
        const double Ground=Hills->Height(P.X,P.Y);
        if(auto* M=PlaceOnFloor(P,FMath::Max(P.Z-Half+60.,Ground+60.),FMath::Min(P.Z-Half-350.,Ground-350.)))return M;
    }
    const auto& Site=Hills->GetVillageSite();
    if(!Site.bPlaced||Saved.RestoreFailures<2)return nullptr;
    auto* Nav=FNavigationSystem::GetCurrent<UNavigationSystemV1>(GetWorld());
    const FNavAgentProperties Agent=HillsRaidRoster::NavAgent(*Defaults,Kind.GetValue());
    if(auto* HillsNav=Cast<UHillsNavigationSystem>(Nav))HillsNav->PrepareRaidRoute(Agent);
    const auto* Data=Nav?Nav->GetNavDataForProps(Agent,Site.Ground):nullptr;
    if(!Data || Data->GetConfig().AgentRadius+KINDA_SMALL_NUMBER<Agent.AgentRadius
        || Data->GetConfig().AgentHeight+KINDA_SMALL_NUMBER<Agent.AgentHeight)return nullptr;
    // Both approaches lie in the shrine invoker. Vary the probes without consuming
    // the night's random stream or putting a relocated survivor on top of a player.
    for(double Side:{-1.,1.})
    {
        const double Outward=600.+(Saved.RestoreFailures%4)*250.;
        const double Across=((Saved.RestoreFailures/4)%5-2)*200.;
        const FVector2D XY=Site.World(Side*(Site.WallHalfSize().X+Outward),Site.GateY(Side)+Across);
        const FVector Probe(XY,Hills->Height(XY.X,XY.Y));
        FNavLocation Ground;
        if(!Nav->ProjectPointToNavigation(Probe,Ground,FVector(450,450,550),Data)||IsPlayerNear(Ground.Location,600.f))continue;
        if(auto* M=PlaceOnFloor(Ground.Location,Ground.Location.Z+60.,Ground.Location.Z-100.))return M;
    }
    return nullptr;
}

void UHillsNightRaidSubsystem::RestoreActors()
{
    if(!bAssetsReady)return;
    if(PendingSave->PortalActive&&!Portal.IsValid())
    {
        const FTransform T(PortalFacing,PortalSite);
        auto* P=GetWorld()->SpawnActorDeferred<AHillsNightPortal>(AHillsNightPortal::StaticClass(),T,nullptr,nullptr,ESpawnActorCollisionHandlingMethod::AlwaysSpawn);
        if(P)
        {
            const auto* GS=GetWorld()->GetGameState();
            P->OpenedAt=(GS?GS->GetServerWorldTimeSeconds():GetWorld()->GetTimeSeconds())-FMath::Max(0.,PendingSave->PortalAge);
            UGameplayStatics::FinishSpawningActor(P,T);Portal=P;
        }
        else bSiteChosen=false;
        PendingSave->PortalActive=false; // Future portal attempts use the normal placement path.
    }
    auto& Queue=PendingSave->Raiders;
    if(!Queue.IsEmpty())
    {
        if(LivingCount()+LordSummons.Num()>=MaxAlive)return;
        FHillsSavedRaider Saved=Queue[0];
        ACharacter* Monster=RestoreRaider(Saved);
        Queue.RemoveAt(0,1,EAllowShrinking::No);
        if(!Monster)
        {
            if(++Saved.RestoreFailures<30)Queue.Add(Saved);
            else
            {
                // A survivor without a usable landing retains its identity for the next night.
                PendingSave->DeferredRaiders.Add(Saved);
                UE_LOG(LogTemp,Warning,TEXT("HILLS_RAID survivor deferred until next night after %d landing attempts kind=%s hp=%.1f location=%s"),
                    Saved.RestoreFailures,*Saved.Kind.ToString(),Saved.Health,*Saved.Transform.GetLocation().ToString());
            }
        }
        if(!Queue.IsEmpty())return;
    }
    bRestorePending=false;
    if(PendingSave->DeferredRaiders.IsEmpty())PendingSave=nullptr;
    Checkpoint();
    UE_LOG(LogTemp,Display,TEXT("HILLS_RAID actors restored alive=%d spawned=%d remaining=%d"),LivingCount(),SpawnedThisNight,WaveRemaining);
}

void UHillsNightRaidSubsystem::SaveRaiderChange(EHillsRaidKind Kind)
{
    if (LordPool.Contains(Kind)) Checkpoint();
    else bFrameCheckpointPending=bSaveWritable;
}

bool UHillsNightRaidSubsystem::Checkpoint()
{
    // An immediate save also covers any earlier changes queued for this frame.
    bFrameCheckpointPending=false;
    if(!bSessionReady||!bSaveWritable||GetWorld()->GetNetMode()==NM_Client||!Hills.IsValid()||!Weather.IsValid()||!Shrine.IsValid())return false;
    auto* Save=NewObject<UHillsNightRaidSave>(this);const double Now=GetWorld()->GetTimeSeconds();
    Save->Version=UHillsNightRaidSave::CurrentVersion;
    Save->WorldId=Hills->WorldId;Save->Seed=Hills->Seed;Save->Weather=Weather->CapturePersistentState();
    Save->Night=bNight;Save->NightSerial=NightSerial;Save->Spawned=SpawnedThisNight;Save->WaveRemaining=WaveRemaining;Save->RandomSeed=Random.GetCurrentSeed();
    Save->NormalKills=NormalKills;Save->EliteKills=EliteKills;
    Save->PendingElites=PendingElites;Save->bLordSpawned=bLordSpawned;
    Save->EliteDraw=EliteDraw;Save->LastEliteSpawned=LastEliteSpawned;
    Save->LordDraw=LordDraw;Save->LastLordSpawned=LastLordSpawned;
    Save->NormalSpawned=NormalSpawnedThisNight;Save->bLordKilled=bLordKilled;
    Save->NormalDraw=NormalDraw;
    Save->ShrineHealth=Shrine->Durability;Save->ShrineMaximum=Shrine->MaxDurability;
    Save->SiteChosen=bSiteChosen;Save->PortalSite=PortalSite;Save->PortalFacing=PortalFacing;
    Save->PortalActive=Portal.IsValid()&&Portal->ClosedAt<0.;
    const auto* GS=GetWorld()->GetGameState();Save->PortalAge=Save->PortalActive?FMath::Max(0.,(GS?GS->GetServerWorldTimeSeconds():Now)-Portal->OpenedAt):0.;
    Save->SpawnDelay=FMath::Max(0.,NextSpawn-Now);Save->WaveDelay=FMath::Max(0.,NextWave-Now);Save->PortalDelay=FMath::Max(0.,NextPortalAttempt-Now);
    const int32 PendingCount=PendingSave ? PendingSave->Raiders.Num() : 0;
    Save->Raiders.Reserve(Raiders.Num()+PendingCount);
    for(const FRaider& Raider:Raiders)
    {
        const ACharacter* Monster=Raider.Character.Get();
        const UMonsterCombatComponent* Combat=Raider.Combat.Get();
        if(Raider.Defeated||!Monster||!Combat)continue;
        float Health=0.f,Maximum=0.f;
        FText Name;
        if(!Combat->GetVitals(Health,Maximum,Name)||Health<=0.f)continue;
        auto& R=Save->Raiders.AddDefaulted_GetRef();
        R.Kind=HillsRaidRoster::SaveName(Raider.Kind);
        R.OriginSerial=Raider.OriginSerial;
        if (const auto* Unknown=Cast<AUnknownHumanoid>(Monster)) R.LoadoutSeed=Unknown->GetRaidLoadoutSeed();
        R.Transform=Monster->GetActorTransform();
        R.Health=Health;
    }
    if(PendingSave)
    {
        Save->Raiders.Append(PendingSave->Raiders);
        Save->DeferredRaiders=PendingSave->DeferredRaiders;
        if(PendingSave->PortalActive&&!Portal.IsValid()){Save->PortalActive=true;Save->PortalAge=PendingSave->PortalAge;}
    }
    const bool OK=UGameplayStatics::SaveGameToSlot(Save,SaveSlot,0);NextCheckpoint=Now+(OK?5.:1.);
    if(!OK)UE_LOG(LogTemp,Error,TEXT("HILLS_RAID checkpoint failed: %s"),*SaveSlot);
    return OK;
}

void UHillsNightRaidSubsystem::WorldTearingDown(UWorld* World)
{if(World==GetWorld())Checkpoint();}
