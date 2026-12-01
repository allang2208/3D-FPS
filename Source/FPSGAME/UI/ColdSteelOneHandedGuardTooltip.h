#pragma once
#include "ColdSteelTooltipFormatPrivate.h"
#include "../Weapons/MeleeWeaponStats.h"
#include "../Weapons/RuneSwordGuardTuning.h"
#include "../Weapons/ShieldStats.h"
#include "ColdSteelStatusModel.h"

namespace ColdSteelOneHandedGuardTooltip
{
inline FString FormatSeconds(double V)
{
    FString S=FString::Printf(TEXT("%.3f"),V);
    while(S.EndsWith(TEXT("0")))S.LeftChopInline(1);
    if(S.EndsWith(TEXT(".")))S.LeftChopInline(1);
    return S==TEXT("-0")?TEXT("0"):S;
}

inline void Append(FColdSteelTooltipCard& Main,const FColdSteelItem& Item,const UColdSteelStatusModel* Model,const FMeleeWeaponStats& Melee)
{
    if(!ColdSteelInventory::UsesKukriMoveset(Item))return;
    using namespace ColdSteelTooltipPrivate;
    namespace DF=ColdSteelDetail::Fields;
    const bool bPairedDual=Model&&ColdSteelMelee::PairedOneHandedWeapon(&Item,Model)!=nullptr;
    const FColdSteelItem* PairedShield=!bPairedDual&&Model?ColdSteelShield::PairedOffhandShield(&Item,Model):nullptr;
    Row(Main,DF::BlockReduction,N(Melee.BlockReduction*100.)+DF::BlockReduction.Unit);
    Row(Main,TEXT("弹反判定时间"),FormatSeconds(Melee.ParrySeconds)+TEXT(" s"));
    Row(Main,DF::BlockStaminaCost,N(Melee.BlockStamina));
    if(PairedShield)
    {
        const FShieldStats Shield=ColdSteelShield::Evaluate(*PairedShield,Model);
        Note(Main,TEXT("持盾防御"),FString::Printf(TEXT("副手盾牌生效：全额格挡减伤，格挡体力消耗 %+.0f%%，弹反窗口时间 %+.0f%%"),
            Shield.GuardStaminaDeltaRatio()*100.,Shield.ParryWindowDeltaRatio()*100.),1);
    }
    else
    {
        Note(Main,TEXT("单手防御"),bPairedDual
            ?TEXT("双持生效：格挡减伤、弹反窗口与格挡体力匹配双手武器")
            :TEXT("单持格挡与弹反数值减半、格挡体力 ×1.5；双持单手近战或副手配盾时按全额与盾牌特效结算"));
    }
}
}
