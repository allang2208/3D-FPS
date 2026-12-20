#pragma once
#include "CoreMinimal.h"

class USkinnedMeshComponent;

namespace QBZ191Argent
{
    inline constexpr const TCHAR* Id = TEXT("qbz191_argent_system");
    inline constexpr const TCHAR* Grip = TEXT("qbz191_argent_grip");
    inline constexpr const TCHAR* Stock = TEXT("qbz191_argent_stock");
    inline constexpr const TCHAR* Crown = TEXT("qbz191_argent_brake");
    inline constexpr const TCHAR* Mesh = TEXT("/Game/Weapons/QBZ191/Argent20261217/SK_QBZ191_Argent_Manny.SK_QBZ191_Argent_Manny");
    inline constexpr const TCHAR* Steam = TEXT("/Game/Weapons/HK416/HeavyHydraulic_20261214/VFX/NS_HH_WhiteSteam.NS_HH_WhiteSteam");
    inline constexpr double FactoryCapShift = .02836357;
    bool On(const USkinnedMeshComponent* Host);
    inline bool SingleTactical(const FString& Definition,const TMap<FString,FString>& Parts)
    {
        return Definition==TEXT("ue_qbz191") && Parts.FindRef(TEXT("body"))==Id;
    }
    inline bool IsPiece(const FString& Slot,const FString& Key)
    {
        return (Slot==TEXT("stock") && Key==Stock) || (Slot==TEXT("reargrip") && Key==Grip)
            || (Slot==TEXT("muzzle") && Key==Crown);
    }
    inline FString Path(const FString& Part)
    {
        return TEXT("/Game/Weapons/QBZ191/Argent20261217/SM_QBZ191_ARG_")+Part+TEXT(".SM_QBZ191_ARG_")+Part;
    }
    inline FString PartPath(const FString& Key,bool Native)
    {
        if(Key==Stock)return Path(TEXT("Stock"));
        if(Key==Grip)return Path(TEXT("Grip"));
        if(Key==Crown)return Path(Native?TEXT("Crown"):TEXT("CrownFactory"));
        return {};
    }
    inline void Complete(TMap<FString,FString>& Parts)
    {
        const auto Fill=[&](const TCHAR* Slot,const TCHAR* Piece)
        {
            const FString Existing=Parts.FindRef(Slot);
            if(Existing.IsEmpty() || Existing==TEXT("false"))Parts.Add(Slot,Piece);
        };
        Fill(TEXT("muzzle"),Crown);
        Fill(TEXT("reargrip"),Grip);
        Fill(TEXT("stock"),Stock);
    }
    inline void Unlock(TMap<FString,TSet<FString>>& Known)
    {
        const auto* Bodies=Known.Find(TEXT("body"));
        if(Bodies && Bodies->Contains(Id))
        {
            Known.FindOrAdd(TEXT("muzzle")).Add(Crown);
            Known.FindOrAdd(TEXT("reargrip")).Add(Grip);
            Known.FindOrAdd(TEXT("stock")).Add(Stock);
        }
    }
    // Private WPN_root frame. The static export is already in this frame.
    inline double DisplayOffset(const FString& Key)
    {
        if(Key==Crown)return 0.;
        if(Key==TEXT("qbz191_obsidian_brake"))return FactoryCapShift;
        if(Key==TEXT("brake"))return .024132;
        if(Key==TEXT("titanium_brake"))return .016132;
        if(Key==TEXT("multi_caliber_suppressor"))return .014134;
        return .019132;
    }
    inline FVector Hinge(bool Rear)
    {
        return Rear ? FVector(.000688,-.012183755,.099316278) : FVector(.000688,.358202397,.096798302);
    }
}
