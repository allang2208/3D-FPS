#pragma once
#include "CoreMinimal.h"
#include "ASH12WeaponAssets.h"

class USkeletalMeshComponent;
class USkinnedMeshComponent;
namespace ASH12Eclipse
{
    inline constexpr const TCHAR* Weapon=ASH12WeaponAssets::Definition;
    inline constexpr const TCHAR* Slot=TEXT("body");
    inline constexpr const TCHAR* Id=TEXT("ash12_eclipse_x_system");
    inline constexpr const TCHAR* Magazine=TEXT("ash12_eclipse_magazine");
    inline constexpr const TCHAR* LongMagazine=TEXT("ash12_eclipse_long_magazine");
    inline constexpr const TCHAR* LongMesh=TEXT("/Game/Weapons/ASH12/EclipseX_R3/Solar/SM_ASH12_EclipseX_Long.SM_ASH12_EclipseX_Long");
    inline bool IsMagazine(const FString& Key){return Key==Magazine || Key==LongMagazine;}
    inline constexpr const TCHAR* FactoryMeshPath=ASH12WeaponAssets::MeshPath;
    inline constexpr const TCHAR* MeshPath=TEXT("/Game/Weapons/ASH12/EclipseX_R3/SK_ASH12_EclipseX_Manny.SK_ASH12_EclipseX_Manny");
    inline constexpr const TCHAR* RoseId=TEXT("ash12_roseline_system");
    inline constexpr const TCHAR* RosePath=TEXT("/Game/Weapons/ASH12/RoseLine_R3/SK_ASH12_RoseLine_Manny.SK_ASH12_RoseLine_Manny");
    inline constexpr const TCHAR* FactoryPad=TEXT("ash12_cheek_rest");
    inline constexpr const TCHAR* EclipsePad=TEXT("ash12_eclipse_cheek");
    inline constexpr const TCHAR* RosePad=TEXT("ash12_roseline_cheek");
    inline constexpr const TCHAR* RoseMagazine=TEXT("ash12_roseline_magazine");
    inline constexpr const TCHAR* RoseLong=TEXT("ash12_roseline_long_magazine");
    inline constexpr const TCHAR* RoseStandardPath=TEXT("/Game/Weapons/ASH12/Signature_20261217/SM_ASH_Rose20.SM_ASH_Rose20");
    inline constexpr const TCHAR* RoseLongPath=TEXT("/Game/Weapons/ASH12/Signature_20261217/SM_ASH_Rose30.SM_ASH_Rose30");
    inline bool IsRoseMagazine(const FString& Key){return Key==RoseMagazine || Key==RoseLong;}
    inline bool IsPad(const FString& Key){return Key==FactoryPad || Key==EclipsePad || Key==RosePad;}
    inline bool IsLegend(const FString& Body){return Body==Id || Body==RoseId;}
    inline const TCHAR* ResolveBodyMeshPath(const FString& Body)
    {
        return Body==RoseId ? RosePath : Body==Id ? MeshPath : FactoryMeshPath;
    }
    inline const TCHAR* MatchingPad(const FString& Body){return Body==Id?EclipsePad:Body==RoseId?RosePad:TEXT("");}
    inline const TCHAR* Bundle(const FString& Category,const FString& Key)
    {
        if(Category==TEXT("stock"))return Key==EclipsePad?Id:Key==RosePad?RoseId:nullptr;
        if(Category==TEXT("magazine"))return IsMagazine(Key)?Id:IsRoseMagazine(Key)?RoseId:nullptr;
        return nullptr;
    }
    inline bool AllowsMagazine(const FString& Body,const FString& Key)
    {
        if(Body==Id)return IsMagazine(Key);
        if(Body==RoseId)return IsRoseMagazine(Key);
        return !IsMagazine(Key) && !IsRoseMagazine(Key);
    }
    FString PadPath(const FString& Body,const FString& Key);
    inline bool IsRose(const FString& Definition,const TMap<FString,FString>& Parts)
    {
        return Definition==Weapon && Parts.FindRef(Slot)==RoseId;
    }
    bool RoseOn(const USkinnedMeshComponent* Host);
    bool CustomOn(const USkinnedMeshComponent* Host);
    bool InstalledOn(const USkinnedMeshComponent* Host);
    bool IsSelected(const FString& Definition,const TMap<FString,FString>& Parts);
    bool Matches(const USkeletalMeshComponent* Host);
    void Apply(USkeletalMeshComponent* Host,const TMap<FString,FString>& Parts);
    void CopyFit(const USkeletalMeshComponent* Source,USkinnedMeshComponent* Target);
}
