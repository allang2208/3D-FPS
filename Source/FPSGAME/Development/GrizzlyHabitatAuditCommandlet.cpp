#include "GrizzlyHabitatAuditCommandlet.h"
#if WITH_EDITOR
#include "../WorldGeneration/ForestVillageMap.h"
#include "../Monsters/WildlifeSubsystem.h"
#include "../WorldGeneration/ForestVillageRegion.h"
#include "../WorldGeneration/HunterLodgeSupplyRoute.h"
#include "../WorldGeneration/LumberMillSupplyRoute.h"
#include "../WorldGeneration/IronMineSupplyRoute.h"
#include "../WorldGeneration/QuarrySupplyRoute.h"
#include "../WorldGeneration/WitchHutSupplyFootpath.h"
#include "../WorldGeneration/TemperateHillsWorld.h"
#include "../Tasks/ScientistRescueQuestTypes.h"
#include "../Tasks/QuarryQuestTypes.h"
#include "Engine/Level.h"
#include "Engine/World.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "HAL/FileManager.h"
#endif

UGrizzlyHabitatAuditCommandlet::UGrizzlyHabitatAuditCommandlet()
{
    UseCommandletResultAsExitCode=true;
}

int32 UGrizzlyHabitatAuditCommandlet::Main(const FString& Params)
{
#if WITH_EDITOR
    const FString Root=FPaths::ProjectDir()/TEXT("Work/GrizzlyBearR11/Survey");
    if(!IFileManager::Get().MakeDirectory(*Root,true))return 1;
    UPackage* Package=LoadPackage(nullptr,ForestVillageMap::Package,LOAD_None);
    UWorld* Map=Package?UWorld::FindWorldInPackage(Package):nullptr;
    if(!Map || !Map->PersistentLevel)return 2;
    AForestVillageRegion* Region=nullptr;
    ATemperateHillsWorld* Hills=nullptr;
    for(AActor* Actor:Map->PersistentLevel->Actors)
    {
        if(!IsValid(Actor))continue;
        if(auto* R=Cast<AForestVillageRegion>(Actor);R && R->HasGround())Region=R;
        if(auto* H=Cast<ATemperateHillsWorld>(Actor);H && H->IsForestVillage())Hills=H;
    }
    UE_LOG(LogTemp,Display,TEXT("GRIZZLY_MAP package=%s region=%s terrain=%s"),*Map->GetPackage()->GetName(),*GetNameSafe(Region),*GetNameSafe(Hills));
    if(!Region || !Hills || !Region->HasRiverLake())return 3;
    auto Save=[&](const TCHAR* Name,const FString& Data)
    {
        return FFileHelper::SaveStringToFile(Data,*(Root/Name),FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM);
    };
    const auto Bounds=ForestVillageMap::Bounds();
    const auto Full=Region->GetWorldBounds();
    FString Points=TEXT("name,x_cm,y_cm,radius_cm\n");
    auto Site=[&](const TCHAR* Name,FVector P,double R)
    {
        Points+=FString::Printf(TEXT("%s,%.2f,%.2f,%.2f\n"),Name,P.X,P.Y,R);
    };
    const auto Village=Region->GetSettlementMinM();
    // Same offset and rotated footprint as BeginForestVillage in ForestVillage.cpp.
    Site(TEXT("Village"),FVector(Village.X*100.+5900.,Village.Y*100.+7100.,0.),0.);
    Site(TEXT("LumberMill"),Region->LumberMillOrigin,3700.);
    Site(TEXT("IronMine"),Region->IronMineOrigin,3400.);
    Site(TEXT("WitchHut"),Region->WitchHutOrigin,2600.);
    Site(TEXT("HunterLodge"),Region->HunterLodgeOrigin,2150.);
    Site(TEXT("FishingCabin"),Region->FishingCabinOrigin,2600.);
    Site(TEXT("SteamWorkshop"),Region->SteamWorkshopOrigin,3600.);
    Site(TEXT("Observatory"),ScientistRescueQuest::ObservatoryOrigin,3900.);
    Site(TEXT("Quarry"),QuarryQuest::CompoundCenter,4700.);
    if(!Region->QuarryOrigin.IsNearlyZero() && !Region->QuarryOrigin.Equals(QuarryQuest::CompoundCenter,1.))
        Site(TEXT("QuarryPad"),Region->QuarryOrigin,4600.);
    Site(TEXT("SulfurMine"),FVector(-30700.,22700.,-220.),3700.);
    Site(TEXT("ForestMin"),FVector(Bounds.Min,0.),0.);
    Site(TEXT("ForestMax"),FVector(Bounds.Max,0.),0.);
    Site(TEXT("WorldMin"),FVector(Full.Min,0.),0.);
    Site(TEXT("WorldMax"),FVector(Full.Max,0.),0.);
    if(!Save(TEXT("sites.csv"),Points))return 4;
    Points=TEXT("name,x_cm,y_cm\n");
    auto Route=[&](const TCHAR* Name,TConstArrayView<FVector2D> Knots)
    {
        for(const auto& P:Knots)Points+=FString::Printf(TEXT("%s,%.2f,%.2f\n"),Name,P.X,P.Y);
    };
    Route(TEXT("Hunter"),HunterLodgeSupplyRoute::TrailKnotsCm);
    Route(TEXT("Lumber"),LumberMillSupplyRoute::ExteriorKnotsCm);
    Route(TEXT("Quarry"),QuarrySupplyRoute::ExteriorKnotsCm);
    Route(TEXT("Iron"),IronMineSupplyRoute::ExteriorKnotsCm);
    Route(TEXT("Witch"),WitchHutSupplyFootpath::FootpathKnotsCm);
    if(!Save(TEXT("routes.csv"),Points))return 5;
    Points=TEXT("x_cm,y_cm,z_cm\n");
    int32 Trees=0;
    for(int32 Y=FMath::FloorToInt(Bounds.Min.Y/1200.);Y<=FMath::FloorToInt(Bounds.Max.Y/1200.);++Y)
        for(int32 X=FMath::FloorToInt(Bounds.Min.X/1200.);X<=FMath::FloorToInt(Bounds.Max.X/1200.);++X)
            if(const FVector4f* P=Region->HarvestTreeSite({X,Y}))
            {
                Points+=FString::Printf(TEXT("%.3f,%.3f,%.3f\n"),P->X,P->Y,P->Z);
                ++Trees;
            }
    if(!Save(TEXT("trees.csv"),Points) || Trees==0)return 6;
    const auto Water=Region->GetWoodlandWater();
    constexpr int32 Dim=ForestVillageMap::SideMeters;
    TArray<uint8> Pixels;
    Pixels.Reserve(Dim*Dim*4);
    int32 Roads=0,Wet=0;
    for(int32 J=0;J<Dim;++J)
    for(int32 I=0;I<Dim;++I)
    {
        const double X=Bounds.Min.X+I*100.+50.,Y=Bounds.Min.Y+J*100.+50.;
        const int32 Z=FMath::Clamp(FMath::RoundToInt(Region->GroundHeight(X,Y)),-32768,32767);
        const uint8 Road=uint8(FMath::RoundToInt(Region->MapRoadWeight(X,Y)*255.));
        FForestRiverLakeSample Pond;
        const uint8 W=Region->IsRiverLakeWet(X,Y)?1:((Water && Water->Sample(X,Y).Wet)?2:
            (Region->SamplePlainsPond(X,Y,Pond) && Pond.bWet?3:0));
        Pixels.Add(uint8(Z&255));Pixels.Add(uint8((Z>>8)&255));Pixels.Add(Road);Pixels.Add(W);
        if(Road>7)++Roads;
        if(W)++Wet;
    }
    UE_LOG(LogTemp,Display,TEXT("GRIZZLY_MAP metres=%d trees=%d road=%d wet=%d pools=%d"),Dim,Trees,Roads,Wet,Water?Water->Pools.Num():0);
    if(!FFileHelper::SaveArrayToFile(Pixels,*(Root/TEXT("forest.bin"))) || !Roads || !Wet)return 7;
    return UWildlifeSubsystem::AuditFixedDens(*Hills,*Region)?0:8;
#else
    return 1;
#endif
}
