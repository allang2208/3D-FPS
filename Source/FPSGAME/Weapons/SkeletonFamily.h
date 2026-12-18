#pragma once
#include "CoreMinimal.h"

// Ordinary open-frame option only. The distinct sniper_skeleton_stock option
// and the existing QBZ-191 mesh keep their own material and mount contracts.
namespace SkeletonFamily
{
inline FString Path(const FString& Definition,const FString& Body=FString())
{
    FString Family,Name;
    if(Definition==TEXT("ue_m4a1"))
    {
        Family=Body==TEXT("m4a1_energy_accelerator_system")?TEXT("M4Energy"):
            Body==TEXT("m4a1_frost_arcane_system")?TEXT("M4Frost"):TEXT("M4");
        Name=TEXT("SM_SkeletonStock");
    }
    else if(Definition==TEXT("ue_akm"))
    {
        const bool Red=Body==TEXT("iron_sturgeon_red_ridge");
        Family=Red?TEXT("RedRidge"):Body==TEXT("black_falcon_chassis")?TEXT("BlackFalcon"):TEXT("AKM");
        Name=Red?TEXT("SM_AKM_RR_SkeletonStock"):TEXT("SM_SkeletonStock");
    }
    else if(Definition==TEXT("ue_a762"))
    {
        Family=Body==TEXT("a762_em_rail_system")?TEXT("A762Rail"):TEXT("A762");
        Name=TEXT("SM_A762_skeleton");
    }
    else if(Definition==TEXT("ue_m16a2"))Family=TEXT("M16");
    else if(Definition==TEXT("ue_hk416"))Family=TEXT("HK416");
    else if(Definition==TEXT("ue_pkm_lowpoly"))Family=TEXT("PKM");
    else if(Definition==TEXT("ue_lmg201"))Family=TEXT("LMG201");
    else if(Definition==TEXT("ue_svd"))Family=TEXT("SVD");
    else if(Definition==TEXT("ue_svch"))Family=TEXT("SVCH");
    else if(Definition==TEXT("ue_m249"))Family=TEXT("M249");
    else if(Definition==TEXT("ue_m870"))Family=TEXT("M870");
    else if(Definition==TEXT("ue_super90"))Family=TEXT("Super90");
    else if(Definition==TEXT("ue_saiga12k"))Family=TEXT("Saiga12K");
    else return {};
    if(Name.IsEmpty())Name=TEXT("SM_")+Family+TEXT("_skeleton");
    return TEXT("/Game/Weapons/SkeletonFamily20261218/")+Family+TEXT("/")+Name+TEXT(".")+Name;
}
}
