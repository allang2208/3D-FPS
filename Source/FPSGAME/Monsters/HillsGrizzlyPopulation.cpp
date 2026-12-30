#include "WildlifeSubsystem.h"
#include "WildlifeAnimal.h"
#include "WildlifeDistanceActivity.h"
#include "GrizzlyBearMonster.h"
#include "GrizzlyForestSites.h"
#include "MonsterAIController.h"
#include "../WorldGeneration/TemperateHillsWorld.h"
#include "../WorldGeneration/TemperateHillsGroundLayers.h"
#include "../WorldGeneration/TemperateForestHabitat.h"
#include "../WorldGeneration/ForestVillageRegion.h"
#include "../WorldGeneration/ForestVillageMap.h"
#include "../WorldGeneration/NewPlayerTutorialSubsystem.h"
#include "../WorldGeneration/EastRiverRoad.h"
#include "../WorldGeneration/HunterLodgeSupplyRoute.h"
#include "../WorldGeneration/LumberMillSupplyRoute.h"
#include "../WorldGeneration/IronMineSupplyRoute.h"
#include "../WorldGeneration/QuarrySupplyRoute.h"
#include "../WorldGeneration/WitchHutSupplyFootpath.h"
#include "../Tasks/QuarryQuestTypes.h"
#include "../Tasks/ScientistRescueQuestTypes.h"
#include "Components/CapsuleComponent.h"
#include "Components/SceneComponent.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "NavigationData.h"
#include "Navigation/PathFollowingComponent.h"
#include "NavigationPath.h"
#include "NavigationSystem.h"

namespace GrizzlyHabitat
{
    // A territory owns one home and its own cooldown, independent of herds.
    constexpr float CellWidthMeters=256.f;
    constexpr double RespawnSeconds=180.;
    constexpr double Separation=16000.;
    constexpr double CampMargin=3550.;
    constexpr double RoadMargin=1550.;
    constexpr double WaterMargin=1400.;

    static bool NearTrail(const FVector2D& At,TConstArrayView<FVector2D> Points,double Pad)
    {
        const double Cut=RoadMargin+380.+Pad;
        for(int32 I=1;I<Points.Num();++I)
        {
            const FVector2D Span=Points[I]-Points[I-1];
            const FVector2D Rel=At-Points[I-1];
            const double T=FMath::Clamp(FVector2D::DotProduct(Rel,Span)/FMath::Max(1.,Span.SizeSquared()),0.,1.);
            if((Rel-Span*T).SizeSquared()<Cut*Cut)return true;
        }
        return false;
    }

    static bool OutsideCamps(const FVector2D& P,const AForestVillageRegion* Region,double Pad=0.)
    {
        // Use the registered origins even while an outpost sublevel is unloaded.
        const auto* Sites=Region?Region:GetDefault<AForestVillageRegion>();
        auto Clear=[P,Pad](FVector Origin,double Radius)
        {
            return FVector2D::DistSquared(P,FVector2D(Origin))>FMath::Square(Radius+CampMargin+Pad);
        };
        if(!Clear(Sites->LumberMillOrigin,3700.) || !Clear(Sites->IronMineOrigin,3400.)
            || !Clear(Sites->WitchHutOrigin,2600.) || !Clear(Sites->HunterLodgeOrigin,2150.)
            || !Clear(Sites->FishingCabinOrigin,2600.) || !Clear(Sites->SteamWorkshopOrigin,3600.)
            || !Clear(ScientistRescueQuest::ObservatoryOrigin,3900.)
            || !Clear(QuarryQuest::CompoundCenter,4700.)
            || !Clear(FVector(-30700.,22700.,-220.),3700.))return false; // SulfurMine compound
        if(!Sites->QuarryOrigin.IsNearlyZero() && !Clear(Sites->QuarryOrigin,4600.))return false;
        return !HunterLodgeSupplyRoute::IsInsideTerracePad2D(P.X,P.Y,CampMargin+Pad)
            && !HunterLodgeSupplyRoute::IsNearTrail2D(P.X,P.Y,RoadMargin+320.+Pad)
            && !NearTrail(P,LumberMillSupplyRoute::ExteriorKnotsCm,Pad)
            && !NearTrail(P,QuarrySupplyRoute::ExteriorKnotsCm,Pad)
            && !NearTrail(P,IronMineSupplyRoute::ExteriorKnotsCm,Pad)
            && !NearTrail(P,WitchHutSupplyFootpath::FootpathKnotsCm,Pad);
    }

    static double CanopyAt(const ATemperateHillsWorld& Terrain,double X,double Y)
    {
        return TemperateForestHabitat::Canopy(X,Y,Terrain.Seed,Terrain.RainforestWeight(X,Y),Terrain.EcologyProfile());
    }

    static bool Woodland(const ATemperateHillsWorld& Terrain,const FVector2D& P)
    {
        if(CanopyAt(Terrain,P.X,P.Y)<.57)return false;
        int32 Inside=0;
        for(int32 I=0;I<8;++I)
        {
            const double A=I*(UE_DOUBLE_PI/4.);
            if(CanopyAt(Terrain,P.X+1100.*FMath::Cos(A),P.Y+1100.*FMath::Sin(A))>=.36)++Inside;
        }
        return Inside>=6;
    }

    static bool ClearLand(const ATemperateHillsWorld& Terrain,const TemperateHillsGround::FMapSource& Map,
        const AForestVillageRegion* Region,const FVector& Site,bool bPatrol=false,float HomeRadius=0.f)
    {
        const double X=Site.X,Y=Site.Y;
        const FVector2D XY(X,Y);
        if(Terrain.IsForestVillage())
        {
            // Authored forest has a translated footprint, baked trees and real
            // road/water rasters. ValleyY and the generated canopy do not describe it.
            if(!Region || !Map.Village.bPlaced || !ForestVillageMap::Bounds().IsInside(XY))return false;
            const double Pad=HomeRadius+GrizzlyTuning::Guard;
            if(Map.Village.EdgeDistance(Map.Village.Local(X,Y))<4000.+Pad ||
                !OutsideCamps(XY,Region,Pad))return false;
            if(Region->MapRoadWeight(X,Y)>.03 || Region->IsRiverLakeWet(X,Y) ||
                (Map.Water && Map.Water->Sample(X,Y).Wet))return false;
            if(bPatrol)return true;
            // Recheck the complete occupied footprint before committing a den.
            // The extra 1.5 m covers the half diagonal of the 2 m road cells.
            // The fixed forest reserves 25 m at the verge, beyond passive aggro.
            const double RoadLimit=Pad+2500.+150.,WaterLimit=Pad+WaterMargin+150.;
            const int32 Steps=FMath::CeilToInt(FMath::Max(RoadLimit,WaterLimit)/200.);
            for(int32 J=-Steps;J<=Steps;++J)
                for(int32 I=-Steps;I<=Steps;++I)
                {
                    const double DX=I*200.,DY=J*200.,D2=DX*DX+DY*DY;
                    if(D2<=RoadLimit*RoadLimit && Region->MapRoadWeight(X+DX,Y+DY)>.03)return false;
                    if(D2<=WaterLimit*WaterLimit && (Region->IsRiverLakeWet(X+DX,Y+DY) ||
                        (Map.Water && Map.Water->Sample(X+DX,Y+DY).Wet)))return false;
                }
            return true;
        }
        if(!Map.Bounds.IsInside(XY))return false;
        if(FMath::Max(FMath::Abs(X),FMath::Abs(Y))>Terrain.SizeMeters*50.-2400.)return false;
        if(Map.Village.Clears(X,Y,4000.) || Map.Chapel.Clears(X,Y,3300.))return false;
        if(Map.Village.bPlaced)
        {
            const FVector2D Offset=Map.Village.Local(X,Y).GetAbs();
            const FVector2D Half=Map.Village.bHilltop?Map.Village.WallHalfSize():FVector2D(6500.,5000.);
            if(Offset.X<=Half.X+4000. && Offset.Y<=Half.Y+4000.)return false;
        }
        if(FMath::Abs(Y-TemperateHillsSurface::ValleyY(X,Terrain.Seed))<RoadMargin+750.)return false;
        if(!OutsideCamps(XY,Region))return false;
        if(Map.River && Map.River->WhiteCliffs.Valid)
        {
            const auto& Cliffs=Map.River->WhiteCliffs;
            const FVector2D Local=Cliffs.Local(X,Y);
            if(FMath::Abs(Local.X)<7300. && FMath::Abs(Local.Y)<8500.)return false;
            if(Cliffs.Weight(X,Y)>.01 && (Cliffs.TrailDistance(X,Y)<RoadMargin+390.
                || TemperateQuarry::ServiceDistance(Local)<RoadMargin+300.))return false;
        }
        const auto River=Terrain.SampleRiver(X,Y);
        // River and irregular lake both report distance from the wet edge
        // as Distance-HalfWidth. bLake by itself also includes dry shore.
        if(River.Wet>0. || River.Distance-River.HalfWidth<WaterMargin || Terrain.SampleForestWater(X,Y).Wet)return false;
        if(Map.Water && Map.Water->IntersectsCell(X-WaterMargin,Y-WaterMargin,WaterMargin*2.))return false;
        const bool East=EastRiverRoad::Enabled(Terrain.Seed,Terrain.GeneratorVersion,Map.Village);
        // Patrols sample the entire navigation polyline at short intervals.
        // For a new den also check both perimeter rings.
        for(int32 I=bPatrol?16:0;I<=16;++I)
        {
            const double A=UE_DOUBLE_PI*(I%8)*.25;
            const double R=I<8?135.:I<16?WaterMargin:0.;
            const double PX=X+FMath::Cos(A)*R,PY=Y+FMath::Sin(A)*R;
            if(Terrain.SettlementRoadWeight(PX,PY)>.03 || Terrain.SampleForestWater(PX,PY).Wet)return false;
            if(East)
            {
                const auto Road=EastRiverRoad::Sample(PX,PY);
                if(Road.Distance<Road.Width+RoadMargin)return false;
            }
            if(Region)
            {
                FForestRiverLakeSample Pond;
                if(Region->MapRoadWeight(PX,PY)>.03 || Region->IsRiverLakeWet(PX,PY)
                    || (Region->SamplePlainsPond(PX,PY,Pond)&&Pond.bWet))return false;
            }
        }
        return true;
    }

    static bool SurroundedByTrees(const ATemperateHillsWorld& Terrain,const FVector& Site)
    {
        // Consult the same 12 m standing-tree candidates as harvesting. A
        // clear-cut patch cannot pass solely because its old forest mask did.
        TArray<FTemperatePlacement> Trees;
        const FVector Extent(2400.,2400.,4000.);
        Terrain.GetPlacements(0,FBox(Site-Extent,Site+Extent),Trees);
        int32 Count=0;
        bool Sectors[4]={};
        for(const auto& Tree:Trees)
        {
            const FVector Delta=Tree.Transform.GetLocation()-Site;
            if(Delta.SizeSquared2D()<FMath::Square(315.))return false;
            if(Delta.SizeSquared2D()>FMath::Square(2400.))continue;
            ++Count;
            Sectors[(Delta.X>0?1:0)+(Delta.Y>0?2:0)]=true;
        }
        return Count>=4 && int32(Sectors[0])+int32(Sectors[1])+int32(Sectors[2])+int32(Sectors[3])>=3;
    }
}

namespace GrizzlyHabitat
{
    static const AForestVillageRegion* FindRegion(UWorld* World)
    {
        for(TActorIterator<AForestVillageRegion> It(World);It;++It)
            if(It->HasGround())return *It;
        return nullptr;
    }

    // Hills navigation is invoker-only. Request just the bear profile before
    // committing a distant resident. Never rely on a player to build this tile.
    static AActor* RequestGround(UWorld* World,const FVector& At,int32 Profile)
    {
        if(Profile==INDEX_NONE)return nullptr;
        FActorSpawnParameters Params;
        Params.ObjectFlags|=RF_Transient;
        AActor* Pin=World->SpawnActor<AActor>(AActor::StaticClass(),FTransform::Identity,Params);
        if(!Pin)return nullptr;
        auto* Root=NewObject<USceneComponent>(Pin,NAME_None,RF_Transient);
        Pin->SetRootComponent(Root);
        Pin->AddInstanceComponent(Root);
        Root->SetWorldLocation(At);
        Root->RegisterComponent();
        Pin->SetActorHiddenInGame(true);
        Pin->SetActorEnableCollision(false);
        FNavAgentSelector Agents;
        Agents.Empty();
        Agents.Set(Profile);
        Agents.MarkInitialized();
        UNavigationSystemV1::RegisterNavigationInvoker(*Pin,1600.f,2100.f,Agents);
        return Pin;
    }
}

#if WITH_EDITOR
bool UWildlifeSubsystem::AuditFixedDens(const ATemperateHillsWorld& Terrain,const AForestVillageRegion& Region)
{
    using namespace GrizzlyHabitat;
    const auto* Species=WildlifeCatalog::Get().Find(TEXT("grizzly_bear"));
    if(!Species || !SupportsGrizzlies(Terrain.GetWorld()) || !Terrain.IsForestVillage())return false;
    // Reconstruct the settlement from the same stored offsets as ForestVillage.cpp
    // without running BeginPlay or altering any object on the loaded level.
    TemperateHillsGround::FMapSource Map;
    Terrain.CopyMapGround(Map);
    Map.Water=Region.GetWoodlandWater();
    Map.Village.bPlaced=Map.Village.bHilltop=true;
    Map.Village.PadHalfX=7000.;
    Map.Village.PadHalfY=5500.;
    Map.Village.Axis=FVector2D(0,-1);
    const FIntPoint Origin=Region.GetSettlementMinM();
    Map.Village.Ground=FVector(Origin.X*100.+5900.,Origin.Y*100.+7100.,Region.GetSettlementDatumCm());
    int32 Count=0,Zones=0,Rejected=0;
    for(int32 I=0;I<UE_ARRAY_COUNT(GrizzlyForestSites::Zones);++I)
    {
        const auto& Row=GrizzlyForestSites::Zones[I];
        if(Row.Count>0)++Zones;
        for(int32 J=0;J<Row.Count;++J)
        {
            ++Count;
            const auto& P=Row.Sites[J];
            const FVector Site(P.X,P.Y,Region.GroundHeight(P.X,P.Y));
            const FVector2D Corner=ForestVillageMap::Bounds().Min+FVector2D(I%4,I/4)*25600.;
            const FVector2D Diff=FVector2D(Site)-Corner;
            const double Limit=Species->HomeRadius+GrizzlyTuning::Guard;
            bool Safe=Diff.X>=Limit && Diff.X<=25600.-Limit && Diff.Y>=Limit && Diff.Y<=25600.-Limit
                && ClearLand(Terrain,Map,&Region,Site,false,Species->HomeRadius);
            for(int32 K=0;K<I;++K)
            {
                const auto& Other=GrizzlyForestSites::Zones[K];
                for(int32 N=0;N<Other.Count;++N)
                {
                    const auto Q=Other.Sites[N];
                    if(FVector2D::DistSquared(FVector2D(P.X,P.Y),FVector2D(Q.X,Q.Y))<Separation*Separation)Safe=false;
                }
            }
            int32 Trees=0;
            bool Sectors[4]={};
            const int32 X=FMath::FloorToInt(P.X/1200.),Y=FMath::FloorToInt(P.Y/1200.);
            for(int32 B=Y-2;B<=Y+2;++B)
                for(int32 A=X-2;A<=X+2;++A)
                    if(const auto* Tree=Region.HarvestTreeSite({A,B}))
                    {
                        const FVector2D D(Tree->X-P.X,Tree->Y-P.Y);
                        if(D.SizeSquared()<FMath::Square(315.))Safe=false;
                        if(D.SizeSquared()>FMath::Square(2400.))continue;
                        ++Trees;
                        Sectors[(D.X>0.?1:0)+(D.Y>0.?2:0)]=true;
                    }
            Safe&=Trees>=4 && int32(Sectors[0])+int32(Sectors[1])+int32(Sectors[2])+int32(Sectors[3])>=3;
            if(!Safe)++Rejected;
            UE_LOG(LogTemp,Display,TEXT("GRIZZLY_DEN zone=%d option=%d xy=%d,%d trees=%d safe=%d"),
                I+1,J+1,P.X,P.Y,Trees,int32(Safe));
        }
    }
    UE_LOG(LogTemp,Display,TEXT("GRIZZLY_DEN zones=%d options=%d rejected=%d radius=%.1f"),Zones,Count,Rejected,Species->HomeRadius);
    return Count>0 && Rejected==0;
}
#endif

void UWildlifeSubsystem::ReleaseGrizzlyPin()
{
    if(AActor* Pin=GrizzlyNavPin.Get(); Pin && GetWorld() && !GetWorld()->bIsTearingDown)
    {
        UNavigationSystemV1::UnregisterNavigationInvoker(*Pin);
        Pin->Destroy();
    }
    GrizzlyNavPin.Reset();
    WarmingGrizzlyCell=INDEX_NONE;
    GrizzlyPinDeadline=0.;
}

void UWildlifeSubsystem::GrizzlyDied(const ACharacter& Bear)
{
    for(auto& Zone:GrizzlyTerritories)
        if(Zone.Resident.Get()==&Bear)
        {
            Zone.Resident.Reset();
            Zone.AvailableAt=GetWorld()->GetTimeSeconds()+GrizzlyHabitat::RespawnSeconds;
            return;
        }
}

bool UWildlifeSubsystem::SpawnForestGrizzly(const ATemperateHillsWorld& Terrain,const FWildlifeSpecies& Species,
    TConstArrayView<FVector> Players,const FVector& Focus,bool bLocalOnly)
{
    using namespace GrizzlyHabitat;
    UWorld* World=GetWorld();
    const auto& Spawn=WildlifeCatalog::Get().Spawn;
    if(!SupportsGrizzlies(World) || World->GetNetMode()==NM_Client || !Terrain.bReady || !Terrain.bSurfaceReady ||
        Players.IsEmpty() || GetLiveCount()>=Spawn.MaxGlobal)return false;
    const bool bFixed=ForestVillageMap::Is(World);
    if(bFixed && (!Terrain.IsForestVillage() || UNewPlayerTutorialSubsystem::IsTutorialActive(World)))return false;
    const double Now=World->GetTimeSeconds();
    const int32 Side=bFixed?4:FMath::Clamp(FMath::RoundToInt(Terrain.SizeMeters/CellWidthMeters),1,4);
    const double Size=bFixed?ForestVillageMap::SideMeters*100.:Terrain.SizeMeters*100.;
    const FVector2D Origin=bFixed?ForestVillageMap::Bounds().Min:FVector2D(-Size*.5,-Size*.5);
    const double Width=Size/Side;
    const double Margin=Species.HomeRadius+GrizzlyTuning::Guard;
    auto CellAt=[&](const FVector& P)
    {
        const auto Axis=[&](double V){return FMath::Clamp(FMath::FloorToInt(V/Width),0,Side-1);};
        return Axis(P.X-Origin.X)+Side*Axis(P.Y-Origin.Y);
    };
    if(GrizzlyTerritories.IsEmpty())
    {
        GrizzlyTerritories.SetNum(Side*Side);
        NextGrizzlyCell=CellAt(Focus);
    }
    const int32 Count=GrizzlyTerritories.Num();
    if(WarmingGrizzlyCell!=INDEX_NONE && !GrizzlyNavPin.IsValid())ReleaseGrizzlyPin();
    const bool bWaiting=WarmingGrizzlyCell!=INDEX_NONE;
    if(bLocalOnly && bWaiting)return false;
    int32 Cell=WarmingGrizzlyCell;
    if(!bWaiting && !bLocalOnly)
    {
        // Advance even on a failed search. A barren sector cannot starve a
        // valid forest or a different player's district.
        for(int32 I=0;I<Count;++I)
        {
            const int32 Candidate=NextGrizzlyCell;
            NextGrizzlyCell=(NextGrizzlyCell+1)%Count;
            if(bFixed && !GrizzlyForestSites::Zones[Candidate].Count)continue;
            const auto& Zone=GrizzlyTerritories[Candidate];
            if(!Zone.Resident.IsValid() && Zone.AvailableAt<=Now){Cell=Candidate;break;}
        }
        if(Cell==INDEX_NONE)return false;
    }

    const auto& Props=GetDefault<AGrizzlyBearMonster>()->GetCharacterMovement()->GetNavAgentPropertiesRef();
    auto* Nav=FNavigationSystem::GetCurrent<UNavigationSystemV1>(World);
    if(!Nav)return false;
    TemperateHillsGround::FMapSource Map;
    Terrain.CopyMapGround(Map);
    const AForestVillageRegion* Region=FindRegion(World);
    const double PlayerBuffer=FMath::Max(4000.,double(Spawn.MinPlayerDistance));
    const float Minimum=FMath::Max(float(PlayerBuffer),Spawn.SpawnMinDistance);
    const int32 Attempt=bLocalOnly?0:GrizzlyTerritories[Cell].Attempts;
    FRandomStream Random(int32(HashCombineFast(GetTypeHash(bFixed?0:Terrain.Seed),HashCombineFast(GetTypeHash(Cell),GetTypeHash(Attempt)))));
    const double Angle=Random.FRandRange(0.f,360.f);
    auto CellCenter=[&](int32 Index)
    {
        return FVector(Origin.X+(Index%Side+.5)*Width,Origin.Y+(Index/Side+.5)*Width,0.);
    };
    const double Spread=Width*.5-Margin;
    int32 TreeQueries=0;
    const int32 Trials=bWaiting?1:(bFixed?(bLocalOnly?Count*3:GrizzlyForestSites::Zones[Cell].Count):24);
    for(int32 I=0;I<Trials && TreeQueries<3;++I)
    {
        FVector Site;
        if(bWaiting)Site=GrizzlyNavPin->GetActorLocation();
        else if(bFixed)
        {
            // This branch cannot fall through to the old player-ring sampling,
            // including manual herd requests, retry and local respawn.
            if(bLocalOnly)Cell=I/3;
            const auto& ZoneSites=GrizzlyForestSites::Zones[Cell];
            if(ZoneSites.Count==0)continue;
            const int32 K=bLocalOnly?I%3:(Attempt+I)%ZoneSites.Count;
            if(K>=ZoneSites.Count)continue;
            const FIntPoint Den=ZoneSites.Sites[K];
            Site=FVector(Den.X,Den.Y,0.);
            if(bLocalOnly && FVector::DistSquared2D(Focus,Site)>FMath::Square(Spawn.SpawnMaxDistance))continue;
        }
        else if(!bLocalOnly && I==0 && Attempt==0 && GrizzlyTerritories[Cell].bEstablished)
            Site=GrizzlyTerritories[Cell].Home;
        else if(bLocalOnly || (Cell==CellAt(Focus) && Attempt==0 && I<8))
        {
            if(Minimum>Spawn.SpawnMaxDistance)continue;
            Site=Focus+FVector::ForwardVector.RotateAngleAxis(Angle+I*137.508,FVector::UpVector)
                *Random.FRandRange(Minimum,Spawn.SpawnMaxDistance);
            if(bLocalOnly)Cell=CellAt(Site);
        }
        else
        {
            const double X=Random.FRandRange(-1.f,1.f)*Spread;
            const double Y=Random.FRandRange(-1.f,1.f)*Spread;
            Site=CellCenter(Cell)+FVector(X,Y,0.);
        }
        auto& Zone=GrizzlyTerritories[Cell];
        const FVector Local=Site-CellCenter(Cell);
        if(Zone.Resident.IsValid() || Zone.AvailableAt>Now ||
            FMath::Max(FMath::Abs(Local.X),FMath::Abs(Local.Y))>Spread)continue;
        if(Players.ContainsByPredicate([&](const FVector& P){return FVector::DistSquared2D(P,Site)<PlayerBuffer*PlayerBuffer;}))continue;
        // Reserve established dens during their local cooldown as well.
        if(GrizzlyTerritories.ContainsByPredicate([&](const FGrizzlyTerritory& Other)
        {
            if(&Other==&Zone)return false;
            return (Other.bEstablished && FVector::DistSquared2D(Site,Other.Home)<Separation*Separation) ||
                (Other.Resident.IsValid() && FVector::DistSquared2D(Site,Other.Resident->GetActorLocation())<Separation*Separation);
        }))continue;
        if((!bFixed && !Woodland(Terrain,FVector2D(Site))) ||
            !ClearLand(Terrain,Map,Region,Site,false,Species.HomeRadius))continue;
        FVector At;
        if(!ResolveSpawnCenter(Species,Site,At))continue;
        const FVector Feet=At-FVector(0,0,Species.CapsuleHalfHeight);
        if(FMath::Abs(Feet.Z-Terrain.Height(At.X,At.Y))>42.)continue;
        ++TreeQueries;
        if(!SurroundedByTrees(Terrain,At))continue;
        const auto* Data=Nav->GetNavDataForProps(Props,Feet);
        const bool bFits=Data && Data->GetConfig().AgentRadius+.01f>=Props.AgentRadius &&
            Data->GetConfig().AgentHeight+.01f>=Props.AgentHeight;
        FNavLocation Projected;
        if(!bFits || !Nav->ProjectPointToNavigation(Feet,Projected,FVector(58,58,95),Data) ||
            FVector::DistSquared2D(Feet,Projected.Location)>FMath::Square(45.) ||
            FMath::Abs(Feet.Z-Projected.Location.Z)>45.)
        {
            if(bLocalOnly)continue;
            if(bWaiting)return false;
            int32 Profile=Nav->GetSupportedAgentIndex(Props);
            if(Profile==INDEX_NONE && bFits)Profile=Nav->GetSupportedAgentIndex(Data);
            if(AActor* Pin=RequestGround(World,At,Profile))
            {
                GrizzlyNavPin=Pin;
                WarmingGrizzlyCell=Cell;
                GrizzlyPinDeadline=Now+8.;
                ++Zone.Attempts;
                return false;
            }
            break;
        }
        const FRotator Facing(0,Random.FRandRange(0.f,360.f),0);
        if(auto* Bear=Cast<AGrizzlyBearMonster>(SpawnOne(Species,At,Facing,ESpawnActorCollisionHandlingMethod::DontSpawnIfColliding)))
        {
            Zone.Resident=Bear;
            Zone.Home=Bear->GetMonsterHome();
            Zone.bEstablished=true;
            Zone.Attempts=0;
            if(auto* AI=Cast<AMonsterAIController>(Bear->GetController()))AI->WanderRadius=Species.HomeRadius;
            if(auto* Activity=Bear->FindComponentByClass<UWildlifeDistanceActivity>())
                Activity->SetDistancePaused(!Players.ContainsByPredicate([&](const FVector& P)
                    {return FVector::DistSquared2D(P,At)<=FMath::Square(GrizzlyWakeDistance);}));
            if(bWaiting)ReleaseGrizzlyPin();
            return true;
        }
    }
    if(bWaiting)ReleaseGrizzlyPin();
    if(!bLocalOnly)
    {
        auto& Zone=GrizzlyTerritories[Cell];
        ++Zone.Attempts;
        Zone.AvailableAt=Now+(Zone.Attempts<4?8.:30.);
    }
    return false;
}

bool UWildlifeSubsystem::AllowsGrizzlyPatrol(const UPathFollowingComponent* Follow,const FVector& Feet,
    const FVector& Home,float Radius)
{
    using namespace GrizzlyHabitat;
    const auto* Terrain=FindHills();
    if(!Terrain || !Terrain->bSurfaceReady || !Follow)return false;
    const auto Path=Follow->GetPath();
    if(!Path.IsValid() || Path->IsPartial() || Path->GetPathPoints().Num()<2)return false;
    // The accepted path can wind around a rock and cross a road even if both
    // endpoints are valid. Sample once per new stroll, never per animation tick.
    TemperateHillsGround::FMapSource Map;
    Terrain->CopyMapGround(Map);
    const auto* Region=FindRegion(GetWorld());
    FVector From=Feet;
    double Length=0.;
    for(const auto& Node:Path->GetPathPoints())
    {
        const FVector To=Node.Location;
        const double Segment=FVector::Dist2D(From,To);
        Length+=Segment;
        if(Length>Radius*1.5 || FVector::DistSquared2D(To,Home)>FMath::Square(Radius))return false;
        const int32 Steps=FMath::CeilToInt(Segment/240.);
        for(int32 J=1;J<=Steps;++J)
        {
            const FVector P=FMath::Lerp(From,To,double(J)/Steps);
            if((!Terrain->IsForestVillage() && CanopyAt(*Terrain,P.X,P.Y)<.24) ||
                !ClearLand(*Terrain,Map,Region,P,true))return false;
        }
        From=To;
    }
    return true;
}
