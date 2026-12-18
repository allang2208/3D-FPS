#pragma once
#include "CoreMinimal.h"
#include "PolymerMagazine.h"
#include "QBZ191Argent.h"
class USkinnedMeshComponent;
class USkeletalMeshComponent;
namespace QBZ191Obsidian
{
inline constexpr const TCHAR* Weapon=TEXT("ue_qbz191");
inline constexpr const TCHAR* Id=TEXT("qbz191_obsidian_system");
inline constexpr const TCHAR* Magazine=TEXT("qbz191_obsidian_magazine");
inline constexpr const TCHAR* Grip=TEXT("qbz191_obsidian_grip");
inline constexpr const TCHAR* Stock=TEXT("qbz191_obsidian_stock");
// Read compatibility only. The retired option is never offered or written.
inline constexpr const TCHAR* LegacyStock=TEXT("qbz191_obsidian_stock_bare");
inline FString ResolveStock(const FString& Value){return Value==LegacyStock?FString(Stock):Value;}
inline constexpr const TCHAR* Crown=TEXT("qbz191_obsidian_brake");
inline constexpr const TCHAR* Factory=TEXT("/Game/Weapons/QBZ191/RearGrip20260913/SK_QBZ191_Manny.SK_QBZ191_Manny");
inline constexpr const TCHAR* Mesh=TEXT("/Game/Weapons/QBZ191/Obsidian20261216/SK_QBZ191_Obsidian_Manny.SK_QBZ191_Obsidian_Manny");
inline constexpr const TCHAR* Family=TEXT("/Game/Weapons/QBZ191/Obsidian20261216/SM_QBZ191_OBS_");
inline bool IsStock(const FString& Value){return Value==Stock||Value==LegacyStock;}
inline bool IsPiece(const FString& Slot,const FString& Value)
{
    return (Slot==TEXT("stock")&&IsStock(Value))||(Slot==TEXT("magazine")&&Value==Magazine)
        ||(Slot==TEXT("reargrip")&&Value==Grip)||(Slot==TEXT("muzzle")&&Value==Crown);
}
inline FString Path(const FString& Name){return FString(Family)+Name+TEXT(".SM_QBZ191_OBS_")+Name;}
inline FString PartPath(const FString& Key,bool BlackBody)
{
    if(Key==Magazine)return PolymerMagazine::MeshPath(false,false);
    if(Key==Grip)return Path(TEXT("Grip"));
    if(IsStock(Key))return Path(TEXT("Stock"));
    if(Key==Crown)return Path(BlackBody?TEXT("Crown"):TEXT("CrownFactory"));
    return {};
}
inline void Complete(TMap<FString,FString>& Draft)
{
    auto Fill=[&](const TCHAR* Slot,const TCHAR* Piece)
    {
        const FString Existing=Draft.FindRef(Slot);
        if(Existing.IsEmpty()||Existing==TEXT("false"))Draft.Add(Slot,Piece);
    };
    Fill(TEXT("magazine"),Magazine);
    Fill(TEXT("stock"),Stock);
    Fill(TEXT("reargrip"),Grip);
    Fill(TEXT("muzzle"),Crown);
}
inline void Unlock(TMap<FString,TSet<FString>>& Known)
{
    const auto* Bodies=Known.Find(TEXT("body"));
    if(!Bodies||!Bodies->Contains(Id))return;
    Known.FindOrAdd(TEXT("magazine")).Add(Magazine);
    Known.FindOrAdd(TEXT("muzzle")).Add(Crown);
    Known.FindOrAdd(TEXT("reargrip")).Add(Grip);
    Known.FindOrAdd(TEXT("stock")).Add(Stock);
}
inline constexpr double FactoryCapShift=.04758461;
inline double DisplayOffset(const FString& Key)
{
    if(Key==QBZ191Argent::Crown)return FactoryCapShift;
    if(Key==TEXT("brake"))return .043353;
    if(Key==TEXT("titanium_brake"))return .035353;
    return .038353;
}
void SetTrim(USkeletalMeshComponent* Host,bool Visible);
bool On(const USkinnedMeshComponent* Host);
inline bool CustomOn(const USkinnedMeshComponent* Host){return On(Host)||QBZ191Argent::On(Host);}
inline bool MatchesBody(const USkinnedMeshComponent* Host,const FString& Body)
{
    if(Body==Id)return On(Host);
    if(Body==QBZ191Argent::Id)return QBZ191Argent::On(Host);
    return !CustomOn(Host);
}
bool Apply(USkeletalMeshComponent* Host,const TMap<FString,FString>& Parts);
}
