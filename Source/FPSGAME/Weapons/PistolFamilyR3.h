#pragma once
#include "CoreMinimal.h"

// Clip ownership follows the item in the hand, independently of the other slot.
namespace PistolFamilyR3
{
    inline bool UsesN9(FName Id) { return Id==TEXT("ue_m1911") || Id==TEXT("ue_pit_viper2011"); }
    inline bool Supported(FName Id) { return UsesN9(Id) || Id==TEXT("ue_desert_eagle"); }
    inline bool SupportsPair(FName Id) { return Supported(Id) || Id==TEXT("ue_g18"); }
    inline const TCHAR* Key(FName Id)
    {
        return Id==TEXT("ue_pit_viper2011") ? TEXT("PitViper2011") : Id==TEXT("ue_desert_eagle") ? TEXT("DesertEagle") : TEXT("M1911");
    }
    inline const TCHAR* Stem(FName Id)
    {
        return Id==TEXT("ue_pit_viper2011") ? TEXT("PitViper2011") : Id==TEXT("ue_desert_eagle") ? TEXT("DE50") : TEXT("N9");
    }
    inline FString Folder(FName Id,const TCHAR* Rig)
    {
        return FString::Printf(TEXT("/Game/Weapons/PistolFamily/R3/%s/%s"),Key(Id),Rig);
    }
    inline FString DualRoot(FName Id,int32 Side)
    {
        return Folder(Id,Side ? TEXT("l") : TEXT("r"));
    }
    inline FString DualClip(FName Id,int32 Side,FString Kind)
    {
        const bool bSupport=Kind.StartsWith(TEXT("quickcombat")) && (Kind.Contains(TEXT("_left")) != (Side==1));
        if(bSupport || Id==TEXT("ue_desert_eagle"))
        {
            Kind.ReplaceInline(TEXT("_fitted"),TEXT(""));
            Kind.ReplaceInline(TEXT("_long"),TEXT(""));
        }
        return FString::Printf(TEXT("%s/Animations/A_Dual_%s_%s_%s"),*DualRoot(Id,Side),Stem(Id),Side?TEXT("l"):TEXT("r"),*Kind);
    }
    inline FString PrimaryClip(FName Id,FString Kind,bool bLeft)
    {
        Kind.RemoveFromStart(TEXT("A_AKM_"));
        if(Kind==TEXT("equip"))Kind=TEXT("equip_charge");
        if(Kind==TEXT("equip_empty"))Kind=TEXT("equip_charge_empty");
        if(Kind.StartsWith(TEXT("quickcombat")))Kind=Kind.EndsWith(TEXT("_empty"))?TEXT("quickcombat_empty"):TEXT("quickcombat");
        return FString::Printf(TEXT("%s/Animations/A_%s_%s"),*Folder(Id,bLeft?TEXT("Left"):TEXT("Single")),Stem(Id),*Kind);
    }
}
