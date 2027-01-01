#pragma once
#include "CoreMinimal.h"

class USkeletalMeshComponent;
class USkeletalMesh;
class UGunsmithSystem;
struct FColdSteelItem;

namespace G18Pulse18
{
    inline constexpr const TCHAR* Weapon = TEXT("ue_g18");
    inline constexpr const TCHAR* Slot = TEXT("body");
    inline constexpr const TCHAR* Id = TEXT("g18_pulse18");
    inline constexpr const TCHAR* OpticId = TEXT("g18_p18_reflex");
    inline constexpr const TCHAR* MeshPath = TEXT("/Game/Weapons/G18/Pulse18_20261229/SK_G18_Pulse18_Single.SK_G18_Pulse18_Single");
    inline constexpr const TCHAR* LeftMeshPath = TEXT("/Game/Weapons/G18/Pulse18_20261229/SK_G18_Pulse18_Left.SK_G18_Pulse18_Left");
    inline constexpr const TCHAR* OpticMeshPath = TEXT("/Game/Weapons/G18/Pulse18_20261229/SM_P18_MicroReflex.SM_P18_MicroReflex");
    inline const FVector Rear(0.,-.05020758,.043164);
    inline const FVector Front(0.,.09097576,.043164);

    inline const TCHAR* AkimboHand(int32 Side)
    {
        return Side
            ? TEXT("/Game/Weapons/G18/Pulse18_20261229/SK_G18_Pulse18_MW19_l.SK_G18_Pulse18_MW19_l")
            : TEXT("/Game/Weapons/G18/Pulse18_20261229/SK_G18_Pulse18_MW19_r.SK_G18_Pulse18_MW19_r");
    }
    inline bool Companion(const FString& Key,const FString& Value) {return Key==TEXT("optic") && Value==OpticId;}
    inline void Unlock(TMap<FString,TSet<FString>>& Parts)
    {
        const auto* Bodies=Parts.Find(Slot);
        if(Bodies && Bodies->Contains(Id)) Parts.FindOrAdd(TEXT("optic")).Add(OpticId);
    }
    bool Installed(const FColdSteelItem& Item,const UGunsmithSystem* Catalog);
    bool On(const USkeletalMeshComponent* Host);
    bool IronPoints(const USkeletalMeshComponent* Host,FVector& OutRear,FVector& OutFront);
    const TCHAR* Single(const FString& Body);
    const TCHAR* Hand(int32 Side,bool bMW19,bool bLone);
    bool Swap(USkeletalMeshComponent* Host,const TCHAR* Target);
    bool Apply(USkeletalMeshComponent* Host,const FString& Body);
    void Overlays(USkeletalMeshComponent* Host,const TMap<FString,FString>& Parts);
}
