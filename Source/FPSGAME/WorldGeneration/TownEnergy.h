#pragma once
#include "CoreMinimal.h"
class AChapelShrine;
class AVillageDefenseSection;
class AActor;
class APawn;
class UWorld;
class UColdSteelStatusModel;

namespace TownEnergy
{
    constexpr int32 Cap=10;
    constexpr int32 BaseLife=3600;
    constexpr int32 LifeStep=900;
    constexpr int32 MaxLife(int32 L){return BaseLife+LifeStep*(L-1);}
    constexpr int32 Capacity(int32 L){return 80+20*(L-1);}
    constexpr int32 Ingots(int32 L){return 10+4*(L-1)+(L-1)*(L-1);}
    constexpr int32 Price(int32 L){return 400+200*(L-1)+50*(L-1)*(L-1);}
    inline int32 RepairCost(int32 L,float Health)
    {
        const double Missing=FMath::Clamp(double(MaxLife(L))-Health,0.,double(MaxLife(L)));
        return FMath::CeilToInt((150.+50.*(L-1))*Missing/MaxLife(L));
    }
    enum ELoad : uint8 {Smith,Carpenter,Tavern,Herbs,Mill,Baker,Gun,Magic,Tailor,Warehouse,Workshop,Stable,
                         Gate,Siege,Turret,Lightning,Oil,Search,Count};
    constexpr int32 Units[]={7,5,6,4,4,4,7,8,4,5,6,4,2,5,8,10,3,4};
    const TCHAR* Name(int32 Id);
    const AChapelShrine* Get(const UWorld* World);
    bool Online(const UWorld* World);
    int32 Group(const AVillageDefenseSection* Device);
    bool Powered(const AVillageDefenseSection* Device);
    FString UnpoweredHint(const AVillageDefenseSection* Device);
    bool HasSupply(const AChapelShrine& Core,int32 Id);
    int32 PoweredSearchlights(const AChapelShrine& Core,int32 PreviewTier=0);
    FString SearchlightShortage(const AChapelShrine& Core);
    int32 Demand(const AChapelShrine& Core,bool Active);
    int64 Carried(const UColdSteelStatusModel* Model);
    int64 CarriedCrystalBlocks(const UColdSteelStatusModel* Model);
    bool RequiresCrystalBlockRepair(const AChapelShrine& Core);
    bool Reach(const APawn* Pawn,const AChapelShrine* Core);
    bool InTown(const AActor* Actor);
    bool Blocked(const AActor* Actor);
    void Changed(AVillageDefenseSection* Device,bool Remove=false);
}
