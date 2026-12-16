#pragma once
#include "CoreMinimal.h"

struct FColdSteelProfile;

// One learning record per outfit. Pieces keep their original workshop recipe IDs.
namespace TacticalPlans
{
    enum class EFamily : uint8 { Tactical, Magic, Heavy, Marksman, Work };
    struct FWeights
    {
        double Metal=0., Leather=0.;
        double Fabric() const {return 1.-Metal-Leather;}
    };
    struct FGroup
    {
        FString Name, Plan, Art;
        TArray<FString> Pieces;
        int32 Order=0;
        EFamily Family=EFamily::Tactical;
        bool IsSet() const {return Pieces.Num()>1;}
    };
    struct FCatalog
    {
        TArray<FGroup> Groups;
        TMap<FString,int32> ByPlan;
        TMap<FName,int32> ByRecipe;
        FWeights Tactical{.3,.3}, Magic{.2,.3}, Heavy{.5,.3}, Marksman{.2,.6}, Work{0.,.3};
        FWeights WeightsFor(EFamily Family,bool WithMetal) const
        {
            FWeights Result;
            switch(Family)
            {
            case EFamily::Work: Result=Work;break;
            case EFamily::Marksman: Result=Marksman;break;
            case EFamily::Heavy: Result=Heavy;break;
            case EFamily::Magic: Result=Magic;break;
            default: Result=Tactical;break;
            }
            if(!WithMetal)Result.Metal=0.;
            return Result;
        }
        TArray<FName> Leathers;
        const FGroup* ForPlan(const FString& Id) const;
        const FGroup* ForRecipe(FName Id) const;
    };
    const FCatalog& Catalog();
    bool Learned(const FColdSteelProfile& Profile,const FGroup& Group);
    bool Migrate(FColdSteelProfile& Profile,const TMap<FString,FString>& Definitions);
}
