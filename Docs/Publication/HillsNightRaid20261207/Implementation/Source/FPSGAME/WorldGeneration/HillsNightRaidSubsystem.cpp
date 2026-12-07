#include "HillsNightRaidSubsystem.h"
#include "HillsRaidRoster.h"
#include "HillsNavigationSystem.h"
#include "VillageHouseDoors.h"
#include "ForestVillageMap.h"
#include "ForestVillageRegion.h"
#include "LandscapeHeightfieldCollisionComponent.h"
#include "HillsNightRaidSave.h"
#include "VillageDefenseCombat.h"
#include "HillsNightPortal.h"
#include "ChapelShrine.h"
#include "TemperateHillsWorld.h"
#include "NewPlayerTutorialSubsystem.h"
#include "../FPSWeatherManager.h"
#include "GameFramework/Character.h"
#include "../Monsters/MonsterCombatComponent.h"
#include "../Monsters/WildlifeSubsystem.h"
#include "../UI/TransitLoadingSubsystem.h"
#include "Components/CapsuleComponent.h"
#include "Engine/AssetManager.h"
#include "Engine/StreamableManager.h"
#include "Engine/GameInstance.h"
#include "Engine/OverlapResult.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/GameStateBase.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/ConfigCacheIni.h"
#include "Misc/ScopeExit.h"
#include "NavigationSystem.h"
#include "NavigationData.h"

namespace
{
const TCHAR* Section=TEXT("TemperateHills.NightRaid");
bool IsRaidGround(const UPrimitiveComponent* Component,const ATemperateHillsWorld* Hills)
{
    if(!Component || !Hills)return false;
    const bool TaggedFloor=Component->ComponentHasTag(TEXT("HillsGround"));
    if(Component->GetOwner()==Hills)return TaggedFloor;
    if(!Hills->IsForestVillage())return false;
    // The painted trail crosses from the village foundation onto baked region tiles and Landscape.
    return Component->IsA<ULandscapeHeightfieldCollisionComponent>() ||
        (TaggedFloor && Component->GetOwner() && Component->GetOwner()->IsA<AForestVillageRegion>());
}

// Sample the same two-metre road mask used by the forest map. The outer trail bends
// away from the gate axis; fixed offsets alone can put an entire night's sites in the trees.
void ForestRoadSites(const FTemperateVillageSite& Site,const AForestVillageRegion& Region,TArray<FVector2D>& Out)
{
    for(double Side:{-1.,1.})
    {
        for(int32 Forward=600;Forward<=3800;Forward+=200)
        {
            for(int32 Across=-3600;Across<=3600;Across+=200)
            {
                const int32 DistanceSq=Forward*Forward+Across*Across;
                if(DistanceSq<2200*2200 || DistanceSq>3800*3800)continue;
                const FVector2D Point=Site.World(Side*(Site.WallHalfSize().X+Forward),Site.GateY(Side)+Across);
                if(Region.MapRoadWeight(Point.X,Point.Y)>=.45)Out.Add(Point);
            }
        }
    }
}
}
bool UHillsNightRaidSubsystem::ShouldCreateSubsystem(UObject* Outer) const
{return Super::ShouldCreateSubsystem(Outer)&&(ForestVillageMap::Is(Cast<UWorld>(Outer))||UWildlifeSubsystem::IsWildlifeMap(Cast<UWorld>(Outer)));}
bool UHillsNightRaidSubsystem::DoesSupportWorldType(EWorldType::Type Type) const
{return Type==EWorldType::Game||Type==EWorldType::PIE;}
TStatId UHillsNightRaidSubsystem::GetStatId() const
{RETURN_QUICK_DECLARE_CYCLE_STAT(UHillsNightRaidSubsystem,STATGROUP_Tickables);}
void UHillsNightRaidSubsystem::Initialize(FSubsystemCollectionBase& Collection)
{
    Super::Initialize(Collection);
    FWorldDelegates::OnWorldBeginTearDown.AddUObject(this,&UHillsNightRaidSubsystem::WorldTearingDown);
    GConfig->GetBool(Section,TEXT("Enabled"),bEnabled,GGameIni);
    GConfig->GetInt(Section,TEXT("MaxAlive"),MaxAlive,GGameIni);
    GConfig->GetInt(Section,TEXT("NormalsPerElite"),NormalsPerElite,GGameIni);
    GConfig->GetInt(Section,TEXT("ElitesPerLord"),ElitesPerLord,GGameIni);
    GConfig->GetInt(Section,TEXT("WaveSize"),WaveSize,GGameIni);
    GConfig->GetFloat(Section,TEXT("NightStartHour"),NightStart,GGameIni);
    GConfig->GetFloat(Section,TEXT("NightEndHour"),NightEnd,GGameIni);
    GConfig->GetFloat(Section,TEXT("WaveIntervalSeconds"),WaveInterval,GGameIni);
    GConfig->GetFloat(Section,TEXT("WarmupSeconds"),WarmupSeconds,GGameIni);
    GConfig->GetFloat(Section,TEXT("ShrineDurability"),Durability,GGameIni);
    MaxAlive=FMath::Clamp(MaxAlive,1,MaxLiveRaiders);
    NormalsPerElite=FMath::Max(1,NormalsPerElite);
    ElitesPerLord=FMath::Max(1,ElitesPerLord);
    WaveSize=FMath::Clamp(WaveSize,1,6);WaveInterval=FMath::Max(5.f,WaveInterval);WarmupSeconds=FMath::Max(8.f,WarmupSeconds);
}
int32 UHillsNightRaidSubsystem::LivingCount() const
{
    int32 Count=0;
    for(const FRaider& Raider : Raiders)
        if(!Raider.Defeated && Raider.Character.IsValid())++Count;
    return Count;
}
int32 UHillsNightRaidSubsystem::GetLivingRaiderCount() const
{
    if(!bEnabled)return 0;
    int32 Count=LivingCount();
    if(bRestorePending && PendingSave)Count+=PendingSave->Raiders.Num();
    return Count;
}
int32 UHillsNightRaidSubsystem::AvailableSpawnSlots() const
{
    int32 Occupied=LivingCount()+LordSummons.Num();
    if(bRestorePending && PendingSave)
        for(const FHillsSavedRaider& Saved:PendingSave->Raiders)
            if(Saved.RestoreFailures==0)++Occupied;
    return FMath::Max(0,MaxAlive-Occupied);
}

void UHillsNightRaidSubsystem::TrackLordSummon(ACharacter& Summon)
{
    if(auto* Combat=Summon.FindComponentByClass<UMonsterCombatComponent>())
    {
        Summon.Tags.AddUnique(TEXT("HillsNightSummon"));
        LordSummons.AddUnique(Combat);
    }
}
bool UHillsNightRaidSubsystem::HasUnresolvedInvasion() const
{
    return bEnabled && (bNight || GetLivingRaiderCount()>0);
}
void UHillsNightRaidSubsystem::RaiderDamaged(AActor* DamagedActor,float Damage,const UDamageType*,AController*,AActor*)
{
    if (!DamagedActor || !DamagedActor->HasAuthority() || Damage<=0.f || !bSessionReady || !Weather.IsValid() || !Shrine.IsValid() || !Hills.IsValid()) return;
    FRaider* Raider = Raiders.FindByPredicate([DamagedActor](const FRaider& Entry){ return Entry.Character.Get()==DamagedActor; });
    if (!Raider || Raider->Defeated || !Raider->Combat.IsValid()) return;
    float Health=0.f, Maximum=0.f;
    FText Name;
    if (!Raider->Combat->GetVitals(Health,Maximum,Name) || Health>0.f) return;
    Raider->Defeated=true;
    // Count the night of the actual kill, including a survivor from an older save.
    UpdateNightClock(GetWorld()->GetTimeSeconds());
    if (bNight)
    {
        if (ElitePool.Contains(Raider->Kind))
        {
            ++EliteKills;
        }
        else if (LordPool.Contains(Raider->Kind))
        {
            if (Raider->OriginSerial==NightSerial) bLordKilled=true;
        }
        else if (NormalPool.Contains(Raider->Kind))
        {
            ++NormalKills;
            if (NormalKills % NormalsPerElite == 0) ++PendingElites;
        }
    }
    SaveRaiderChange(Raider->Kind);
}
void UHillsNightRaidSubsystem::UpdateInvokers()
{
    LordSummons.RemoveAllSwap([](const auto& Combat){return !Combat.IsValid() || Combat->IsDead();},EAllowShrinking::No);
    Raiders.RemoveAll([](const FRaider& Raider){return !Raider.Character.IsValid();});
    PlayerInvokers.RemoveAll([](const auto& Player){return !Player.IsValid();});
    for(auto It=GetWorld()->GetPlayerControllerIterator();It;++It)
        if(auto* PC=It->Get())if(APawn* Pawn=PC->GetPawn();Pawn&&!PlayerInvokers.Contains(Pawn))
        {
            UNavigationSystemV1::RegisterNavigationInvoker(*Pawn,6000,8000);PlayerInvokers.Add(Pawn);
        }
}
void UHillsNightRaidSubsystem::GetGroundPins(TArray<FVector>& Centers,FVector& Village,float& VillageRadius) const
{
    VillageRadius=0.f;
    if(!bEnabled||!Hills.IsValid()||GetWorld()->GetNetMode()==NM_Client)return;
    // Prewarm the connected village floor and its two approach roads before sunset.
    Village=Hills->GetVillageSite().Ground;VillageRadius=14000.f;
    if(bSiteChosen)Centers.Add(PortalSite);
    for(const FRaider& Raider:Raiders)if(Raider.Character.IsValid())Centers.Add(Raider.Character->GetActorLocation());
    if(PendingSave)for(const FHillsSavedRaider& Saved:PendingSave->Raiders)
        Centers.Add(Saved.Transform.GetLocation());
}
bool UHillsNightRaidSubsystem::IsPortalSpaceClear(const FVector& Ground) const
{
    TArray<FOverlapResult> Overlaps;
    FCollisionQueryParams Query(SCENE_QUERY_STAT(RaidPortalClear),false);
    GetWorld()->OverlapMultiByChannel(Overlaps,Ground+FVector(0,0,220),FQuat::Identity,ECC_Pawn,
        FCollisionShape::MakeBox(FVector(230,230,205)),Query);
    for(const FOverlapResult& Overlap:Overlaps)
    {
        // The box starts only 15 cm above its center ground. Gentle slopes can
        // enter it; ground support is not an obstacle. Keep trees/buildings/pawns.
        if(Overlap.bBlockingHit&&!IsRaidGround(Overlap.GetComponent(),Hills.Get()))return false;
    }
    return true;
}
bool UHillsNightRaidSubsystem::IsPlayerNear(const FVector& Point,float Distance) const
{
    for(auto It=GetWorld()->GetPlayerControllerIterator();It;++It)
        if(auto* PC=It->Get())if(APawn* Pawn=PC->GetPawn())
            if(FVector::DistSquared2D(Pawn->GetActorLocation(),Point)<FMath::Square(Distance))return true;
    return false;
}
bool UHillsNightRaidSubsystem::ChoosePortalSite()
{
    const auto& Site=Hills->GetVillageSite();
    if(!Site.bPlaced)return false;
    const double Half=Hills->SizeMeters*50.-800.;
    const bool Forest=Hills->IsForestVillage();
    const FBox2D Bounds=Forest ? ForestVillageMap::Bounds().ExpandBy(-800.) :
        FBox2D(FVector2D(-Half,-Half),FVector2D(Half,Half));
    TArray<FVector2D> RoadSites;
    if(Forest)
    {
        for(TActorIterator<AForestVillageRegion> It(GetWorld());It;++It)
            if(It->HasGround()){ForestRoadSites(Site,**It,RoadSites);break;}
    }
    int32 SurfaceRejected=0,PlayerRejected=0,ObstacleRejected=0;
    for(int32 Try=0;Try<8;++Try)
    {
        const double Side=Random.RandRange(0,1)?1.:-1.;
        const double ReservedApron=Site.PadHalfX-TemperateVillageLayout::HalfX;
        FVector2D Point;
        if(Forest && Try<6 && !RoadSites.IsEmpty())
        {
            const int32 Index=Random.RandRange(0,RoadSites.Num()-1);
            Point=RoadSites[Index];
            RoadSites.RemoveAtSwap(Index,1,EAllowShrinking::No);
        }
        else if(Forest)
        {
            // Try clear ground beyond either gate when road sites are occupied.
            Point=Site.World(Side*(Site.WallHalfSize().X+Random.FRandRange(2200.f,3800.f)),
                Site.GateY(Side)+Random.FRandRange(-480.f,480.f));
        }
        else
        {
            Point=Site.Approach(Side,ReservedApron+Site.Shoulder+Random.FRandRange(2200.f,3800.f),Hills->Seed);
        }
        if(!Bounds.IsInside(Point)||Hills->SurfaceNormal(Point.X,Point.Y).Z<.87
            ||Hills->SampleForestWater(Point.X,Point.Y).Wet||Hills->SampleRiver(Point.X,Point.Y).Wet>.01)
        {++SurfaceRejected;continue;}
        const double Height=Hills->Height(Point.X,Point.Y);
        bool Clear=true;
        for(const FVector2D Offset:{FVector2D(250,0),FVector2D(-250,0),FVector2D(0,250),FVector2D(0,-250)})
            if(FMath::Abs(Hills->Height(Point.X+Offset.X,Point.Y+Offset.Y)-Height)>75.){Clear=false;break;}
        if(!Clear){++SurfaceRejected;continue;}
        const FVector Ground(Point,Height);
        if(IsPlayerNear(Ground,3500.f)){++PlayerRejected;continue;}
        if(!IsPortalSpaceClear(Ground)){++ObstacleRejected;continue;}
        PortalSite=Ground;PortalFacing=(Shrine->GetActorLocation()-Ground).GetSafeNormal2D().Rotation();
        bSiteChosen=true;GroundWaitAttempts=0;return true;
    }
    if(GetWorld()->GetTimeSeconds()>=NextPlacementLog)
    {
        NextPlacementLog=GetWorld()->GetTimeSeconds()+30.;
        UE_LOG(LogTemp,Warning,TEXT("HILLS_RAID no clear site seed=%d surface=%d player=%d obstacle=%d"),
            Hills->Seed,SurfaceRejected,PlayerRejected,ObstacleRejected);
    }
    return false;
}
const TCHAR* UHillsNightRaidSubsystem::SpawnResultName(ESpawnResult Result)
{
    switch(Result)
    {
    case ESpawnResult::Spawned:return TEXT("spawned");
    case ESpawnResult::PlayerNearby:return TEXT("player_near_exit");
    case ESpawnResult::NavigationPending:return TEXT("navigation_building");
    case ESpawnResult::NoNavigation:return TEXT("no_agent_navigation");
    case ESpawnResult::NoSpawnFloor:return TEXT("no_exit_navigation");
    case ESpawnResult::NoShrineApproach:return TEXT("no_shrine_approach");
    case ESpawnResult::NoRoute:return TEXT("no_complete_route");
    case ESpawnResult::Occupied:return TEXT("exit_occupied");
    case ESpawnResult::SpawnRejected:return TEXT("spawn_rejected");
    case ESpawnResult::MissingController:return TEXT("missing_monster_controller");
    }
    return TEXT("unknown");
}
EHillsRaidKind UHillsNightRaidSubsystem::NextOrdinaryKind()
{
    // The catalog can contain several presets of the same character class. Give
    // that class one turn per round and rotate its presets on successive turns.
    if (NormalRotation.IsEmpty())
    {
        for (EHillsRaidKind Kind : NormalPool)
        {
            const auto Type=MonsterClasses[int32(Kind)];
            FNormalFamily* Family=NormalRotation.FindByPredicate([&](const FNormalFamily& Entry)
            {
                return MonsterClasses[int32(Entry.Variants[0])]==Type;
            });
            if (!Family) Family=&NormalRotation.AddDefaulted_GetRef();
            Family->Variants.Add(Kind);
        }
        const uint32 WorldSeed=uint32(Hills->PlaythroughSeed ? Hills->PlaythroughSeed : Hills->Seed);
        FRandomStream Shuffle{int32(WorldSeed^0x4e4f524du)};
        for (FNormalFamily& Family : NormalRotation)
            for (int32 I=Family.Variants.Num()-1; I>0; --I) Family.Variants.Swap(I,Shuffle.RandRange(0,I));
        for (int32 I=NormalRotation.Num()-1; I>0; --I) NormalRotation.Swap(I,Shuffle.RandRange(0,I));
    }
    const uint32 Families=uint32(NormalRotation.Num());
    const auto& Variants=NormalRotation[NormalDraw%Families].Variants;
    return Variants[(NormalDraw/Families)%uint32(Variants.Num())];
}

EHillsRaidKind UHillsNightRaidSubsystem::NextReinforcementKind(bool bLord)
{
    // Elites rotate within a night. Lords rotate across successful nights in this world.
    // Both decks are independent of portal placement and resume from the saved cursor.
    const uint32 WorldSeed=uint32(Hills->PlaythroughSeed ? Hills->PlaythroughSeed : Hills->Seed);
    const uint32 DeckSeed=bLord ? WorldSeed ^ 0x4c4f5244u : WorldSeed ^ (uint32(NightSerial)*196613u) ^ 0x454c4954u;
    FRandomStream Shuffle{int32(DeckSeed)};
    TArray<EHillsRaidKind,TInlineAllocator<12>> Order;
    Order.Append(bLord ? LordPool : ElitePool);
    for(int32 Index=Order.Num()-1;Index>0;--Index)
        Order.Swap(Index,Shuffle.RandRange(0,Index));
    const uint32 Count=uint32(Order.Num());
    uint32& Draw=bLord ? LordDraw : EliteDraw;
    const FName LastSpawned=bLord ? LastLordSpawned : LastEliteSpawned;
    const auto& Retry=bLord ? LordRetry : EliteRetry;
    if(Count>1 && Retry.BlockedAttempts==0 && HillsRaidRoster::SaveName(Order[Draw%Count])==LastSpawned)
        ++Draw;
    return Order[Draw%Count];
}

UHillsNightRaidSubsystem::ESpawnResult UHillsNightRaidSubsystem::SpawnOne(EHillsRaidKind Kind,int32 BlockedReinforcementAttempts)
{
    const int32 KindIndex=static_cast<int32>(Kind);
    if(!Portal.IsValid()||!MonsterClasses.IsValidIndex(KindIndex)||!MonsterClasses[KindIndex])return ESpawnResult::SpawnRejected;
    const auto* Defaults=MonsterClasses[KindIndex]->GetDefaultObject<ACharacter>();
    const float Radius=Defaults->GetCapsuleComponent()->GetScaledCapsuleRadius();
    const float HalfHeight=Defaults->GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
    const FNavAgentProperties Agent=HillsRaidRoster::NavAgent(*Defaults,Kind);
    auto* Nav=FNavigationSystem::GetCurrent<UNavigationSystemV1>(GetWorld());
    auto* HillsNav=Cast<UHillsNavigationSystem>(Nav);
    const bool bGeneratingLargeTiles=HillsNav && HillsNav->PrepareRaidRoute(Agent);
    const auto* Data=Nav?Nav->GetNavDataForProps(Agent,PortalSite):nullptr;
    if(!Data || Data->GetConfig().AgentRadius+KINDA_SMALL_NUMBER<Agent.AgentRadius
        || Data->GetConfig().AgentHeight+KINDA_SMALL_NUMBER<Agent.AgentHeight)
        return bGeneratingLargeTiles ? ESpawnResult::NavigationPending : ESpawnResult::NoNavigation;
    // The shrine now includes a scaled, blocking stone pedestal. The old fixed
    // 175 cm destination can be inside it, rejecting every otherwise valid exit.
    const FVector ShrineFloor=Shrine->GetNavAgentLocation();
    const FBox ShrineBounds=Shrine->GetComponentsBoundingBox(true);
    const FVector ShrineExtent=(ShrineBounds.GetCenter()-ShrineFloor).GetAbs()+ShrineBounds.GetExtent();
    const double ApproachRadius=FMath::Max(175.,ShrineExtent.Size2D()+Agent.AgentRadius+50.);
    const FVector ApproachDirection=(PortalSite-ShrineFloor).GetSafeNormal2D();
    TArray<FNavLocation,TInlineAllocator<4>> Goals;
    for(const double Angle:{0.,90.,-90.,180.})
    {
        FNavLocation Goal;
        const FVector Desired=ShrineFloor+ApproachDirection.RotateAngleAxis(Angle,FVector::UpVector)*ApproachRadius;
        if(Nav->ProjectPointToNavigation(Desired,Goal,FVector(140,140,120),Data))Goals.Add(Goal);
    }
    const FVector Forward=Portal->GetActorForwardVector(),Right=Portal->GetActorRightVector();
    // Wider exits must not let a reinforcement bypass a player guarding the portal mouth.
    if(BlockedReinforcementAttempts>0 && IsPlayerNear(PortalSite+Forward*250.,600.f))return ESpawnResult::PlayerNearby;
    ESpawnResult Failure=ESpawnResult::NoSpawnFloor;bool PlayerAtValidExit=false;
    for(int32 Try=0;Try<3;++Try)
    {
        FVector Probe;
        const auto& Site=Hills->GetVillageSite();
        const bool OuterApproach=BlockedReinforcementAttempts>=3 && Try==2 && Site.bPlaced && Hills->IsForestVillage();
        if(OuterApproach)
        {
            // These exterior approaches are in the village invoker; keep the functioning portal for ordinary waves.
            const double Side=Random.RandRange(0,1)?1.:-1.;
            const FVector2D XY=Site.World(Side*(Site.WallHalfSize().X+Random.FRandRange(1800.f,3000.f)),
                Site.GateY(Side)+Random.FRandRange(-550.f,550.f));
            if(!ForestVillageMap::Bounds().IsInside(XY)||Hills->SurfaceNormal(XY.X,XY.Y).Z<.87 ||
                Hills->SampleForestWater(XY.X,XY.Y).Wet || Hills->SampleRiver(XY.X,XY.Y).Wet>.01)continue;
            Probe=FVector(XY,Hills->Height(XY.X,XY.Y));
        }
        else if(BlockedReinforcementAttempts>0 && Try>0)
        {
            const bool Left=BlockedReinforcementAttempts>=3 ? Random.RandRange(0,1)==0 : Try==1;
            const double Side=Left?-1.:1.;
            Probe=PortalSite+Forward*Random.FRandRange(300.f,600.f)+Right*(Side*Random.FRandRange(220.f,460.f));
        }
        else
        {
            const float ExitDistance=FMath::Max(180.f,Radius+90.f);
            Probe=PortalSite+Forward*Random.FRandRange(ExitDistance,ExitDistance+150.f)+Right*Random.FRandRange(-90.f,90.f);
        }
        FNavLocation Ground;
        if(!Nav->ProjectPointToNavigation(Probe,Ground,FVector(120,120,300),Data))
        {Failure=ESpawnResult::NoSpawnFloor;continue;}
        if(OuterApproach)
        {
            FHitResult Floor;
            FCollisionQueryParams FloorQuery(SCENE_QUERY_STAT(RaidReinforcementFloor),true);
            if(FMath::Abs(Ground.Location.Z-Probe.Z)>80. || !GetWorld()->LineTraceSingleByChannel(Floor,
                Ground.Location+FVector(0,0,90.),Ground.Location-FVector(0,0,90.),ECC_Visibility,FloorQuery) ||
                !IsRaidGround(Floor.GetComponent(),Hills.Get()))
            {Failure=ESpawnResult::NoSpawnFloor;continue;}
        }
        const FVector Center=Ground.Location+FVector(0,0,HalfHeight+4.);
        // Cheap rejection before synchronous path searches. A distant gate arrival
        // also keeps the same player exclusion distance as a newly placed portal.
        if(IsPlayerNear(Center,OuterApproach?3500.f:600.f)){PlayerAtValidExit=true;continue;}
        FCollisionQueryParams Query(SCENE_QUERY_STAT(RaidEmergence),false);
        if(GetWorld()->OverlapBlockingTestByChannel(Center,FQuat::Identity,ECC_Pawn,FCollisionShape::MakeCapsule(Radius,HalfHeight),Query))
        {Failure=ESpawnResult::Occupied;continue;}
        bool Connected=false;
        for(const FNavLocation& Goal:Goals)
        {
            FPathFindingQuery Route(nullptr,*Data,Ground.Location,Goal.Location);Route.SetAllowPartialPaths(false);
            if(Nav->TestPathSync(Route,EPathFindingMode::Regular)){Connected=true;break;}
        }
        if(!Connected)Connected=VillageDefenseCombat::HasRoute(GetWorld(),Ground.Location,Shrine->GetActorLocation(),Nav,Data,Defaults);
        if(!Connected){Failure=Goals.IsEmpty()?ESpawnResult::NoShrineApproach:ESpawnResult::NoRoute;continue;}
        const FRotator Facing=OuterApproach ? (Shrine->GetActorLocation()-Center).GetSafeNormal2D().Rotation() : PortalFacing;
        const FTransform Transform(Facing,Center);
        auto* Monster=CreateRaider(Kind,Transform,NightSerial);
        if(!Monster){Failure=ESpawnResult::SpawnRejected;continue;}
        ++SpawnedThisNight;
        return ESpawnResult::Spawned;
    }
    if(PlayerAtValidExit)return ESpawnResult::PlayerNearby;
    if(bGeneratingLargeTiles && (Failure==ESpawnResult::NoSpawnFloor || Failure==ESpawnResult::NoShrineApproach || Failure==ESpawnResult::NoRoute))
        return ESpawnResult::NavigationPending;
    return Failure;
}
bool UHillsNightRaidSubsystem::UpdateNightClock(double Now)
{
    const float Hour=Weather->NormalizedDayTime*24.f;
    const bool Night=Hour>=NightStart||Hour<NightEnd;
    if(!bClockInitialized){Shrine->SetRaidNight(false,Durability);bClockInitialized=true;}
    const bool Changed=Night!=bNight;
    if(Changed)
    {
        bNight=Night;Shrine->SetRaidNight(Night,Durability);
        if(!Night)
        {
            if(Portal.IsValid())Portal->ClosePortal();Portal.Reset();bSiteChosen=false;WaveRemaining=0;
            if(PendingSave)PendingSave->PortalActive=false;
            // Survivors retain the shared AI and search for players; daytime shields the restored shrine.
        }
    }
    if(!Night)return Changed;
    const int32 Serial=Weather->GetScheduleDay()-(Hour<NightEnd?1:0);
    if(Serial!=NightSerial)
    {
        if(Portal.IsValid())Portal->ClosePortal();Portal.Reset();bSiteChosen=false;SpawnFailures=0;
        if(PendingSave)
        {
            PendingSave->PortalActive=false;
            if(!PendingSave->DeferredRaiders.IsEmpty())
            {
                for(auto& Saved:PendingSave->DeferredRaiders)Saved.RestoreFailures=2;
                PendingSave->Raiders.Append(PendingSave->DeferredRaiders);
                PendingSave->DeferredRaiders.Reset();
                bRestorePending=true;
            }
        }
        const int32 EventSeed=Hills->PlaythroughSeed ? Hills->PlaythroughSeed : Hills->Seed;
        NightSerial=Serial;Random.Initialize(int32(uint32(EventSeed)^(uint32(Serial)*196613u)^0x4e495447u));
        SpawnedThisNight=WaveRemaining=0;NextPortalAttempt=Now;NextWave=Now;
        NormalSpawnedThisNight=NormalKills=EliteKills=PendingElites=0;
        EliteDraw=0;
        bLordSpawned=bLordKilled=false;
        NextPlacementLog=NextSpawnLog=Now;
        // Advancing directly to a later night may skip every daytime tick.
        // Restore the new night's ward just as an observed dawn would have done.
        Shrine->SetRaidNight(false,Durability);Shrine->SetRaidNight(true,Durability);
        UE_LOG(LogTemp,Display,TEXT("HILLS_RAID night begin day=%d hour=%.2f seed=%d"),Serial,Hour,Hills->Seed);
        return true;
    }
    return Changed;
}

void UHillsNightRaidSubsystem::Tick(float Delta)
{
    Super::Tick(Delta);auto* World=GetWorld();
    if(!bEnabled||!World)return;
    const double Now=World->GetTimeSeconds();if(Now<NextUpdate)return;NextUpdate=Now+1.;
    PrepareAssets();
    if(World->GetNetMode()==NM_Client)return;
    UpdateReplicationGates();
    if(!RestoreSession())return;
    if(auto* Load=World->GetGameInstance()->GetSubsystem<UTransitLoadingSubsystem>();Load&&Load->IsHoldingGameplayInput())return;
    UpdateInvokers();
    if(UpdateNightClock(Now))Checkpoint();
    else if(Now>=NextCheckpoint)bFrameCheckpointPending=bSaveWritable;
    if(bRestorePending)RestoreActors();
    ON_SCOPE_EXIT { PublishVillageRaidStatus(*World); };
    if(!bNight)return;
    if(UNewPlayerTutorialSubsystem::IsTutorialActive(World))return;
    if(!bAssetsReady)return;
    if(!Portal.IsValid())
    {
        if(Now<NextPortalAttempt)return;
        NextPortalAttempt=Now+3.;
        if(!bSiteChosen&&!ChoosePortalSite())return;
        FHitResult Ground;FCollisionQueryParams Query(SCENE_QUERY_STAT(RaidPortalFloor),true);
        const bool HitFloor=World->LineTraceSingleByChannel(Ground,PortalSite+FVector(0,0,250),PortalSite-FVector(0,0,350),ECC_Visibility,Query);
        if(!HitFloor||!IsRaidGround(Ground.GetComponent(),Hills.Get())||FMath::Abs(Ground.ImpactPoint.Z-PortalSite.Z)>80.)
        {
            // Keep the pin while asynchronous terrain collision cooks, but do not
            // strand the whole night on one permanently obstructed/stale site.
            if(++GroundWaitAttempts>=6)bSiteChosen=false;
            if(Now>=NextPlacementLog)
            {
                NextPlacementLog=Now+30.;
                UE_LOG(LogTemp,Warning,TEXT("HILLS_RAID floor pending site=%s hit=%d component=%s attempt=%d reselect=%d"),
                    *PortalSite.ToString(),int32(HitFloor),*GetNameSafe(Ground.GetComponent()),GroundWaitAttempts,int32(!bSiteChosen));
            }
            return;
        }
        // Props and trunk collision can stream in after the candidate was chosen.
        if(IsPlayerNear(Ground.ImpactPoint,3500.f)||!IsPortalSpaceClear(Ground.ImpactPoint)){bSiteChosen=false;return;}
        PortalSite=Ground.ImpactPoint;
        const FTransform Placement(PortalFacing,Ground.ImpactPoint);
        auto* Door=World->SpawnActorDeferred<AHillsNightPortal>(AHillsNightPortal::StaticClass(),Placement,nullptr,nullptr,ESpawnActorCollisionHandlingMethod::AlwaysSpawn);
        if(!Door)return;
        const auto* GS=World->GetGameState();Door->OpenedAt=GS?GS->GetServerWorldTimeSeconds():Now;
        UGameplayStatics::FinishSpawningActor(Door,Placement);Portal=Door;
        EliteRetry={};LordRetry={};bOrdinaryTurn=false;
        NextSpawn=Now+WarmupSeconds;
        NextWave=NextSpawn+(WaveRemaining>0?WaveInterval:0.f);
        Checkpoint();
        UE_LOG(LogTemp,Display,TEXT("HILLS_RAID portal night=%d seed=%d position=%s"),NightSerial,Hills->Seed,*Ground.ImpactPoint.ToString());
    }
    // Give each saved body its first landing before handing its slot to a new wave.
    // A temporarily unplaceable survivor competes for the next real vacancy.
    if(AvailableSpawnSlots()==0){SpawnFailures=0;return;}
    if(WaveRemaining==0&&Now>=NextWave)
    {WaveRemaining=WaveSize;NextWave=Now+WaveInterval;}
    const bool LordDue=!bLordSpawned && EliteKills>=ElitesPerLord && !LordPool.IsEmpty() && Now>=LordRetry.NextAttempt;
    const bool EliteDue=PendingElites>0 && !ElitePool.IsEmpty() && Now>=EliteRetry.NextAttempt;
    const bool OrdinaryDue=WaveRemaining>0 && !NormalPool.IsEmpty();
    if((LordDue || EliteDue || OrdinaryDue) && Now>=NextSpawn)
    {
        EHillsRaidKind Kind=EHillsRaidKind::Count;
        FReinforcementRetry* Retry=nullptr;
        if(!bOrdinaryTurn || !OrdinaryDue)
        {
            if(LordDue){Kind=NextReinforcementKind(true);Retry=&LordRetry;}
            else if(EliteDue){Kind=NextReinforcementKind(false);Retry=&EliteRetry;}
        }
        // At most one species is probed per update. An owed ordinary slot gets
        // the following turn even with a backlog of earned reinforcements.
        if(!Retry)Kind=NextOrdinaryKind();
        bOrdinaryTurn=Retry!=nullptr;
        ESpawnResult Result=SpawnOne(Kind,Retry?Retry->BlockedAttempts:0);
        const bool NavigationFailure=Result==ESpawnResult::NoNavigation||Result==ESpawnResult::NoSpawnFloor
            ||Result==ESpawnResult::NoShrineApproach||Result==ESpawnResult::NoRoute;
        if(NavigationFailure)
        {
            const auto* GS=World->GetGameState();const double ServerNow=GS?GS->GetServerWorldTimeSeconds():Now;
            // Do not repeatedly remove the invoker while its tiles are cooking.
            // Bound this grace period so unrelated navigation work cannot stall us forever.
            if(ServerNow-Portal->OpenedAt<90.&&UNavigationSystemV1::IsNavigationBeingBuiltOrLocked(World))
                Result=ESpawnResult::NavigationPending;
        }
        const bool Spawned=Result==ESpawnResult::Spawned;
        if(Spawned)
        {
            if(Retry==&LordRetry)
            {
                bLordSpawned=true;
                LastLordSpawned=HillsRaidRoster::SaveName(Kind);
                UE_LOG(LogTemp,Display,TEXT("HILLS_RAID lord spawned night=%d species=%s"),NightSerial,*LastLordSpawned.ToString());
            }
            else if(Retry==&EliteRetry)
            {
                --PendingElites;
                LastEliteSpawned=HillsRaidRoster::SaveName(Kind);
                UE_LOG(LogTemp,Display,TEXT("HILLS_RAID elite spawned night=%d species=%s"),NightSerial,*LastEliteSpawned.ToString());
            }
            else {++NormalSpawnedThisNight;--WaveRemaining;}
        }
        const bool Waiting=Result==ESpawnResult::PlayerNearby||Result==ESpawnResult::NavigationPending;
        // Failed placement rotates to another body on the next attempt. The earned slot stays pending.
        if(!Retry && !Waiting)++NormalDraw;
        if(Retry==&EliteRetry && !Waiting)++EliteDraw;
        if(Retry==&LordRetry && !Waiting)++LordDraw;
        if(Retry)
        {
            if(Spawned)*Retry={};
            else
            {
                if(!Waiting)Retry->BlockedAttempts=FMath::Min(Retry->BlockedAttempts+1,3);
                Retry->NextAttempt=Now+(Waiting?3.:8.);
            }
        }
        else if(Spawned||Waiting)SpawnFailures=0;
        else ++SpawnFailures;
        NextSpawn=Now+(Spawned?2.:(Retry?1.:3.));
        if(Spawned)SaveRaiderChange(Kind);
        if(!Spawned&&Now>=NextSpawnLog)
        {
            NextSpawnLog=Now+30.;
            UE_LOG(LogTemp,Warning,TEXT("HILLS_RAID spawn waiting reason=%s next=%s failures=%d spawned=%d remaining=%d"),
                SpawnResultName(Result),*HillsRaidRoster::SaveName(Kind).ToString(),Retry?Retry->BlockedAttempts:SpawnFailures,SpawnedThisNight,WaveRemaining);
        }
        // Only a failing ordinary exit can relocate the shared portal.
        if(!Retry && SpawnFailures>=10)
        {
            UE_LOG(LogTemp,Warning,TEXT("HILLS_RAID relocating reason=%s spawned=%d remaining=%d"),SpawnResultName(Result),SpawnedThisNight,WaveRemaining);
            Portal->ClosePortal();Portal.Reset();bSiteChosen=false;SpawnFailures=0;
            NextPortalAttempt=Now+5.;
            Checkpoint();
        }
    }
}
void UHillsNightRaidSubsystem::RegisterStatusShrine(AChapelShrine& Source)
{
    Shrine = &Source;
    if (Source.HasAuthority() && !bEnabled) Source.RaidStatus.Phase = EHillsRaidPhase::Disabled;
}

const AChapelShrine* UHillsNightRaidSubsystem::GetStatusShrine() const
{
    return Shrine.Get();
}

TOptional<bool> UHillsNightRaidSubsystem::GetVillageAlert() const
{
    return bEnabled ? PublishedVillageAlert : TOptional<bool>(false);
}

void UHillsNightRaidSubsystem::PublishVillageRaidStatus(UWorld& World)
{
    FHillsRaidStatus Status;
    Status.RemainingEnemies = GetLivingRaiderCount();
    if (!bNight)
    {
        Status.Phase = Status.RemainingEnemies > 0 ? EHillsRaidPhase::DawnCleanup : EHillsRaidPhase::Quiet;
        if (Status.RemainingEnemies > 0 && Status.RemainingEnemies <= 3 && Hills->GetVillageSite().bPlaced)
        {
            const auto& Site = Hills->GetVillageSite();
            for (const FRaider& Entry : Raiders)
            {
                const ACharacter* Raider = Entry.Character.Get();
                if (!Raider || Entry.Defeated) continue;
                // Report one search area from a live body. A queued restore has no reliable position yet.
                const FVector Here = Raider->GetActorLocation();
                const FVector2D Local = Site.Local(Here.X, Here.Y);
                const double Side = Local.X >= 0. ? 1. : -1.;
                const FVector2D Gate(Side * Site.WallHalfSize().X, Site.GateY(Side));
                if (FVector::DistSquared2D(Here, Shrine->GetActorLocation()) <= FMath::Square(1800.))
                    Status.CleanupArea = EHillsRaidSearchArea::Shrine;
                else if (Site.ContainsVillage(Here))
                    Status.CleanupArea = Side > 0. ? EHillsRaidSearchArea::VillageEast : EHillsRaidSearchArea::VillageWest;
                else if (FVector2D::DistSquared(Local, Gate) <= FMath::Square(4500.))
                    Status.CleanupArea = Side > 0. ? EHillsRaidSearchArea::EastGate : EHillsRaidSearchArea::WestGate;
                else
                    Status.CleanupArea = EHillsRaidSearchArea::Outside;
                break;
            }
        }
    }
    else
    {
        Status.Spawned = SpawnedThisNight;
        Status.NormalsPerElite = NormalsPerElite;
        Status.NormalKillProgress = NormalKills % NormalsPerElite;
        Status.ElitesPerLord = ElitesPerLord;
        Status.EliteKillProgress = FMath::Min(EliteKills, ElitesPerLord);
        Status.PendingElites = PendingElites;
        if (bLordKilled) Status.Lord = EHillsRaidLordState::Killed;
        else if (bLordSpawned) Status.Lord = EHillsRaidLordState::Spawned;
        else if (EliteKills >= ElitesPerLord) Status.Lord = EHillsRaidLordState::Pending;
        if (!Portal.IsValid()) Status.Phase = EHillsRaidPhase::FindingSite;
        else
        {
            const auto* GameState = World.GetGameState();
            const double Now = GameState ? GameState->GetServerWorldTimeSeconds() : World.GetTimeSeconds();
            Status.Phase = Now - Portal->OpenedAt < WarmupSeconds ? EHillsRaidPhase::Opening : EHillsRaidPhase::Spawning;
        }
    }
    if (!(Shrine->RaidStatus == Status))
    {
        Shrine->RaidStatus = Status;
        Shrine->ForceNetUpdate();
    }
    const bool bInvasion = Status.IsAlertActive();
    if(!PublishedVillageAlert.IsSet() || PublishedVillageAlert.GetValue()!=bInvasion)
    {
        const bool bPlaySound = PublishedVillageAlert.IsSet();
        PublishedVillageAlert = bInvasion;
        VillageHouseDoors::ApplyInvasionState(World,bInvasion,bPlaySound);
    }
}
void UHillsNightRaidSubsystem::Deinitialize()
{
    PublishedVillageAlert.Reset();
    ReleaseNetworkLoadingPolicy();
    ReplicationGates.Reset();
    FWorldDelegates::OnWorldBeginTearDown.RemoveAll(this);
    FWorldDelegates::OnWorldTickEnd.RemoveAll(this);
    for(const auto& Player:PlayerInvokers)if(Player.IsValid())UNavigationSystemV1::UnregisterNavigationInvoker(*Player.Get());
    for(const FRaider& Raider:Raiders)if(ACharacter* Monster=Raider.Character.Get())
    {
        Monster->OnTakeAnyDamage.RemoveDynamic(this,&ThisClass::RaiderDamaged);
        UNavigationSystemV1::UnregisterNavigationInvoker(*Monster);
    }
    if(Preload){Preload->CancelHandle();Preload.Reset();}
    if(LordEffectPreload){LordEffectPreload->CancelHandle();LordEffectPreload.Reset();}
    Raiders.Reset();PlayerInvokers.Reset();Super::Deinitialize();
}
