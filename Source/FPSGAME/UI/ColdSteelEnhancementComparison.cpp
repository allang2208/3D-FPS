#include "ColdSteelEnhancementWidget.h"
#include "../Combat/BasicScrollEffects.h"
#include "ColdSteelStatusModel.h"
#include "ColdSteelUIStyle.h"
#include "ColdSteelWeaponText.h"
#include "../Weapons/WeaponSpeedEnchantments.h"
#include "../Combat/EquipmentMaintenance.h"
#include "GunsmithUIStyle.h"
#include "../Weapons/GunsmithSystem.h"
#include "../Weapons/WeaponStatEvaluation.h"
#include "../Weapons/MeleeWeaponStats.h"
#include "../Weapons/ShieldStats.h"
#include "../Weapons/PojunGrip.h"
#include "../Weapons/Bow/BowStats.h"
#include "../Production/ProductionToolStats.h"
#include "../Production/ProductionToolEnhance.h"
#include "../Production/ProductionTreeHealth.h"
#include "Engine/GameInstance.h"
#include "Serialization/JsonSerializer.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/Text/STextBlock.h"

void UColdSteelEnhancementWidget::BuildStatComparison(const FColdSteelItem& Before,const FColdSteelItem& After)
{
    using namespace ColdSteelInventory;
    auto* P=Profile();auto* E=System();auto* G=GetGameInstance()->GetSubsystem<UGunsmithSystem>();
    auto Comparison=Before;
    if(bCompareBase)
    {
        // Compare the same assembly, crafting quality and character, removing processing only.
        TSharedPtr<FJsonObject> Data;
        if(FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Comparison.Data),Data))
        {
            Data->SetNumberField(TEXT("enhanceLevel"),0);
            Data->RemoveField(TEXT("_enchantEffects"));
            FJsonSerializer::Serialize(Data.ToSharedRef(),TJsonWriterFactory<>::Create(&Comparison.Data));
        }
    }
    auto Row=[&](const FString& Name,double Old,double Final,int32 Digits=2,bool LowerBetter=false,const TCHAR* Unit=TEXT(""))
    {
        const double Delta=Final-Old;
        const int32 Benefit=FMath::Abs(Delta)<.0001?0:((Delta>0)!=LowerBetter?1:-1);
        Inspector->AddSlot().AutoHeight().Padding(0,0,0,1)[TableRow(Name,
            FString::Printf(TEXT("%.*f%s"),Digits,Old,Unit),
            FString::Printf(TEXT("%.*f%s"),Digits,Final,Unit),
            Benefit?FString::Printf(TEXT("%+.*f%s"),Digits,Delta,Unit):TEXT("—"),Benefit)];
    };
    auto Note=[&](const FString& Text,FLinearColor Tone=ColdSteelUI::TextTertiary)
    {
        Inspector->AddSlot().AutoHeight().Padding(4,7)[SNew(STextBlock)
            .Text(FText::FromString(Text)).Font(GunsmithUI::TextFont(12))
            .ColorAndOpacity(Tone).AutoWrapText(true)];
    };
    auto Gain=[&](const TCHAR* Name,double Old,double Final)
    {
        const double Delta=Final-Old;
        if(FMath::Abs(Delta)<.0001)return;
        const FString Percent=FMath::Abs(Old)>.0001?
            FString::Printf(TEXT("（%+.2f%%）"),Delta/FMath::Abs(Old)*100.):FString();
        Note(FString::Printf(TEXT("%s %+.2f%s"),Name,Delta,*Percent),
            Delta>0?ColdSteelUI::Success:ColdSteelUI::Danger);
    };
    auto DamageRows=[&](const FWeaponDamageParts& Old,const FWeaponDamageParts& Final)
    {
        Gain(TEXT("武器总伤害"),Old.Total(),Final.Total());
        Row(ColdSteelWeaponText::TotalDamage,Old.Total(),Final.Total());
        Row(ColdSteelWeaponText::BasePhysical,Old.BasePhysical,Final.BasePhysical);
        if(Old.BaseMagic!=0||Final.BaseMagic!=0)Row(TEXT("基础魔法伤害"),Old.BaseMagic,Final.BaseMagic);
        if(Old.AddedPhysical!=0||Final.AddedPhysical!=0)Row(ColdSteelWeaponText::AddedPhysical,Old.AddedPhysical,Final.AddedPhysical);
        if(Old.AddedMagic!=0||Final.AddedMagic!=0)Row(ColdSteelWeaponText::AddedMagic,Old.AddedMagic,Final.AddedMagic);
    };
    Row(TEXT("强化等级"),Number(Comparison,TEXT("enhanceLevel")),Number(After,TEXT("enhanceLevel")),0);
    const double OldMaintenance=ColdSteelMaintenance::Multiplier(Comparison);
    const double NewMaintenance=ColdSteelMaintenance::Multiplier(After);
    const bool ShowMaintenance=OldMaintenance>1.||NewMaintenance>1.;
    if(ShowMaintenance)
    {
        const double Change=NewMaintenance-OldMaintenance;
        Inspector->AddSlot().AutoHeight().Padding(0,0,0,1)[TableRow(TEXT("强化公式系数"),
            ColdSteelMaintenance::Format(OldMaintenance),ColdSteelMaintenance::Format(NewMaintenance),
            FMath::IsNearlyZero(Change)?FString(TEXT("—")):FString::Printf(TEXT("%+.2f"),Change),static_cast<int32>(FMath::Sign(Change)))];
    }
    const bool Magic=Before.Definition==TEXT("ue_alchemy_spellbook")||Text(Before,TEXT("weaponType"))==TEXT("staff");
    const bool Tool=ColdSteelTool::Supports(Before);
    const bool Bow=IsBow(Before);
    const bool Melee=IsMeleeWeapon(Before)&&!Tool&&!Magic;
    if(Magic)
    {
        const double Old=P->ItemMagicAttack(Comparison),Final=P->ItemMagicAttack(After);
        Gain(ColdSteelWeaponText::EquipmentMagicAttack,Old,Final);
        Row(ColdSteelWeaponText::EquipmentMagicAttack,Old,Final);
        if(ShowMaintenance&&IsStaff(Before))
            Row(TEXT("挥杖伤害"),ColdSteelWeaponStats::DamageParts(Comparison,P,3.).Total(),
                ColdSteelWeaponStats::DamageParts(After,P,3.).Total());
        Note(TEXT("魔法攻击力只计算本件装备的贡献，保留当前配件、品质和角色属性。"));
    }
    else if(Tool)
    {
        const auto Old=ColdSteelTool::Evaluate(Comparison,P),Final=ColdSteelTool::Evaluate(After,P);
        DamageRows(Old.Damage,Final.Damage);
        const bool HammerMotion=PojunGrip::UsesHammerMotion(Before);
        if(!HammerMotion)
        {
            Row(Before.Definition==TEXT("tool_pickaxe")?TEXT("采矿伤害"):TEXT("伐木伤害"),
                ProductionTreeHealth::StrikeDamage(Old),ProductionTreeHealth::StrikeDamage(Final),1,false,TEXT(" / 挥"));
        }
        if(ColdSteelToolEnhance::Supports(Before))
        {
            const FString OldMat=ColdSteelToolEnhance::LevelName(Comparison);
            const FString NewMat=ColdSteelToolEnhance::LevelName(After);
            if(!OldMat.IsEmpty()&&!NewMat.IsEmpty())
                Inspector->AddSlot().AutoHeight().Padding(0,0,0,1)[TableRow(TEXT("金属外观"),OldMat,NewMat,OldMat==NewMat?TEXT("—"):TEXT("进阶"),OldMat==NewMat?0:1)];
            if(Before.Definition==TEXT("tool_axe"))
            {
                const int32 OldLv=ColdSteelToolEnhance::Level(Comparison),NewLv=ColdSteelToolEnhance::Level(After);
                const double OldCore=ColdSteelToolEnhance::WoodCoreDropChance(Before.Definition,OldLv)*100.;
                const double NewCore=ColdSteelToolEnhance::WoodCoreDropChance(Before.Definition,NewLv)*100.;
                Row(TEXT("高级木芯掉率"),OldCore,NewCore,0,false,TEXT("%"));
                const FString NewPool=ColdSteelToolEnhance::WoodCorePoolSummary(Before.Definition,NewLv);
                if(!NewPool.IsEmpty())
                    Note(FString::Printf(TEXT("命中后木芯池占比（+%d %s）：%s"),NewLv,*NewMat,*NewPool),ColdSteelUI::Success);
            }
        }
        Row(ColdSteelWeaponText::AttackInterval,Old.SwingSeconds,Final.SwingSeconds,2,true,TEXT("s"));
        Row(ColdSteelWeaponText::StaminaCost,Old.StaminaCost,Final.StaminaCost);
        Row(ColdSteelWeaponText::AttackDistance,Old.CombatReachCM/100.,Final.CombatReachCM/100.,2,false,TEXT("m"));
        if(HammerMotion)
            Row(TEXT("重击蓄力时间"),Old.HeavyChargeSeconds,Final.HeavyChargeSeconds,2,true,TEXT("s"));
        Note(HammerMotion?TEXT("按当前角色与双手锤普通攻击计算，未计暴击、重击倍率和目标防御。"):
            TEXT("按本件工具的实际伤害与挥击节奏计算，保留当前改造与采集属性；强化上限 +5 级。"));
    }
    else if(Melee)
    {
        const auto Old=ColdSteelMelee::Evaluate(Comparison,P),Final=ColdSteelMelee::Evaluate(After,P);
        DamageRows(Old.DamageParts,Final.DamageParts);
        Row(ColdSteelWeaponText::AttackInterval,Old.AttackSeconds,Final.AttackSeconds,2,true,TEXT("s"));
        Row(ColdSteelWeaponText::StaminaCost,Old.AttackStamina,Final.AttackStamina);
        Row(ColdSteelWeaponText::AttackDistance,Old.SlashReach/100.,Final.SlashReach/100.,2,false,TEXT("m"));
        Row(TEXT("重击蓄力时间"),Old.HeavyChargeSeconds,Final.HeavyChargeSeconds,2,true,TEXT("s"));
        Note(TEXT("按当前角色、配件与普通攻击计算；未计连段、重击、暴击和目标防御。"));
    }
    else if(Bow)
    {
        const auto Old=ColdSteelBow::Evaluate(Comparison,P),Final=ColdSteelBow::Evaluate(After,P);
        DamageRows(Old.Damage,Final.Damage);
        Row(ColdSteelWeaponText::DrawTime,Old.Draw,Final.Draw,2,true,TEXT("s"));
        Row(ColdSteelWeaponText::NockTime,Old.Nock,Final.Nock,2,true,TEXT("s"));
        Row(ColdSteelWeaponText::StaminaCost,Old.Stamina,Final.Stamina);
        Row(ColdSteelWeaponText::EffectiveRange,Old.Range,Final.Range,1,false,TEXT("m"));
        Note(TEXT("按当前角色与改造后的满弓单箭计算，已含满弓倍率；未计箭种、穿心箭、暴击和目标防御。"));
    }
    else if(!IsShield(Before)&&G->Weapon(Before.Definition))
    {
        const auto Old=G->CalculateItem(Comparison,G->Installed(Comparison));
        const auto Final=G->CalculateItem(After,G->Installed(After));
        DamageRows(ColdSteelWeaponStats::DamageParts(Comparison,P,Old),
            ColdSteelWeaponStats::DamageParts(After,P,Final));
        Row(ColdSteelWeaponText::AttackInterval,ColdSteelWeaponStats::Interval(&Comparison,P,Old.Interval)*1000.,
            ColdSteelWeaponStats::Interval(&After,P,Final.Interval)*1000.,0,true,TEXT("ms"));
        Row(ColdSteelWeaponText::Reload,ColdSteelWeaponStats::Reload(&Comparison,P,Old.Reload),
            ColdSteelWeaponStats::Reload(&After,P,Final.Reload),2,true,TEXT("s"));
        Row(ColdSteelWeaponText::EmptyReload,ColdSteelWeaponStats::Reload(&Comparison,P,Old.EmptyReload),
            ColdSteelWeaponStats::Reload(&After,P,Final.EmptyReload),2,true,TEXT("s"));
        Row(ColdSteelWeaponText::EffectiveRange,Old.Range,Final.Range,2,false,TEXT("m"));
        Row(ColdSteelWeaponText::Capacity,Old.Capacity,Final.Capacity,0);
        Note(TEXT("按当前角色与枪械配件计算，未计弹药倍率、暴击、距离衰减和目标防御。"));
    }
    else if(IsShield(Before))
    {
        const auto OldShield=ColdSteelShield::Evaluate(Comparison,P),FinalShield=ColdSteelShield::Evaluate(After,P);
        Gain(TEXT("物理防御"),OldShield.PhysicalDefense,FinalShield.PhysicalDefense);
        Row(TEXT("物理防御"),OldShield.PhysicalDefense,FinalShield.PhysicalDefense,ShowMaintenance?2:0);
        if(OldShield.MagicDefense!=0||FinalShield.MagicDefense!=0)
        {
            Gain(TEXT("魔法防御"),OldShield.MagicDefense,FinalShield.MagicDefense);
            Row(TEXT("魔法防御"),OldShield.MagicDefense,FinalShield.MagicDefense,ShowMaintenance?2:0);
        }
        Note(FString::Printf(TEXT("副手持盾特效：防御体力消耗 %+.0f%% · 弹反窗口时间 %+.0f%%（仅限副手槽，当前武器组激活时生效）。"),
            FinalShield.GuardStaminaDeltaRatio()*100.,FinalShield.ParryWindowDeltaRatio()*100.),ColdSteelUI::Success);
        Note(FString::Printf(TEXT("强化公式（L=强化等级）：物防 %s · 魔防 %s"),
            *ColdSteelShield::FormatPhysicalFormula(FinalShield),*ColdSteelShield::FormatMagicFormula(FinalShield)));
    }
    else
    {
        const double Old=E->Defense(Comparison),Final=E->Defense(After);
        Gain(TEXT("物理防御"),Old,Final);
        Row(TEXT("物理防御"),Old,Final,ShowMaintenance?2:0);
        const double OldMagic=E->MagicDefense(Comparison),FinalMagic=E->MagicDefense(After);
        if(OldMagic!=0||FinalMagic!=0)
        {
            Gain(TEXT("魔法防御"),OldMagic,FinalMagic);
            Row(TEXT("魔法防御"),OldMagic,FinalMagic,ShowMaintenance?2:0);
        }
        const auto FinalArmor=ColdSteelShield::Evaluate(After,P);
        if(ShowMaintenance||FinalArmor.PhysicalEnhanceCurve>0.||FinalArmor.MagicEnhanceCurve>0.)
        {
            const bool bHasMagic=FinalArmor.BaseMagicDefense>0.||FinalArmor.MagicPerEnhance>0.||FinalArmor.MagicEnhanceCurve>0.;
            Note(bHasMagic
                ? FString::Printf(TEXT("强化公式（L=强化等级）：物防 %s · 魔防 %s"),
                    *ColdSteelShield::FormatPhysicalFormula(FinalArmor),*ColdSteelShield::FormatMagicFormula(FinalArmor))
                : FString::Printf(TEXT("强化公式（L=强化等级）：物防 %s"),
                    *ColdSteelShield::FormatPhysicalFormula(FinalArmor)));
        }
    }
    // Only relevant affix effects occupy rows. An enhancement-only preview no longer
    // starts with a wall of unrelated zero-valued enchantment statistics.
    auto Affix=[&](const TCHAR* Name,const TCHAR* Key,double Scale=1.,int32 Digits=0,const TCHAR* Unit=TEXT(""),bool LowerBetter=false)
    {
        const double Old=E->Effect(Comparison,Key)*Scale,Final=E->Effect(After,Key)*Scale;
        if(Old!=0||Final!=0)Row(Name,Old,Final,Digits,LowerBetter,Unit);
    };
    Affix(ColdSteelWeaponText::AttackSpeed,ColdSteelSpeedEnchants::AttackKey,100.,0,TEXT("%"));
    Affix(ColdSteelWeaponText::ReloadSpeed,ColdSteelSpeedEnchants::ReloadKey,100.,0,TEXT("%"));
    Affix(ColdSteelWeaponText::MovementSpeed,ColdSteelBasicScrolls::MoveKey,100.,0,TEXT("%"));
    Affix(ColdSteelWeaponText::EffectiveRange,ColdSteelBasicScrolls::RangeKey,100.,0,TEXT("%"));
    Affix(ColdSteelWeaponText::MagicCooldown,ColdSteelBasicScrolls::CooldownKey,100.,0,TEXT("%"),true);
    Affix(TEXT("武器伤害"),TEXT("damagePercent"),100.,1,TEXT("%"));
    Affix(ColdSteelWeaponText::PhysicalDamage,TEXT("bloodWolfPhysicalBonus"),100.,1,TEXT("%"));
    const double OldCrit=E->Effect(Comparison,TEXT("critRate"))*100.+E->Effect(Comparison,TEXT("frostHawkCriticalChanceAdd"));
    const double FinalCrit=E->Effect(After,TEXT("critRate"))*100.+E->Effect(After,TEXT("frostHawkCriticalChanceAdd"));
    if(OldCrit!=0||FinalCrit!=0)Row(ColdSteelWeaponText::CriticalChance,OldCrit,FinalCrit,1,false,TEXT("%"));
    Affix(TEXT("力量"),TEXT("str"));
    Affix(TEXT("精神"),TEXT("wis"));
    Affix(ColdSteelWeaponText::DrawSpeed,TEXT("bowDrawSpeedBonus"),100.,1,TEXT("%"));
    Affix(ColdSteelWeaponText::HeavyChargeSpeed,TEXT("heavyChargeSpeedBonus"),100.,1,TEXT("%"));
    Affix(TEXT("穿透目标"),TEXT("piercingBonus"));
    Affix(TEXT("命中中毒层数"),TEXT("poisonStacks"));
}
