#include "ColdSteelDetailRules.h"
#include "../Items/TacticalPlans.h"
#include "ColdSteelQuickEquip.h"
#include "../Weapons/WoodenTorchItem.h"
#include "../Movement/StableHorseGear.h"
#include "ColdSteelWeaponText.h"
#include "../Weapons/PojunGrip.h"
#include "ColdSteelConsumablePresentation.h"
#include "ColdSteelItemTooltipData.h"
#include "ColdSteelTooltipBenchmarks.h"
#include "ColdSteelStaffModificationUI.h"
#include "ColdSteelStatusModel.h"
#include "ColdSteelEnhancementSystem.h"
#include "../Weapons/GunsmithSystem.h"
#include "../Weapons/MeleeWeaponStats.h"
#include "../Weapons/ModularSwordVisual.h"
#include "../Weapons/WeaponStatEvaluation.h"
#include "../Weapons/Bow/BowStats.h"
#include "../Weapons/RuneSwordRhythm.h"
#include "../Weapons/RuneSwordThrustRhythm.h"
#include "../Weapons/RuneSwordCombatTuning.h"
#include "../Weapons/RuneSwordGuardTuning.h"
#include "../Weapons/ShieldStats.h"
#include "../Weapons/Throwables/ThrowableTypes.h"
#include "../Movement/FPSStaminaTuning.h"
#include "../Production/ProductionToolStats.h"
#include "../Production/ProductionResource.h"
#include "../Production/ProductionTreeHealth.h"
#include "Engine/GameInstance.h"
#include "Serialization/JsonSerializer.h"
#include "../Combat/CombatItemFormula.h"

namespace
{
struct FMetric {FName Key;FString Label,Unit;double Value=0;int32 Digits=0;bool Lower=false,Core=true;int32 Tone=0;};

// 套装加成由 ColdSteelFormulaBonuses.cpp 的 SetEffect 提供；
// 这里按该函数的实际口径反过来写成可读行，避免浮窗承诺引擎不结算的效果。
// 2026-10-22 新增：缩略浮窗要显示「锁子甲套装（4/5）」和凑齐后的属性。
// 总件数不写死，按目录里带同一 armorSet 的条目统计。
struct FSetBonusDef
{
    const TCHAR* Key;
    const TCHAR* Label;
    /** 已换成玩家口径的数值：比例项换算成百分数，点数项保持点数。 */
    double Value;
    bool bPercent;
    /** 耗时／消耗类指标变快变省是收益，显示时要带负号，否则会被读成变慢变费。 */
    bool bLowerValue;
};
const FSetBonusDef* SetBonusList(const FString& Set,int32& OutCount)
{
    // 口径与 ColdSteelFormulaBonuses.cpp 的 SetEffect 逐项对应：
    // defense/castRange/magicAttack/critDamage 是比例，crit 是百分点。
    // critDamage 进的是 CriticalDamageBonus（额外伤害比例），全项目统一写作「暴击伤害 +N%」：
    // 与武器浮窗的「暴击伤害加成」、目录 setBonusDesc 文案同口径，只有 1+X 的整体才叫「暴击倍率」。
    static const FSetBonusDef Ranger[]={{TEXT("def"),TEXT("防御力"),5.,true,false},
                                        {TEXT("crit"),TEXT("暴击率"),10.,true,false},
                                        {TEXT("critDamage"),TEXT("暴击伤害"),25.,true,false}};
    static const FSetBonusDef Steel[]={{TEXT("def"),TEXT("防御力"),15.,true,false}};
    static const FSetBonusDef KnightPlate[]={{TEXT("critRes"),TEXT("暴击抵抗"),25.,true,false},
                                             {TEXT("debuffDuration"),TEXT("负面状态持续时间"),25.,true,true}};
    static const FSetBonusDef ArcaneTemplar[]={{TEXT("critRes"),TEXT("暴击抵抗"),15.,true,false},
                                               {TEXT("actionStaminaCost"),TEXT("所有动作体力消耗"),15.,true,true}};
    static const FSetBonusDef BlueMage[]={{TEXT("castRange"),TEXT("施法距离"),50.,true,false},
                                          {TEXT("magicAttack"),TEXT("魔法攻击力"),10.,true,false}};
    static const FSetBonusDef St6[]={{TEXT("reloadSpeed"),TEXT("换弹速度"),15.,true,false},
                                     {TEXT("adsPercent"),TEXT("ADS 瞄准时间"),10.,true,true},
                                     {TEXT("sprintStaminaCost"),TEXT("奔跑体力消耗"),15.,true,true}};
    static const FSetBonusDef Modern[]={{TEXT("def"),TEXT("防御力"),12.,true,false},
                                        {TEXT("firearmRecoilPercent"),TEXT("枪械后坐力"),8.,true,true},
                                        {TEXT("firearmStabilityPercent"),TEXT("枪械稳定性"),10.,true,false},
                                        {TEXT("adsPercent"),TEXT("ADS 瞄准时间"),5.,true,true}};
    static const FSetBonusDef HeavyTactical[]={{TEXT("def"),TEXT("防御力"),15.,true,false},
                                               {TEXT("critRes"),TEXT("暴击抵抗"),16.,true,false},
                                               {TEXT("firearmRecoilPercent"),TEXT("枪械后坐力"),10.,true,true},
                                               {TEXT("firearmStabilityPercent"),TEXT("枪械稳定性"),12.,true,false},
                                               {TEXT("debuffDuration"),TEXT("负面状态持续时间"),15.,true,true}};
    static const FSetBonusDef Workwear[]={{TEXT("actionStaminaCost"),TEXT("所有动作体力消耗"),15.,true,true},
                                          {TEXT("speed"),TEXT("移动速度"),10.,true,false},
                                          {TEXT("survivalConsumption"),TEXT("饥饿／口渴下降速度"),25.,true,true}};
    if(Set==TEXT("ranger_field")){OutCount=UE_ARRAY_COUNT(Ranger);return Ranger;}
    if(Set==TEXT("steel_chainmail")){OutCount=UE_ARRAY_COUNT(Steel);return Steel;}
    if(Set==TEXT("knight_plate")){OutCount=UE_ARRAY_COUNT(KnightPlate);return KnightPlate;}
    if(Set==TEXT("arcane_templar")){OutCount=UE_ARRAY_COUNT(ArcaneTemplar);return ArcaneTemplar;}
    if(Set==TEXT("blue_mage")){OutCount=UE_ARRAY_COUNT(BlueMage);return BlueMage;}
    if(Set==TEXT("st6_tactical")){OutCount=UE_ARRAY_COUNT(St6);return St6;}
    if(Set==TEXT("modern_tactical")){OutCount=UE_ARRAY_COUNT(Modern);return Modern;}
    if(Set==TEXT("heavy_tactical")){OutCount=UE_ARRAY_COUNT(HeavyTactical);return HeavyTactical;}
    if(Set==TEXT("workwear")){OutCount=UE_ARRAY_COUNT(Workwear);return Workwear;}
    OutCount=0;return nullptr;
}
// 套装显示名：显式列在目录里比按内码猜更可靠，未登记则回退到套装 id。
FString SetDisplayName(const FString& Set)
{
    if(Set==TEXT("ranger_field"))return TEXT("野行套装");
    if(Set==TEXT("steel_chainmail"))return TEXT("锁子甲套装");
    if(Set==TEXT("knight_plate"))return TEXT("骑士重板甲套装");
    if(Set==TEXT("arcane_templar"))return TEXT("苍穹秘典重铠套装");
    if(Set==TEXT("blue_mage"))return TEXT("法师套装");
    if(Set==TEXT("st6_tactical"))return TEXT("ST6 战术套装");
    if(Set==TEXT("modern_tactical"))return TEXT("现代战术套装");
    if(Set==TEXT("heavy_tactical"))return TEXT("暗影重装战术套装");
    if(Set==TEXT("workwear"))return TEXT("户外工作套装");
    return Set;
}

FString Format(double Value,int32 Digits)
{
    FString Result=FString::Printf(TEXT("%.*f"),Digits,Value);
    if(Digits>0){while(Result.EndsWith(TEXT("0")))Result.LeftChopInline(1);if(Result.EndsWith(TEXT(".")))Result.LeftChopInline(1);}
    return Result==TEXT("-0")?TEXT("0"):Result;
}
/**
 * 套装进度与凑齐后的属性。总件数按目录里带同一 armorSet 的定义统计，
 * 已装备件数按护甲五槽实际穿着统计，两者都从同一份数据推出来，
 * 不写死 5 件，也不假设套装只覆盖五个槽。
 */
bool BuildSetInfo(const FColdSteelItem& Item,UColdSteelStatusModel* Model,FColdSteelTooltipSetInfo& Out)
{
    const auto Data=CombatItemFormula::ReadOnly(Item);
    if(!Data)return false;
    FString Set;Data->TryGetStringField(TEXT("armorSet"),Set);
    if(Set.IsEmpty())return false;
    int32 Count=0;
    if(!SetBonusList(Set,Count)||Count==0)return false;
    Out=FColdSteelTooltipSetInfo();
    const auto* Outfit=TacticalPlans::Catalog().ForPlan(TEXT("craft_plan_tailor_set_")+Set);
    Out.Name=Outfit?Outfit->Name:SetDisplayName(Set);

    // 总件数：目录里声明了同一 armorSet 的定义数。
    // 全表 241 条、每次浮窗都要算一遍，按套装名缓存；目录在运行期不变。
    static TMap<FString,int32> TotalCache;
    int32 Total=0;
    if(Outfit&&Model)Total=Outfit->Pieces.Num();
    else if(const auto* Cached=TotalCache.Find(Set))Total=*Cached;
    else
    {
        if(Model)for(const auto& Def:Model->ItemDefinitions())
        {
            FColdSteelItem Probe;Probe.Definition=Def.Key;Probe.Data=Def.Value;
            const auto Other=CombatItemFormula::ReadOnly(Probe);
            if(!Other)continue;
            FString OtherSet;Other->TryGetStringField(TEXT("armorSet"),OtherSet);
            if(OtherSet==Set)++Total;
        }
        // 目录未加载时不要缓存 0，否则之后会一直报 0 件。
        if(Total>0)TotalCache.Add(Set,Total);
    }
    // 已装备件数：马具套装统计当前出战马（或名册内穿戴件数最多的坐骑），人物护甲按五槽统计。
    int32 Owned=0;
    if(Model && Set==StableHorseGear::SetId)
    {
        const auto& Roster=Model->ProfileView().MountRoster;
        if(const auto* Deployed=Roster.Find(Roster.Deployed))
            Owned=StableHorseGear::Bonuses(*Deployed).EquippedCount;
        else
            for(const auto& Horse:Roster.Horses)
                Owned=FMath::Max(Owned,StableHorseGear::Bonuses(Horse).EquippedCount);
    }
    else if(Model)for(const int32 Slot:{1,3,7,13,15})
    {
        const auto* Worn=Model->Equipped(Slot);
        if(!Worn)continue;
        const auto WornData=CombatItemFormula::ReadOnly(*Worn);
        if(!WornData)continue;
        FString WornSet;WornData->TryGetStringField(TEXT("armorSet"),WornSet);
        if(WornSet==Set)++Owned;
    }
    // 没有模型就没有目录可数：不能显示「（0/0）」这种假进度，整段不渲染。
    // 少数调用点（如探险详情）允许传 nullptr，浮窗应退回不带套装信息的形态。
    if(Total<=0)return false;
    Out.Total=Total;Out.Equipped=FMath::Min(Owned,Total);
    Out.bComplete=Total>0&&Owned>=Total;

    const auto* List=SetBonusList(Set,Count);
    for(int32 Index=0;Index<Count;++Index)
    {
        const auto& B=List[Index];
        // 表里存的是显示量级（正值）；但「耗时／消耗」类指标变快变省本身就是
        // 收益，写成「ADS 瞄准时间 +10%」会读成更慢更费。所以按语义给符号：
        // bLowerValue 的项目显示负号，其余显示正号。
        const double Delta=B.bLowerValue?-B.Value:B.Value;
        const FString Display=FString::Printf(TEXT("%s%.*f%s"),Delta>0?TEXT("+"):TEXT(""),B.bPercent?0:2,Delta,B.bPercent?TEXT("%"):TEXT(""));
        Out.Bonuses.Add(FColdSteelTooltipRow::Metric(FName(B.Key),B.Label,Display,B.Value>0?1:B.Value<0?-1:0));
    }
    return true;
}
TArray<FMetric> Metrics(const FColdSteelItem& Item,UColdSteelStatusModel* Model,UGunsmithSystem* G)
{
    TArray<FMetric> Result;
    if(ColdSteelInventory::IsWoodenTorch(Item))return Result;
    auto Add=[&](const TCHAR* Key,const TCHAR* Label,double Value,const TCHAR* Unit,int32 Digits=0,bool Lower=false,bool Core=true,int32 Tone=0)
        {Result.Add({FName(Key),Label,Unit,Value,Digits,Lower,Core,Tone});};
    auto AddField=[&](const ColdSteelDetail::FField& Field,double Value,int32 Digits=0,bool Lower=false,bool Core=true,int32 Tone=0)
        {Add(Field.Id,Field.Label,Value,Field.Unit,Digits,Lower,Core,Tone);};
    if(G&&G->Weapon(Item.Definition))
    {
        auto S=G->CalculateItem(Item,G->Installed(Item));
        ColdSteelWeaponStats::ApplyFirearmEquipmentHandling(S,Model,&Item);
        const auto Damage=ColdSteelWeaponStats::DamageParts(Item,Model,S);
        AddField(ColdSteelDetail::Fields::Damage,Damage.Total(),2);
        AddField(ColdSteelDetail::Fields::BasePhysical,Damage.BasePhysical,2,false,false);
        if(Damage.AddedPhysical>0)AddField(ColdSteelDetail::Fields::AddedPhysical,Damage.AddedPhysical,2,false,false);
        if(Damage.AddedMagic>0)AddField(ColdSteelDetail::Fields::AddedMagic,Damage.AddedMagic,2,false,false);
        AddField(S.BurstCount>1?ColdSteelDetail::Fields::BurstInterval:ColdSteelDetail::Fields::AttackInterval,ColdSteelWeaponStats::Interval(&Item,Model,S.Interval)*1000,0,true);
        AddField(ColdSteelDetail::Fields::Reload,ColdSteelWeaponStats::Reload(&Item,Model,S.Reload),2,true);
        AddField(ColdSteelDetail::Fields::Capacity,S.Capacity);
        AddField(ColdSteelDetail::Fields::ADS,S.ADS*1000*(Model?Model->ADSTimeMultiplier():1.),0,true,false);
        if(Item.Definition==TEXT("ue_rsh12"))Add(TEXT("equip_speed_bonus"),ColdSteelWeaponText::EquipSpeedBonus,S.EquipSpeedBonus*100.,TEXT("%"),0,false,false);
        AddField(ColdSteelDetail::Fields::EmptyReload,ColdSteelWeaponStats::Reload(&Item,Model,S.EmptyReload),2,true);
        AddField(ColdSteelDetail::Fields::RecoilIndex,S.Recoil,1,true,false);
        AddField(ColdSteelDetail::Fields::Stability,S.Handling.Stability,1,false,false);
        AddField(ColdSteelDetail::Fields::EffectiveRange,S.Range,2);
        // 自带护甲穿透（innate_armor_penetration）不进核心对比行，作为次要指标展示。
        if(const double InnatePenetration=ColdSteelInventory::Number(Item,TEXT("innate_armor_penetration"))+S.FirearmArmorPenetration;InnatePenetration>0)
            Add(TEXT("armor_penetration"),TEXT("护甲穿透"),FMath::Min(InnatePenetration,1.)*100,TEXT("%"),0,false,false);
        if(const double CritBonus=ColdSteelInventory::Number(Item,TEXT("critDamageBonus"))+S.FirearmCriticalDamageBonus;CritBonus>0.)
            Add(TEXT("firearm_crit_damage"),TEXT("暴击伤害"),CritBonus*100.,TEXT("%"),0,false,false);
        // 自带要害伤害加成（innate_weakpoint_percent）同样是次要指标。
        if(const double InnateWeakpoint=ColdSteelInventory::Number(Item,TEXT("innate_weakpoint_percent"));InnateWeakpoint>0)
            Add(TEXT("weakpoint_damage"),TEXT("要害伤害"),InnateWeakpoint*100,TEXT("%"),0,false,false);
    }
    else if(ColdSteelInventory::IsBow(Item))
    {
        const auto Bow=ColdSteelBow::Evaluate(Item,Model);const auto& Damage=Bow.Damage;
        AddField(ColdSteelDetail::Fields::Damage,Damage.Total(),2);
        AddField(ColdSteelDetail::Fields::DrawTime,Bow.Draw,2,true);
        Add(TEXT("draw_speed_bonus"),TEXT("拉弓速度加成"),Bow.DrawSpeedBonus*100.,TEXT("%"),1,false,false);
        AddField(ColdSteelDetail::Fields::RhythmWindow,Bow.RhythmWindow,2,false,false);
        AddField(ColdSteelDetail::Fields::NockTime,Bow.Nock,2,true);
        AddField(ColdSteelDetail::Fields::EffectiveRange,Bow.Range,2);
        AddField(ColdSteelDetail::Fields::ProjectileSpeed,Bow.Speed,2,false,false);
        Add(TEXT("bow_stamina"),ColdSteelWeaponText::StaminaCost,Bow.Stamina,TEXT(""),2,true,false);
        AddField(ColdSteelDetail::Fields::BowChargeStamina,Bow.ChargeStamina,2,true,false);
        Add(TEXT("bow_sway"),ColdSteelWeaponText::Sway,Bow.Sway,TEXT(""),2,true,false);
        AddField(ColdSteelDetail::Fields::ADS,Bow.ADS*1000*(Model?Model->ADSTimeMultiplier():1.),0,true,false);
        AddField(ColdSteelDetail::Fields::BasePhysical,Damage.BasePhysical,2,false,false);
        if(Damage.AddedPhysical>0)AddField(ColdSteelDetail::Fields::AddedPhysical,Damage.AddedPhysical,2,false,false);
        if(Damage.AddedMagic>0)AddField(ColdSteelDetail::Fields::AddedMagic,Damage.AddedMagic,2,false,false);
    }
    else if(ColdSteelInventory::IsTwoHandedSword(Item)&&!PojunGrip::Installed(Item))
    {
        const auto S=ColdSteelMelee::Evaluate(Item,Model);
        const bool OverheadFinisher=ColdSteelModularSword::UsesOverheadFinisher(Item);
        const bool RisingDragon=ColdSteelModularSword::UsesRisingDragonFinisher(Item);
        AddField(ColdSteelDetail::Fields::Damage,S.Damage,2);
        Add(TEXT("combo_second_damage"),TEXT("三连击第二段伤害"),S.ComboSecondDamage,TEXT(""),2,false,false);
        AddField(ColdSteelDetail::Fields::BasePhysical,S.DamageParts.BasePhysical,2,false,false);
        if(S.DamageParts.AddedPhysical>0)AddField(ColdSteelDetail::Fields::AddedPhysical,S.DamageParts.AddedPhysical,2,false,false);
        if(S.DamageParts.AddedMagic>0)AddField(ColdSteelDetail::Fields::AddedMagic,S.DamageParts.AddedMagic,2,false,false);
        if(S.Modifiers.SkillCooldown!=1)Add(TEXT("rune_skill_cooldown"),TEXT("所有技能冷却倍率"),S.Modifiers.SkillCooldown,TEXT("×"),2,true,false);
        if(S.Modifiers.MartialCooldown!=1)Add(TEXT("martial_cooldown"),TEXT("武技冷却倍率"),S.Modifiers.MartialCooldown,TEXT("×"),2,true,false);
        if(S.Modifiers.MagicCooldown!=1)Add(TEXT("rune_magic_cooldown"),TEXT("魔法技能冷却倍率"),S.Modifiers.MagicCooldown,TEXT("×"),2,true,false);
        if(S.Modifiers.MagicDamage!=1)Add(TEXT("rune_magic_mult"),TEXT("魔法伤害倍率"),S.Modifiers.MagicDamage,TEXT("×"),2,false,false);
        if(S.Modifiers.MagicCost!=1)Add(TEXT("rune_magic_cost"),ColdSteelWeaponText::MagicCostMultiplier,S.Modifiers.MagicCost,TEXT("×"),2,true,false);
        Add(TEXT("ballast_heavy_mult"),TEXT("重击伤害倍率"),S.HeavyMultiplier,TEXT("×"),2,false,false);
        Add(TEXT("heavy_charge_speed_bonus"),TEXT("重击蓄力速度加成"),S.HeavyChargeSpeedBonus*100.,TEXT("%"),0,false,false);
        Add(TEXT("heavy_charge_seconds"),TEXT("重击蓄力时间"),S.HeavyChargeSeconds,TEXT(" s"),2,true,false);
        Add(TEXT("heavy_toughness"),TEXT("重击韧性伤害倍率"),S.Modifiers.HeavyToughnessMultiplier(),TEXT("×"),2,false,false);
        if(S.KnockbackCM>0)Add(TEXT("melee_knockback"),TEXT("攻击击退距离"),S.KnockbackCM,TEXT(" cm"),1,false,false);
        Add(TEXT("quick_combat_damage_mult"),TEXT("快速近战伤害倍率"),S.QuickCombat.DamageMultiplier,TEXT("×"),2,false,false);
        Add(TEXT("quick_combat_damage"),TEXT("快速近战伤害"),S.QuickCombat.Damage,TEXT(""),2,false,false);
        Add(TEXT("quick_combat_knockback"),TEXT("快速近战击退距离"),S.QuickCombat.KnockbackCM,TEXT(" cm"),1,false,false);
        Add(TEXT("quick_combat_toughness"),TEXT("快速近战韧性伤害倍率"),S.QuickCombat.ToughnessMultiplier,TEXT("×"),2,false,false);
        Add(TEXT("quick_combat_bleed"),ColdSteelWeaponText::QuickCombatBleed,S.QuickCombat.BleedChance*100,TEXT("%"),0,false,false);
        Add(TEXT("parry_seconds"),TEXT("弹反判定时间"),S.ParrySeconds,TEXT(" s"),2,false,false);
        Add(TEXT("cloven_seconds"),ColdSteelWeaponText::ParryClovenKeep,S.Modifiers.ClovenSeconds,TEXT(" s"),1,false,false);
        Add(TEXT("cloven_physical"),ColdSteelWeaponText::ClovenPhysicalDamage,(S.Modifiers.ClovenPhysical-1)*100,TEXT("%"),0,false,false);
        Add(TEXT("cloven_toughness"),ColdSteelWeaponText::ClovenToughnessDamage,(S.Modifiers.ClovenToughness-1)*100,TEXT("%"),0,false,false);
        Add(TEXT("combo_third_damage"),TEXT("三连击第三段伤害"),S.ComboThirdDamage,TEXT(""),2,false,false);
        Add(TEXT("combo_third_toughness"),RisingDragon?TEXT("第三段升龙韧性伤害倍率"):OverheadFinisher?TEXT("第三段竖劈韧性伤害倍率"):TEXT("第三段突刺韧性伤害倍率"),S.Modifiers.ThirdThrustToughnessMultiplier(),TEXT("×"),2,false,false);
        AddField(ColdSteelDetail::Fields::AttackInterval,S.AttackSeconds*1000,0,true);
        Add(TEXT("melee_stamina"),ColdSteelWeaponText::StaminaCost,S.AttackStamina,TEXT(""),2,true);
        AddField(ColdSteelDetail::Fields::BlockStaminaCost,S.BlockStamina,2,true,false);
        AddField(ColdSteelDetail::Fields::AttackDistance,S.ThrustReach/100,2);
        AddField(ColdSteelDetail::Fields::BlockReduction,S.BlockReduction*100,2);
        Add(TEXT("hit_reaction"),TEXT("命中硬直时间倍率"),S.Modifiers.HitReaction,TEXT("×"),2,false,false);
        Add(TEXT("toughness_damage"),ColdSteelWeaponText::ToughnessMultiplier,S.Modifiers.ToughnessDamage,TEXT("×"),2,false,false);
        Add(TEXT("melee_armor_penetration"),TEXT("改造物理防御穿透"),S.Modifiers.PhysicalArmorPenetration*100,TEXT("%"),0,false,false);
        if(!FMath::IsNearlyZero(S.Modifiers.MeleeCriticalChanceAdd))
            Add(TEXT("melee_critical_chance"),TEXT("近战暴击率加成"),S.Modifiers.MeleeCriticalChanceAdd,TEXT("%"),0,false,false);
        if(!FMath::IsNearlyZero(S.Modifiers.MeleeCriticalDamageBonus))
            Add(TEXT("melee_critical_damage"),TEXT("近战暴击伤害加成"),S.Modifiers.MeleeCriticalDamageBonus*100.,TEXT("%"),0,false,false);
    }
    else if(PojunGrip::UsesHammerMotion(Item))
    {
        const auto S=ColdSteelTool::Evaluate(Item,Model);
        AddField(ColdSteelDetail::Fields::Damage,S.Damage.Total(),2);
        AddField(ColdSteelDetail::Fields::AttackInterval,S.SwingSeconds*1000,0,true);
        Add(TEXT("melee_stamina"),ColdSteelWeaponText::StaminaCost,S.StaminaCost,TEXT(""),2,true);
        if(!FMath::IsNearlyEqual(S.HeavyReleaseStaminaCost,S.StaminaCost))
            Add(TEXT("heavy_release_stamina"),TEXT("重击出手体力消耗"),S.HeavyReleaseStaminaCost,TEXT(""),2,true,false);
        AddField(ColdSteelDetail::Fields::AttackDistance,S.CombatReachCM/100,2);
        Add(TEXT("toughness_damage"),ColdSteelWeaponText::ToughnessMultiplier,S.ToughnessDamage,TEXT("×"),2,false,false);
        if(!FMath::IsNearlyZero(S.HeavyChargeSpeedBonus))Add(TEXT("heavy_charge_speed_bonus"),TEXT("重击蓄力速度加成"),S.HeavyChargeSpeedBonus*100.,TEXT("%"),0,false,false);
        if(G){const auto Rune=G->Calculate(Item.Definition,G->Installed(Item)).Melee;
            if(!FMath::IsNearlyZero(Rune.PhysicalAttackAdd))Add(TEXT("physical_attack_add"),TEXT("改造物理攻击力"),Rune.PhysicalAttackAdd,TEXT(""),0,false,false);
            if(Rune.PhysicalArmorPenetration>0.)Add(TEXT("melee_armor_penetration"),TEXT("改造物理防御穿透"),Rune.PhysicalArmorPenetration*100.,TEXT("%"),0,false,false);
            if(Rune.SkillCooldown!=1)Add(TEXT("rune_skill_cooldown"),TEXT("所有技能冷却倍率"),Rune.SkillCooldown,TEXT("×"),2,true,false);
            if(Rune.MartialCooldown!=1)Add(TEXT("martial_cooldown"),TEXT("武技冷却倍率"),Rune.MartialCooldown,TEXT("×"),2,true,false);}
    }
    else if(ColdSteelInventory::IsOneHandedMelee(Item))
    {
        // 单手刀不逐项补列每个派生值：直接属性读同一份近战评估。
        // 距离取 BaseReach：弯刀组件直接用 BaseReach 做命中范围，不走剑类的
        // ScaledReach（×2）扩展；用 SlashReach 会把 220 cm 报成 440 cm。
        const auto S=ColdSteelMelee::Evaluate(Item,Model);
        AddField(ColdSteelDetail::Fields::Damage,S.Damage,2);
        AddField(ColdSteelDetail::Fields::AttackInterval,S.AttackSeconds*1000,0,true);
        Add(TEXT("melee_stamina"),ColdSteelWeaponText::StaminaCost,S.AttackStamina,TEXT(""),2,true);
        AddField(ColdSteelDetail::Fields::AttackDistance,S.BaseReach/100,2);
    }
    else if(ColdSteelInventory::IsFishingRod(Item))
    {
        Add(TEXT("rod_length"),TEXT("竿长"),ColdSteelInventory::Number(Item,TEXT("rod_length_cm"),228)/100.,TEXT(" m"),2,false,false);
    }
    else if(ColdSteelInventory::IsEquippedProductionTool(Item))
    {
        // Same metric keys as the swords so the core grid and equipment comparison read alike;
        // only values that genuinely apply to a single-swing production tool are listed.
        // 改造实值走工具评估入口：摘要、提示栏正文与工作台总览读同一份结果。
        const auto S=ColdSteelTool::Evaluate(Item,Model);
        AddField(ColdSteelDetail::Fields::Damage,S.Damage.Total(),2);
        AddField(ColdSteelDetail::Fields::BasePhysical,S.Damage.BasePhysical,2,false,false);
        if(S.Damage.AddedPhysical>0)AddField(ColdSteelDetail::Fields::AddedPhysical,S.Damage.AddedPhysical,2,false,false);
        if(S.Damage.AddedMagic>0)AddField(ColdSteelDetail::Fields::AddedMagic,S.Damage.AddedMagic,2,false,false);
        AddField(ColdSteelDetail::Fields::AttackInterval,S.SwingSeconds*1000,0,true);
        // A tool swing spends the harvest cost whether it hits a tree, rock or enemy.
        Add(TEXT("melee_stamina"),ColdSteelWeaponText::StaminaCost,S.StaminaCost,TEXT(""),2,true);
        AddField(ColdSteelDetail::Fields::AttackDistance,S.CombatReachCM/100,2);
        {
            Add(TEXT("harvest_yield"),ColdSteelWeaponText::HarvestYieldMultiplier,S.HarvestYield,TEXT("×"),2,false,false);
            // Trees and rocks both settle on health (2026-09-30 rocks unified): expose per-swing damage only.
            Add(TEXT("harvest_damage"),ColdSteelInventory::Text(Item,TEXT("tool_kind"))==TEXT("pickaxe")?TEXT("采矿伤害"):TEXT("伐木伤害"),
                ProductionTreeHealth::StrikeDamage(S),TEXT(" / 挥"),2,false,false);
            Add(TEXT("harvest_reach"),ColdSteelWeaponText::HarvestDistance,S.HarvestReachCM/100,TEXT(" m"),2,false,false);
            if(S.HarvestRadiusCM>0)Add(TEXT("harvest_radius"),ColdSteelWeaponText::HarvestRadius,S.HarvestRadiusCM,TEXT(" cm"),0,false,false);
            if(S.BonusHarvestChance>0)Add(TEXT("bonus_harvest"),TEXT("额外产出几率"),S.BonusHarvestChance*100,TEXT("%"),0,false,false);
        }
    }
    else if(ColdSteelInventory::IsShield(Item))
    {
        const FShieldStats Shield=ColdSteelShield::Evaluate(Item,Model);
        const double BlockReductionPct=FMath::Clamp((1.-RuneSwordGuardTuning::DamageTakenRatio)+Shield.Modifiers.BlockReductionAdd,0.,0.95)*100.;
        const double BlockStamina=RuneSwordGuardTuning::BlockStamina*Shield.GuardStaminaMultiplier*(Model?Model->SetEffect(TEXT("actionStaminaCost")):1.);
        const double ParrySeconds=RuneSwordGuardTuning::ParrySeconds*Shield.ParryWindowMultiplier;
        const double GuardMovePct=FMath::Clamp(RuneSwordGuardTuning::MoveMultiplier*Shield.Modifiers.GuardMoveSpeed,0.2,1.0)*100.;
        Add(ColdSteelDetail::Fields::Defense.Id,ColdSteelWeaponText::PhysicalDefense,Shield.PhysicalDefense,TEXT(""),0,false,true,0);
        if(Shield.MagicDefense>0.||Shield.BaseMagicDefense>0.)
            Add(ColdSteelDetail::Fields::MagicDefense.Id,ColdSteelWeaponText::MagicDefense,Shield.MagicDefense,TEXT(""),0,false,true,0);
        AddField(ColdSteelDetail::Fields::ShieldBlockReduction,BlockReductionPct,0,false,true,0);
        AddField(ColdSteelDetail::Fields::ShieldBlockStamina,BlockStamina,2,true,true,0);
        AddField(ColdSteelDetail::Fields::ShieldParrySeconds,ParrySeconds,3,false,true,0);
        AddField(ColdSteelDetail::Fields::ShieldGuardMoveSpeed,GuardMovePct,0,false,true,0);
        // Secondary comparable shield metrics (comparison only; non-core hover traits are curated in SummaryPreview).
        AddField(ColdSteelDetail::Fields::ShieldGuardRaiseSpeed,(Shield.Modifiers.GuardRaiseSpeed-1.)*100.,0,false,false,0);
        AddField(ColdSteelDetail::Fields::ShieldParryStunSeconds,RuneSwordGuardTuning::ParryStunSeconds*Shield.ParryStunMultiplier,2,false,false,0);
        if(Shield.Modifiers.PhysicalDamageReduction>0.)Add(TEXT("shield_opt:phys_dr"),TEXT("物理伤害减免"),Shield.Modifiers.PhysicalDamageReduction*100.,TEXT("%"),0,false,false);
        if(Shield.Modifiers.MagicDamageReduction>0.)Add(TEXT("shield_opt:magic_dr"),TEXT("魔法伤害减免"),Shield.Modifiers.MagicDamageReduction*100.,TEXT("%"),0,false,false);
        if(Shield.Modifiers.RangedDamageReduction>0.)Add(TEXT("shield_opt:ranged_dr"),TEXT("远程伤害减免"),Shield.Modifiers.RangedDamageReduction*100.,TEXT("%"),0,false,false);
        if(!FMath::IsNearlyEqual(Shield.Modifiers.GuardRangedStamina,1.))Add(TEXT("shield_opt:guard_ranged_stamina"),TEXT("防御远程体力消耗"),(Shield.Modifiers.GuardRangedStamina-1.)*100.,TEXT("%"),0,true,false);
        if(!FMath::IsNearlyEqual(Shield.Modifiers.GuardMagicStamina,1.))Add(TEXT("shield_opt:guard_magic_stamina"),TEXT("防御魔法体力消耗"),(Shield.Modifiers.GuardMagicStamina-1.)*100.,TEXT("%"),0,true,false);
        if(Shield.Modifiers.GuardMeleeReflectRatio>0.)Add(TEXT("shield_opt:melee_reflect"),TEXT("防御时返还近战伤害"),Shield.Modifiers.GuardMeleeReflectRatio*100.,TEXT("%"),0,false,false);
        if(!FMath::IsNearlyEqual(Shield.Modifiers.SkillDamage,1.))Add(TEXT("shield_opt:skill_damage"),TEXT("盾系武技伤害"),(Shield.Modifiers.SkillDamage-1.)*100.,TEXT("%"),0,false,false);
        if(!FMath::IsNearlyEqual(Shield.Modifiers.NonThrowSkillDamage,1.))Add(TEXT("shield_opt:non_throw_skill_damage"),TEXT("非飞盾盾系武技伤害"),(Shield.Modifiers.NonThrowSkillDamage-1.)*100.,TEXT("%"),0,false,false);
        if(!FMath::IsNearlyEqual(Shield.Modifiers.SlamDamage,1.))Add(TEXT("shield_opt:slam_damage"),TEXT("盾牌猛击伤害"),(Shield.Modifiers.SlamDamage-1.)*100.,TEXT("%"),0,false,false);
        if(!FMath::IsNearlyEqual(Shield.Modifiers.ThrowDamage,1.))Add(TEXT("shield_opt:throw_damage"),TEXT("复仇飞盾伤害"),(Shield.Modifiers.ThrowDamage-1.)*100.,TEXT("%"),0,false,false);
        if(!FMath::IsNearlyEqual(Shield.Modifiers.BashKnockback,1.))Add(TEXT("shield_opt:bash_knockback"),TEXT("盾击击退"),(Shield.Modifiers.BashKnockback-1.)*100.,TEXT("%"),0,false,false);
        if(!FMath::IsNearlyEqual(Shield.Modifiers.ActionStamina,1.))Add(TEXT("shield_opt:action_stamina"),TEXT("所有动作体力消耗"),(Shield.Modifiers.ActionStamina-1.)*100.,TEXT("%"),0,true,false);
        if(!FMath::IsNearlyEqual(Shield.Modifiers.MartialCooldown,1.))Add(TEXT("shield_opt:martial_cooldown"),TEXT("所有武技冷却时间"),(Shield.Modifiers.MartialCooldown-1.)*100.,TEXT("%"),0,true,false);
        if(!FMath::IsNearlyEqual(Shield.Modifiers.SkillCooldown,1.))Add(TEXT("shield_opt:skill_cooldown"),TEXT("盾系武技冷却时间"),(Shield.Modifiers.SkillCooldown-1.)*100.,TEXT("%"),0,true,false);
        if(!FMath::IsNearlyEqual(Shield.Modifiers.ShieldThrowCooldown,1.))Add(TEXT("shield_opt:throw_cooldown"),TEXT("复仇飞盾冷却时间"),(Shield.Modifiers.ShieldThrowCooldown-1.)*100.,TEXT("%"),0,true,false);
        if(!FMath::IsNearlyEqual(Shield.Modifiers.FirearmRecoil,1.))Add(TEXT("shield_opt:firearm_recoil"),TEXT("主手持枪后坐力"),(Shield.Modifiers.FirearmRecoil-1.)*100.,TEXT("%"),0,true,false);
        if(!FMath::IsNearlyZero(Shield.Modifiers.FirearmStabilityBonus))Add(TEXT("shield_opt:firearm_stability"),TEXT("主手持枪稳定性"),Shield.Modifiers.FirearmStabilityBonus*100.,TEXT("%"),0,false,false);
        if(!FMath::IsNearlyEqual(Shield.Modifiers.FirearmReloadSpeed,1.))Add(TEXT("shield_opt:firearm_reload"),TEXT("主手持枪换弹速度"),(Shield.Modifiers.FirearmReloadSpeed-1.)*100.,TEXT("%"),0,false,false);
    }
    else if(Item.Definition==TEXT("ue_alchemy_spellbook"))
    {
        if(Model)AddField(ColdSteelDetail::Fields::EquipmentMagicAttack,Model->ItemMagicAttack(Item),2,false,true,1);
    }
    else if(ColdSteelInventory::Text(Item,TEXT("weaponType"))==TEXT("staff"))
    {
        const auto Damage=ColdSteelWeaponStats::DamageParts(Item,Model,3);
        AddField(ColdSteelDetail::Fields::Damage,Damage.Total(),2);
        if(Model)AddField(ColdSteelDetail::Fields::EquipmentMagicAttack,Model->ItemMagicAttack(Item),2,false,true,1);
        AddField(ColdSteelDetail::Fields::BasePhysical,Damage.BasePhysical,2,false,false);
        if(Damage.AddedPhysical>0)AddField(ColdSteelDetail::Fields::AddedPhysical,Damage.AddedPhysical,2,false,false);
        if(Damage.AddedMagic>0)AddField(ColdSteelDetail::Fields::AddedMagic,Damage.AddedMagic,2,false,false);
        AddField(ColdSteelDetail::Fields::AttackInterval,ColdSteelWeaponStats::Interval(&Item,Model,.5)*1000,0,true);
    }
    if(Model&&!ColdSteelInventory::IsShield(Item))
    {
        const auto* E=Model->GetGameInstance()->GetSubsystem<UColdSteelEnhancementSystem>();
        if(E&&E->Defense(Item)>0)AddField(ColdSteelDetail::Fields::Defense,E->Defense(Item),2,false,true,1);
        // 魔法防御只在装备声明了 magicBase/magicPerEnhance 时出现，与主卡同源。
        if(E&&E->MagicDefense(Item)>0)AddField(ColdSteelDetail::Fields::MagicDefense,E->MagicDefense(Item),2,false,true,1);
    }
    if(const auto Data=CombatItemFormula::ReadOnly(Item))
    {
        const TSharedPtr<FJsonObject>* Bonus=nullptr;
        if(Data->TryGetObjectField(TEXT("bonusStats"),Bonus)&&*Bonus)
        {
            const TSharedPtr<FJsonObject>* PerEnhance=nullptr;
            Data->TryGetObjectField(TEXT("bonusPerEnhance"),PerEnhance);
            const double BonusLevel=CombatItemFormula::EquipmentEnhancementLevel(Data);
            const bool bBelt=ColdSteelInventory::Text(Item,TEXT("equipSlot"))==TEXT("belt");
            const double TailorMul=1.;
            const TPair<const TCHAR*,const TCHAR*> Fields[]={{TEXT("str"),TEXT("力量")},{TEXT("dex"),TEXT("敏捷")},{TEXT("int"),TEXT("智力")},{TEXT("con"),TEXT("体质")},{TEXT("wis"),TEXT("精神")},{TEXT("luck"),TEXT("幸运")},{TEXT("atk"),TEXT("物理攻击")},{TEXT("matk"),TEXT("魔法攻击")},{TEXT("maxHp"),TEXT("最大生命")},{TEXT("maxHpPercent"),TEXT("最大生命")},{TEXT("maxMp"),TEXT("最大魔法")},{TEXT("maxMpPercent"),TEXT("最大魔法")},{TEXT("crit"),TEXT("暴击率")},{TEXT("critDamageBonus"),TEXT("暴击伤害")},{TEXT("critRes"),TEXT("暴击抵抗")},{TEXT("stunResist"),TEXT("眩晕抵抗")},{TEXT("meleeDamagePercent"),TEXT("近战物理攻击")},{TEXT("meleeAttackSpeed"),TEXT("近战攻击速度")},{TEXT("meleeStaminaCost"),TEXT("近战体力消耗")},{TEXT("moveSpeedPercent"),TEXT("移动速度")},{TEXT("reloadSpeed"),TEXT("换弹速度")},{TEXT("firearmRecoilPercent"),TEXT("枪械后坐力")},{TEXT("firearmStabilityPercent"),TEXT("枪械稳定性")},{TEXT("bowNockSpeed"),TEXT("搭箭速度")},{TEXT("bowDrawSpeed"),TEXT("拉弓速度")},{TEXT("adsPercent"),TEXT("ADS 瞄准时间")},{TEXT("sprintStaminaCost"),TEXT("奔跑体力消耗")},{TEXT("magicAttackPercent"),TEXT("魔法攻击力")},{TEXT("castRangePercent"),TEXT("施法距离")},{TEXT("castSpeedPercent"),TEXT("施法速度")},{TEXT("magicCooldownPercent"),TEXT("魔法冷却")},{TEXT("magicCostPercent"),TEXT("魔法消耗")}};
            for(const auto& Field:Fields)
            {
                double Value=0,PerLevel=0;(*Bonus)->TryGetNumberField(Field.Key,Value);
                if(PerEnhance&&*PerEnhance)(*PerEnhance)->TryGetNumberField(Field.Key,PerLevel);
                const double EnhScale=(bBelt&&PerLevel!=0.&&TailorMul>1.)?TailorMul:1.;
                Value=(Value+PerLevel*BonusLevel)*EnhScale;
                if(Value!=0)
                {
                    const bool Percent=FCString::Strcmp(Field.Key,TEXT("firearmRecoilPercent"))==0||FCString::Strcmp(Field.Key,TEXT("firearmStabilityPercent"))==0||FCString::Strcmp(Field.Key,TEXT("crit"))==0||FCString::Strcmp(Field.Key,TEXT("critDamageBonus"))==0||FCString::Strcmp(Field.Key,TEXT("critRes"))==0||FCString::Strcmp(Field.Key,TEXT("stunResist"))==0||FCString::Strcmp(Field.Key,TEXT("meleeAttackSpeed"))==0||FCString::Strcmp(Field.Key,TEXT("meleeStaminaCost"))==0||FCString::Strcmp(Field.Key,TEXT("maxHpPercent"))==0||FCString::Strcmp(Field.Key,TEXT("maxMpPercent"))==0||FCString::Strcmp(Field.Key,TEXT("meleeDamagePercent"))==0||FCString::Strcmp(Field.Key,TEXT("moveSpeedPercent"))==0||FCString::Strcmp(Field.Key,TEXT("reloadSpeed"))==0||FCString::Strcmp(Field.Key,TEXT("bowNockSpeed"))==0||FCString::Strcmp(Field.Key,TEXT("bowDrawSpeed"))==0||FCString::Strcmp(Field.Key,TEXT("adsPercent"))==0||FCString::Strcmp(Field.Key,TEXT("sprintStaminaCost"))==0||FCString::Strcmp(Field.Key,TEXT("magicAttackPercent"))==0||FCString::Strcmp(Field.Key,TEXT("castRangePercent"))==0||FCString::Strcmp(Field.Key,TEXT("castSpeedPercent"))==0||FCString::Strcmp(Field.Key,TEXT("magicCooldownPercent"))==0||FCString::Strcmp(Field.Key,TEXT("magicCostPercent"))==0;
                    const bool PointPercent=FCString::Strcmp(Field.Key,TEXT("crit"))==0||FCString::Strcmp(Field.Key,TEXT("critRes"))==0||FCString::Strcmp(Field.Key,TEXT("stunResist"))==0;
                    const bool LowerBetter=FCString::Strcmp(Field.Key,TEXT("firearmRecoilPercent"))==0||FCString::Strcmp(Field.Key,TEXT("meleeStaminaCost"))==0||FCString::Strcmp(Field.Key,TEXT("adsPercent"))==0||FCString::Strcmp(Field.Key,TEXT("sprintStaminaCost"))==0||FCString::Strcmp(Field.Key,TEXT("magicCooldownPercent"))==0||FCString::Strcmp(Field.Key,TEXT("magicCostPercent"))==0;
                    const int32 Tone=Value<0?(LowerBetter?1:-1):(LowerBetter?-1:1);
                    Add(*(FString(TEXT("bonus:"))+Field.Key),Field.Value,Value*(Percent&&!PointPercent?100.:1.),Percent?TEXT("%"):TEXT(""),2,LowerBetter,true,Tone);
                }
            }
        }
    }
    return Result;
}

/**
 * 盾系列悬停缩略特性预览（见 Docs/UI/shield-tooltip-summary-standard-20261206.md）：
 * 只呈现核心 6 格之外的非默认特性；正向特性在上、减益代价在下且绝不截断；上限 6 行。
 */
void BuildShieldSummaryPreview(const FColdSteelItem& Item,UColdSteelStatusModel* Model,UGunsmithSystem* G,const TArray<FMetric>& Values,TArray<FColdSteelTooltipRow>& Out)
{
    Out.Reset();
    const FShieldStats Shield=ColdSteelShield::Evaluate(Item,Model);
    const FShieldModifiers& M=Shield.Modifiers;
    int32 InstalledSlots=0,TotalSlots=0;
    if(G&&G->IsShield(Item.Definition))
    {
        const TArray<FString> Slots=G->Slots(Item.Definition);
        TotalSlots=Slots.Num();
        const FGunsmithParts Parts=G->Installed(Item);
        for(const FString& Slot:Slots)
            if(const FString* Id=Parts.Find(Slot);Id&&G->Option(Item.Definition,Slot,*Id))++InstalledSlots;
    }

    TArray<FColdSteelTooltipRow> Gains,Drawbacks;
    auto Push=[&](const FString& Label,const FString& Value,int32 Tone,bool bInline=false)
    {
        FColdSteelTooltipRow Row{Label,Value,Tone,false};
        Row.bInlineStatModifier=bInline;
        (Tone<0?Drawbacks:Gains).Add(MoveTemp(Row));
    };
    auto PushSignedPct=[&](const TCHAR* Label,double Pct,bool LowerBetter)
    {
        if(FMath::Abs(Pct)<0.05)return;
        const FString Text=(Pct>0.?TEXT("+"):TEXT(""))+Format(Pct,0)+TEXT("%");
        const int32 Tone=(Pct>0.)!=LowerBetter?1:-1;
        Push(Label,Text,Tone);
    };

    // 1. 常驻减伤
    if(M.PhysicalDamageReduction>0.)PushSignedPct(TEXT("物理伤害减免"),M.PhysicalDamageReduction*100.,false);
    if(M.MagicDamageReduction>0.)PushSignedPct(TEXT("魔法伤害减免"),M.MagicDamageReduction*100.,false);
    if(M.RangedDamageReduction>0.)PushSignedPct(TEXT("远程伤害减免"),M.RangedDamageReduction*100.,false);

    // 2. 签名反制与协同（主手枪械收益项合并为单行，负面项拆出绝不掩盖）
    if(M.GuardMeleeReflectRatio>0.)Push(TEXT("防御时返还近战伤害"),Format(M.GuardMeleeReflectRatio*100.,0)+TEXT("%"),1,true);
    {
        TArray<FString> GunParts;
        const double RecoilPct=(M.FirearmRecoil-1.)*100.;
        if(RecoilPct<-0.05)GunParts.Add(TEXT("后坐")+Format(RecoilPct,0)+TEXT("%"));
        else if(RecoilPct>0.05)PushSignedPct(TEXT("主手持枪后坐力"),RecoilPct,true);
        const double StabPct=M.FirearmStabilityBonus*100.;
        if(StabPct>0.05)GunParts.Add(TEXT("稳定+")+Format(StabPct,0)+TEXT("%"));
        else if(StabPct<-0.05)PushSignedPct(TEXT("主手持枪稳定性"),StabPct,false);
        const double ReloadPct=(M.FirearmReloadSpeed-1.)*100.;
        if(ReloadPct>0.05)GunParts.Add(TEXT("换弹+")+Format(ReloadPct,0)+TEXT("%"));
        else if(ReloadPct<-0.05)PushSignedPct(TEXT("主手持枪换弹速度"),ReloadPct,false);
        if(M.bNotchedRim)GunParts.Add(TEXT("架枪"));
        if(!GunParts.IsEmpty())
            Push(TEXT("主手持枪协同"),FString::Join(GunParts,TEXT(" · ")),1,true);
    }

    // 2b. 流血触发（三连同参合并为单行「旋刃流血」，其余单独显示）
    const bool bThrowBleed=M.ThrowBleedChance>0.&&M.ThrowBleedStacks>0;
    const bool bSlamBleed=M.SlamBleedChance>0.&&M.SlamBleedStacks>0;
    const bool bBashBleed=M.BashBleedChance>0.&&M.BashBleedStacks>0;
    const double ThrowSec=M.ThrowBleedSeconds>0.?M.ThrowBleedSeconds:5.;
    const double SlamSec=M.SlamBleedSeconds>0.?M.SlamBleedSeconds:5.;
    const double BashSec=M.BashBleedSeconds>0.?M.BashBleedSeconds:5.;
    if(bThrowBleed&&bSlamBleed&&bBashBleed&&
       FMath::IsNearlyEqual(M.SlamBleedChance,M.BashBleedChance)&&
       M.ThrowBleedStacks==M.SlamBleedStacks&&M.SlamBleedStacks==M.BashBleedStacks&&
       FMath::IsNearlyEqual(ThrowSec,SlamSec)&&FMath::IsNearlyEqual(SlamSec,BashSec))
    {
        Push(TEXT("旋刃流血"),FString::Printf(TEXT("飞盾 %s%% · 猛击/盾击 %s%%（%d层/%ss）"),
            *Format(M.ThrowBleedChance*100.,0),*Format(M.SlamBleedChance*100.,0),M.ThrowBleedStacks,*Format(ThrowSec,0)),1,true);
    }
    else
    {
        if(bThrowBleed)Push(TEXT("飞盾流血"),FString::Printf(TEXT("%s%% · %d层/%ss"),*Format(M.ThrowBleedChance*100.,0),M.ThrowBleedStacks,*Format(ThrowSec,0)),1,true);
        if(bSlamBleed&&bBashBleed&&FMath::IsNearlyEqual(M.SlamBleedChance,M.BashBleedChance)&&M.SlamBleedStacks==M.BashBleedStacks&&FMath::IsNearlyEqual(SlamSec,BashSec))
            Push(TEXT("猛击/盾击流血"),FString::Printf(TEXT("%s%% · %d层/%ss"),*Format(M.SlamBleedChance*100.,0),M.SlamBleedStacks,*Format(SlamSec,0)),1,true);
        else
        {
            if(bSlamBleed)Push(TEXT("猛击流血"),FString::Printf(TEXT("%s%% · %d层/%ss"),*Format(M.SlamBleedChance*100.,0),M.SlamBleedStacks,*Format(SlamSec,0)),1,true);
            if(bBashBleed)Push(TEXT("盾击流血"),FString::Printf(TEXT("%s%% · %d层/%ss"),*Format(M.BashBleedChance*100.,0),M.BashBleedStacks,*Format(BashSec,0)),1,true);
        }
    }

    // 3. 持盾进阶
    if(!FMath::IsNearlyEqual(M.GuardRangedStamina,1.))PushSignedPct(TEXT("防御远程体力消耗"),(M.GuardRangedStamina-1.)*100.,true);
    if(!FMath::IsNearlyEqual(M.GuardMagicStamina,1.))PushSignedPct(TEXT("防御魔法体力消耗"),(M.GuardMagicStamina-1.)*100.,true);
    if(!FMath::IsNearlyEqual(M.GuardRaiseSpeed,1.))PushSignedPct(ColdSteelWeaponText::ShieldGuardRaiseSpeed,(M.GuardRaiseSpeed-1.)*100.,false);
    if(!FMath::IsNearlyEqual(Shield.ParryStunMultiplier,1.))PushSignedPct(ColdSteelWeaponText::ParryStunSeconds,Shield.ParryStunDeltaRatio()*100.,false);

    // 4. 盾系技能与盾击
    if(!FMath::IsNearlyEqual(M.SkillDamage,1.))PushSignedPct(TEXT("盾系武技伤害"),(M.SkillDamage-1.)*100.,false);
    if(!FMath::IsNearlyEqual(M.NonThrowSkillDamage,1.))PushSignedPct(TEXT("非飞盾盾系武技伤害"),(M.NonThrowSkillDamage-1.)*100.,false);
    if(!FMath::IsNearlyEqual(M.ThrowDamage,1.))PushSignedPct(TEXT("复仇飞盾伤害"),(M.ThrowDamage-1.)*100.,false);
    if(!FMath::IsNearlyEqual(M.SlamDamage,1.))PushSignedPct(TEXT("盾牌猛击伤害"),(M.SlamDamage-1.)*100.,false);
    if(!FMath::IsNearlyEqual(M.BashKnockback,1.))PushSignedPct(TEXT("盾击击退"),(M.BashKnockback-1.)*100.,false);

    // 5. 动作体力与冷却周转
    if(!FMath::IsNearlyEqual(M.ActionStamina,1.))PushSignedPct(TEXT("所有动作体力消耗"),(M.ActionStamina-1.)*100.,true);
    if(!FMath::IsNearlyEqual(M.MartialCooldown,1.))PushSignedPct(TEXT("所有武技冷却时间"),(M.MartialCooldown-1.)*100.,true);
    if(!FMath::IsNearlyEqual(M.ShieldThrowCooldown,1.))PushSignedPct(TEXT("复仇飞盾冷却时间"),(M.ShieldThrowCooldown-1.)*100.,true);
    if(!FMath::IsNearlyEqual(M.SkillCooldown,1.))PushSignedPct(TEXT("盾系武技冷却时间"),(M.SkillCooldown-1.)*100.,true);

    // 6. 词条 bonusStats 透传（兼容未来附带属性词条的魔导/神器盾）
    for(const auto& V:Values)
    {
        if(!V.Key.ToString().StartsWith(TEXT("bonus:")))continue;
        FString Val=Format(V.Value,V.Digits)+V.Unit;
        if(!Val.StartsWith(TEXT("+"))&&!Val.StartsWith(TEXT("-")))Val=TEXT("+")+Val;
        Push(V.Label,Val,V.Tone);
    }

    if(Gains.IsEmpty()&&Drawbacks.IsEmpty())
    {
        if(InstalledSlots>0)
        {
            Out.Add({TEXT("已装改造"),FString(),1,true});
            const FString SlotNote=TotalSlots>0
                ? FString::Printf(TEXT("已改 %d/%d 槽 · 点击或按 F1 查看明细"),InstalledSlots,TotalSlots)
                : FString::Printf(TEXT("已改 %d 槽 · 点击或按 F1 查看明细"),InstalledSlots);
            Out.Add({TEXT("改造进度"),SlotNote,0,false});
        }
        return;
    }

    const FString Heading=InstalledSlots>0
        ? (TotalSlots>0?FString::Printf(TEXT("持盾特性 · 已改 %d/%d 槽"),InstalledSlots,TotalSlots):FString::Printf(TEXT("持盾特性 · 已改 %d 槽"),InstalledSlots))
        : TEXT("持盾特性");
    Out.Add({Heading,FString(),1,true});

    constexpr int32 MaxPreviewRows=6;
    const int32 KeptDrawbacks=FMath::Min(Drawbacks.Num(),MaxPreviewRows);
    const int32 KeptGains=FMath::Min(Gains.Num(),MaxPreviewRows-KeptDrawbacks);
    for(int32 I=0;I<KeptGains;++I)Out.Add(MoveTemp(Gains[I]));
    for(int32 I=0;I<KeptDrawbacks;++I)Out.Add(MoveTemp(Drawbacks[I]));
    const int32 Hidden=(Gains.Num()-KeptGains)+(Drawbacks.Num()-KeptDrawbacks);
    if(Hidden>0)
        Out.Add({TEXT("其余特性"),FString::Printf(TEXT("另 %d 项 · 点击或按 F1 查看详情"),Hidden),0,false});
}
}

bool ResolveColdSteelTooltipSet(const FColdSteelItem& Item,UColdSteelStatusModel* Model,FColdSteelTooltipSetInfo& Out)
{
    return BuildSetInfo(Item,Model,Out);
}

void CompleteColdSteelTooltipSummary(const FColdSteelItem& Item,UColdSteelStatusModel* Model,UGunsmithSystem* G,FColdSteelTooltipContent& Out)
{
    using namespace ColdSteelInventory;
    const auto* Weapon=G?G->Weapon(Item.Definition):nullptr;
    using ColdSteelDetail::EKind;
    if(Weapon)Out.DetailKind=EKind::Firearm;
    else if(ThrowableAssets::IsThrowableDefinition(Item.Definition))Out.DetailKind=EKind::Throwable;
    else if(IsBow(Item))Out.DetailKind=EKind::Bow;
    else if(IsShield(Item))Out.DetailKind=EKind::Shield;
    else if(Item.Definition==TEXT("ue_alchemy_spellbook")||Text(Item,TEXT("weaponType"))==TEXT("spellbook"))Out.DetailKind=EKind::Spellbook;
    else if(IsStaff(Item))Out.DetailKind=EKind::Staff;
    else if(Text(Item,TEXT("category"))==TEXT("tool"))Out.DetailKind=EKind::Tool;
    else if(IsMeleeWeapon(Item))Out.DetailKind=EKind::Melee;
    else if(Out.bEquipment)Out.DetailKind=EKind::Armor;
    Out.bDualWingEquipment=
        Out.DetailKind==EKind::Firearm || Out.DetailKind==EKind::Melee ||
        Out.DetailKind==EKind::Shield || Out.DetailKind==EKind::Staff ||
        Out.DetailKind==EKind::Spellbook || Out.DetailKind==EKind::Bow ||
        Out.DetailKind==EKind::Throwable;
    // All production tools share the wide presentation, not just axe/pickaxe;
    // the shovel's terrain rules need the same room the harvest tools get.
    Out.bWideIcon=Weapon||ColdSteelInventory::IsBow(Item)||ColdSteelInventory::IsStaff(Item)||ColdSteelInventory::IsMeleeWeapon(Item)||ColdSteelInventory::Text(Item,TEXT("category"))==TEXT("tool");
    if(Out.Location.IsEmpty())
        Out.Location=Item.Place==1?TEXT("已装备"):Item.Place==4?TEXT("仓库"):Item.Place==ColdSteelCompartment::Place?TEXT("夹层"):TEXT("背包");
    if(Item.Place==1&&SlotNames().IsValidIndex(Item.Cell))Out.Location+=TEXT(" · ")+SlotNames()[Item.Cell];
    if(Model&&Model->Equipped()&&Model->Equipped()->InstanceId==Item.InstanceId)Out.Location+=TEXT(" · 当前武器");
    if(Model&&Model->ActiveShield()&&Model->ActiveShield()->InstanceId==Item.InstanceId)Out.Location+=TEXT(" · 当前副手");
    if(Weapon)Out.Location+=TEXT(" · ")+ColdSteelWeaponStats::AmmoName(Weapon->Ammo);
    if(const int32 TackSlot=StableHorseGear::SlotOf(Item.Definition); TackSlot!=INDEX_NONE)
    {
        const auto B=StableHorseGear::BonusesFromMask(uint8(1u<<TackSlot));
        Out.Summary.Reset();
        Out.Summary.Add({TEXT("马具属性"),FString(),1,true});
        if(B.MaxHealthAdd>0.f)Out.Summary.Add({TEXT("马匹生命上限"),FString::Printf(TEXT("+%.0f"),B.MaxHealthAdd),1});
        if(B.MaxStaminaAdd>0.f)Out.Summary.Add({TEXT("马匹耐力上限"),FString::Printf(TEXT("+%.0f"),B.MaxStaminaAdd),1});
        if(B.SpeedBonus>0.f)Out.Summary.Add({TEXT("疾驰与骑乘速度"),FString::Printf(TEXT("+%.0f%%"),B.SpeedBonus*100.f),1});
        if(B.JumpBonus>0.f)Out.Summary.Add({TEXT("跳跃高度"),FString::Printf(TEXT("+%.0f%%"),B.JumpBonus*100.f),1});
        if(B.TurnBonus>0.f)Out.Summary.Add({TEXT("转向速度"),FString::Printf(TEXT("+%.0f%%"),B.TurnBonus*100.f),1});
        if(B.StaminaCostReduction>0.f)Out.Summary.Add({TEXT("奔跑/跳跃耐力消耗"),FString::Printf(TEXT("-%.0f%%"),B.StaminaCostReduction*100.f),1});
        if(B.StaminaRecoveryBonus>0.f)Out.Summary.Add({TEXT("马匹耐力恢复"),FString::Printf(TEXT("+%.0f%%"),B.StaminaRecoveryBonus*100.f),1});
        if(B.MountedDamageReduction>0.f)Out.Summary.Add({TEXT("骑乘受击减伤"),FString::Printf(TEXT("-%.0f%%"),B.MountedDamageReduction*100.f),1});
        if(B.HealRateBonus>0.f)Out.Summary.Add({TEXT("静养回血速度"),FString::Printf(TEXT("+%.0f%%"),B.HealRateBonus*100.f),1});
        if(B.PotionHealBonus>0.f)Out.Summary.Add({TEXT("药水治马疗效"),FString::Printf(TEXT("+%.0f%%"),B.PotionHealBonus*100.f),1});
        if(B.RetreatCooldownReductionSeconds>0)Out.Summary.Add({TEXT("败退归厩冷却"),FString::Printf(TEXT("-%d 秒"),B.RetreatCooldownReductionSeconds),1});
        Out.ValueScope=TEXT("在马匹详情界面装配后立即生效；全套 4 件激活东门骑兵马具套装。");
        if(!Out.bHasSet)Out.bHasSet=BuildSetInfo(Item,Model,Out.Set);
        return;
    }
    if(ColdSteelInventory::Text(Item,TEXT("equipSlot"))==TEXT("backpack"))
    {
        // 背包缩略摘要只列容量；复用实际网格口径，旧存档同样读取当前目录。
        auto PreviewBag=Item;PreviewBag.Place=1;PreviewBag.Cell=14;
        const int32 ExtraRows=BagRows({PreviewBag})-BagRows({});
        const FIntPoint Grid=CompartmentGridOf(Item);
        Out.Summary.Reset();
        Out.Summary.Add({TEXT("添加背包格子"),FString::Printf(TEXT("+%d格子（%d行）"),ExtraRows*18,ExtraRows)});
        Out.Summary.Add({TEXT("夹层格子"),FString::Printf(TEXT("%d×%d"),Grid.X,Grid.Y)});
        return;
    }
    // 战术投掷物：按武器级 Scheme B V2 标尺 + 双翼档案标准构建（非装备保留稀有度，不走普通消耗品分支）
    if(Out.DetailKind==EKind::Throwable)
    {
        const EThrowableKind TKind=ThrowableAssets::GetThrowableKind(Item.Definition);
        const double Wis=Model?Model->Attribute(TEXT("wis")):10.;
        const double Dex=Model?Model->Attribute(TEXT("dex")):10.;
        const auto Data=CombatItemFormula::ReadOnly(Item);
        const TSharedPtr<FJsonObject>* EffPtr=nullptr;
        const FJsonObject* Eff=(Data&&Data->TryGetObjectField(TEXT("useEffect"),EffPtr)&&EffPtr)?EffPtr->Get():nullptr;
        auto ReadEff=[&](const TCHAR* Key,double Def){double V=Def;if(Eff)Eff->TryGetNumberField(Key,V);return V;};

        using namespace ColdSteelDetail::Fields;
        if(TKind==EThrowableKind::Incendiary)
        {
            const double Burst=ThrowableAssets::ComputeIncendiaryBurstDamage(Wis,Dex);
            const double Tick=ThrowableAssets::ComputeIncendiaryTickDamage(Wis,Dex);
            const double Dps=Tick/FMath::Max(0.1,double(ThrowableAssets::IncendiaryTickInterval));
            const int32 Ticks=FMath::Max(1,FMath::RoundToInt(ThrowableAssets::IncendiaryBurnDuration/ThrowableAssets::IncendiaryTickInterval));
            const double FullBurn=Burst+Tick*Ticks;
            const double PlayerDps=ThrowableAssets::ComputeIncendiaryPlayerDamage(float(Tick))/FMath::Max(0.1,double(ThrowableAssets::IncendiaryTickInterval));
            const double Rad=ReadEff(TEXT("blastRadiusCm"),ThrowableAssets::IncendiaryRadiusCm)/100.;
            const double Dur=ReadEff(TEXT("burnDurationSeconds"),ThrowableAssets::IncendiaryBurnDuration);
            const double Fuse=ReadEff(TEXT("fuseSeconds"),ThrowableAssets::IncendiaryFuseSeconds);
            Out.Summary.Add(FColdSteelTooltipRow::Metric(ThrowBurstDamage.Id,ThrowBurstDamage.Label,Format(Burst,0),1));
            Out.Summary.Add(FColdSteelTooltipRow::Metric(ThrowBurnDps.Id,ThrowBurnDps.Label,Format(Dps,0)+TEXT(" /s"),1));
            Out.Summary.Add(FColdSteelTooltipRow::Metric(ThrowDuration.Id,ThrowDuration.Label,Format(Dur,1)+TEXT(" s"),1));
            Out.Summary.Add(FColdSteelTooltipRow::Metric(ThrowRadius.Id,TEXT("火海半径"),Format(Rad,1)+TEXT(" m")));
            Out.Summary.Add(FColdSteelTooltipRow::Metric(ThrowFuse.Id,TEXT("最长引信"),Format(Fuse,1)+TEXT(" s")));
            Out.HeaderTags.Add(TEXT("火焰魔伤"));
            Out.HeaderTags.Add(TEXT("撞击即爆"));
            Out.HeaderTags.Add(TEXT("冰墙 2.5×"));
            Out.HoverHighlights.Add({TEXT("铝热熔融 · 火焰区域封锁"),TEXT("冰墙 2.5×"),
                FString::Printf(TEXT("理论满烧 %s · 60+精神×4.5+敏捷×2 引爆 + 7 秒火海 · 墙体阻挡热浪"),*Format(FullBurn,0)),2});
            Out.HoverHighlights.Add({TEXT("区域警示 · 玩家灼烧"),TEXT("38% 魔伤"),
                FString::Printf(TEXT("玩家步入火海每秒受 %s 火焰魔伤（魔防结算，无无限硬直）"),*Format(PlayerDps,0)),3});
            Out.ValueScope=ColdSteelConsumable::ValueScope(Item,Data.Get());
        }
        else if(TKind==EThrowableKind::Stun)
        {
            const double StunSec=ReadEff(TEXT("stunSeconds"),ThrowableAssets::StunBaseSeconds);
            const double BonusSec=ReadEff(TEXT("humanoidBonusStunSeconds"),ThrowableAssets::StunHumanoidBonusSeconds);
            const double Rad=ReadEff(TEXT("blastRadiusCm"),ThrowableAssets::StunRadiusCm)/100.;
            const double Fuse=ReadEff(TEXT("fuseSeconds"),ThrowableAssets::StunFuseSeconds);
            Out.Summary.Add(FColdSteelTooltipRow::Metric(ThrowStun.Id,ThrowStun.Label,Format(StunSec,1)+TEXT(" s"),1));
            Out.Summary.Add(FColdSteelTooltipRow::Metric(ThrowHumanoidStun.Id,ThrowHumanoidStun.Label,Format(StunSec+BonusSec,1)+TEXT(" s"),1));
            Out.Summary.Add(FColdSteelTooltipRow::Metric(ThrowRadius.Id,TEXT("震撼半径"),Format(Rad,1)+TEXT(" m")));
            Out.Summary.Add(FColdSteelTooltipRow::Metric(ThrowFuse.Id,ThrowFuse.Label,Format(Fuse,1)+TEXT(" s")));
            Out.HeaderTags.Add(TEXT("非致命强控"));
            Out.HeaderTags.Add(TEXT("可反弹"));
            Out.HeaderTags.Add(TEXT("类人 +1 s"));
            Out.HoverHighlights.Add({TEXT("180 dB 声光致盲 · 强力打断"),TEXT("类人 4 s"),
                TEXT("打断施法与攻击动作 · 类人标签怪物额外延长 1 秒 · 震碎范围内玻璃"),2});
            Out.HoverHighlights.Add({TEXT("自身防护 · 掩体规避"),TEXT("会波及玩家"),
                TEXT("无遮挡波及 3 秒眩晕与致盲白屏 · 墙体掩体 / 翻滚无敌帧 / 眩晕抵抗可规避"),3});
            Out.ValueScope=ColdSteelConsumable::ValueScope(Item,Data.Get());
        }
        else
        {
            const double Center=ThrowableAssets::ComputeMagicCenterDamage(Wis,Dex);
            const double PlayerDmg=ThrowableAssets::ComputePlayerMagicCenterDamage(float(Center));
            const double Rad=ReadEff(TEXT("blastRadiusCm"),ThrowableAssets::DefaultBlastRadiusCm)/100.;
            const double Fuse=ReadEff(TEXT("fuseSeconds"),ThrowableAssets::DefaultFuseSeconds);
            const double Tough=ReadEff(TEXT("toughnessDamage"),90.);
            const double Kb=ReadEff(TEXT("knockbackSpeed"),ThrowableAssets::DefaultMonsterKnockbackSpeed)/100.;
            Out.Summary.Add(FColdSteelTooltipRow::Metric(ThrowDamage.Id,ThrowDamage.Label,Format(Center,0),1));
            Out.Summary.Add(FColdSteelTooltipRow::Metric(ThrowRadius.Id,TEXT("破片半径"),Format(Rad,1)+TEXT(" m")));
            Out.Summary.Add(FColdSteelTooltipRow::Metric(ThrowFuse.Id,ThrowFuse.Label,Format(Fuse,1)+TEXT(" s")));
            Out.Summary.Add(FColdSteelTooltipRow::Metric(ThrowToughness.Id,ThrowToughness.Label,Format(Tough,0),1));
            Out.Summary.Add(FColdSteelTooltipRow::Metric(ThrowKnockback.Id,ThrowKnockback.Label,Format(Kb,1)+TEXT(" m/s")));
            Out.HeaderTags.Add(TEXT("爆炸魔伤"));
            Out.HeaderTags.Add(TEXT("可温雷"));
            Out.HeaderTags.Add(TEXT("强削韧"));
            Out.HoverHighlights.Add({TEXT("魔法爆破 · 精神/敏捷成长"),TEXT("魔防结算"),
                TEXT("中心魔伤 120 + 精神×9 + 敏捷×4 · 边缘保底 28% · 实心掩体阻挡破片"),2});
            Out.HoverHighlights.Add({TEXT("友伤警示 · 玩家波及"),TEXT("45% 魔伤"),
                FString::Printf(TEXT("玩家中心波及 %s 魔伤 · 击退 5.4 m/s · 拔销持握超 3.5 秒将在手中引爆"),*Format(PlayerDmg,0)),3});
            Out.ValueScope=ColdSteelConsumable::ValueScope(Item,Data.Get());
        }
        ColdSteelTooltipBenchmarks::Apply(Item,nullptr,Model,G,Out);
        return;
    }

    // 食物／饮料／药水的简略浮窗与详细浮窗共用同一套标准行序；不走武器指标与对比。
    const auto ConsumableData=CombatItemFormula::ReadOnly(Item);
    if(ConsumableData&&ColdSteelConsumable::IsConsumable(ConsumableData.Get()))
    {
        TArray<ColdSteelConsumable::FRow> Rows;
        ColdSteelConsumable::BuildSummaryRows(Item,Model,ConsumableData.Get(),Rows,4);
        for(const auto& R:Rows)
            if(!R.bSection&&!R.Label.IsEmpty())Out.Summary.Add({R.Label,R.Value,R.Tone});
        if(Out.Summary.IsEmpty())Out.Summary.Add({TEXT("分类"),Out.Type});
        Out.ValueScope=ColdSteelConsumable::ValueScope(Item,ConsumableData.Get());
        return;
    }
    auto Values=Metrics(Item,Model,G);
    if(Weapon)
    {
        const bool Burst=Values.ContainsByPredicate([](const auto& V){return V.Key==TEXT("burst_interval");});
        for(const TCHAR* Key:{TEXT("damage"),Burst?TEXT("burst_interval"):TEXT("attack_interval"),TEXT("capacity"),TEXT("effective_range"),TEXT("reload"),TEXT("empty_reload")})
            if(const auto* V=Values.FindByPredicate([&](const auto& Entry){return Entry.Key==Key;}))Out.Summary.Add(FColdSteelTooltipRow::Metric(V->Key,V->Label,Format(V->Value,V->Digits)+V->Unit));
    }
    else if(ColdSteelInventory::IsBow(Item))
    {
        for(const TCHAR* Key:{TEXT("damage"),TEXT("draw_seconds"),TEXT("nock_seconds"),TEXT("effective_range"),TEXT("bow_stamina"),TEXT("ads")})
            if(const auto* V=Values.FindByPredicate([&](const auto& Entry){return Entry.Key==Key;}))Out.Summary.Add(FColdSteelTooltipRow::Metric(V->Key,V->Label,Format(V->Value,V->Digits)+V->Unit));
    }
    else if(ColdSteelInventory::IsTwoHandedSword(Item)||ColdSteelInventory::IsTwoHandedBlunt(Item))
    {
        // Shared melee order in hover and pinned views. Blunt weapons omit the
        // sword-only block metric because their evaluator does not provide it.
        for(const TCHAR* Key:{TEXT("damage"),TEXT("attack_interval"),TEXT("melee_stamina"),TEXT("melee_reach"),TEXT("block_reduction")})
            if(const auto* V=Values.FindByPredicate([&](const auto& Entry){return Entry.Key==Key;}))Out.Summary.Add(FColdSteelTooltipRow::Metric(V->Key,V->Label,Format(V->Value,V->Digits)+V->Unit));
    }
    else if(ColdSteelInventory::IsOneHandedMelee(Item))
    {
        // 单手刀沿用近战字段顺序，但没有格挡与连段分段：缺机制就不造字段。
        for(const TCHAR* Key:{TEXT("damage"),TEXT("attack_interval"),TEXT("melee_stamina"),TEXT("melee_reach")})
            if(const auto* V=Values.FindByPredicate([&](const auto& Entry){return Entry.Key==Key;}))Out.Summary.Add(FColdSteelTooltipRow::Metric(V->Key,V->Label,Format(V->Value,V->Digits)+V->Unit));
    }
    else if(ColdSteelInventory::IsFishingRod(Item))
    {
        if(const auto* V=Values.FindByPredicate([](const auto& Entry){return Entry.Key==TEXT("rod_length");}))Out.Summary.Add(FColdSteelTooltipRow::Metric(V->Key,V->Label,Format(V->Value,V->Digits)+V->Unit));
    }
    else if(ColdSteelInventory::IsEquippedProductionTool(Item))
    {
        for(const TCHAR* Key:{TEXT("damage"),TEXT("attack_interval"),TEXT("melee_stamina"),TEXT("melee_reach")})
            if(const auto* V=Values.FindByPredicate([&](const auto& Entry){return Entry.Key==Key;}))Out.Summary.Add(FColdSteelTooltipRow::Metric(V->Key,V->Label,Format(V->Value,V->Digits)+V->Unit));
    }
    else if(ColdSteelInventory::IsShield(Item))
    {
        // 盾系列装备浮窗缩略标准（Docs/UI/shield-tooltip-summary-standard-20261206.md）：
        // 顶部核心实值（双防 / 举盾承伤 / 弹反机动），其下按需展示上限 6 行的「持盾特性」预览。
        for(const TCHAR* Key:{
            ColdSteelDetail::Fields::Defense.Id,
            ColdSteelDetail::Fields::MagicDefense.Id,
            ColdSteelDetail::Fields::ShieldBlockReduction.Id,
            ColdSteelDetail::Fields::ShieldBlockStamina.Id,
            ColdSteelDetail::Fields::ShieldParrySeconds.Id,
            ColdSteelDetail::Fields::ShieldGuardMoveSpeed.Id})
            if(const auto* V=Values.FindByPredicate([&](const auto& Entry){return Entry.Key==Key;}))
                Out.Summary.Add(FColdSteelTooltipRow::Metric(V->Key,V->Label,Format(V->Value,V->Digits)+V->Unit));
        BuildShieldSummaryPreview(Item,Model,G,Values,Out.SummaryPreview);
    }
    else if(Out.DetailKind==EKind::Staff)
    {
        // 法杖核心 6 项：装备魔攻置顶 + 至多 3 项已激活施法增益 + 挥杖物理伤害 + 攻击间隔。
        if(const auto* V=Values.FindByPredicate([](const auto& Entry){return Entry.Key==ColdSteelDetail::Fields::EquipmentMagicAttack.Id;}))
            Out.Summary.Add(FColdSteelTooltipRow::Metric(V->Key,V->Label,Format(V->Value,V->Digits)+V->Unit,1));
        TSharedPtr<const FJsonObject> StaffFx;
        if(G&&G->IsStaff(Item.Definition))
        {
            const FGunsmithParts StaffParts=G->Installed(Item);
            const FColdSteelItem Resolved=ColdSteelStaff::Resolve(Item,&StaffParts);
            if(const auto RData=CombatItemFormula::ReadOnly(Resolved))
            {
                const TSharedPtr<FJsonObject>* FxObj=nullptr;
                if(RData->TryGetObjectField(TEXT("_craftEffects"),FxObj)&&FxObj&&(*FxObj).IsValid())
                    StaffFx=*FxObj;
            }
        }
        if(StaffFx)
        {
            int32 AddedCast=0;
            for(const auto& Field:ColdSteelStaffUI::Fields)
            {
                if(AddedCast>=3)break;
                double Raw=0.;
                if(!StaffFx->TryGetNumberField(Field.Key,Raw)||FMath::IsNearlyZero(Raw))continue;
                const double Scaled=Raw*Field.Scale;
                const int32 Tone=(Scaled>0.)!=Field.bLowerBetter?1:-1;
                const FString SignedText=(Scaled>0.?TEXT("+"):TEXT(""))+Format(Scaled,Field.Digits)+Field.Unit;
                Out.Summary.Add(FColdSteelTooltipRow::Metric(FName(*(FString(TEXT("staff_fx:"))+Field.Key)),Field.Label,SignedText,Tone));
                ++AddedCast;
            }
        }
        if(const auto* V=Values.FindByPredicate([](const auto& Entry){return Entry.Key==ColdSteelDetail::Fields::Damage.Id;}))
            Out.Summary.Add(FColdSteelTooltipRow::Metric(V->Key,TEXT("挥杖物理伤害"),Format(V->Value,V->Digits)+V->Unit));
        if(const auto* V=Values.FindByPredicate([](const auto& Entry){return Entry.Key==ColdSteelDetail::Fields::AttackInterval.Id;}))
            Out.Summary.Add(FColdSteelTooltipRow::Metric(V->Key,V->Label,Format(V->Value,V->Digits)+V->Unit));
    }
    else if(Out.DetailKind==EKind::Spellbook)
    {
        // 魔法书核心 5 项：装备魔攻 + 专注施法速度/耗蓝/移速惩罚/受击扣蓝惩罚。
        if(const auto* V=Values.FindByPredicate([](const auto& Entry){return Entry.Key==ColdSteelDetail::Fields::EquipmentMagicAttack.Id;}))
            Out.Summary.Add(FColdSteelTooltipRow::Metric(V->Key,V->Label,Format(V->Value,V->Digits)+V->Unit,1));
        if(const auto Data=CombatItemFormula::ReadOnly(Item))
        {
            const TSharedPtr<FJsonObject>* Focus=nullptr;
            if(Data->TryGetObjectField(TEXT("focusEffects"),Focus)&&Focus&&(*Focus).IsValid())
            {
                auto ReadNum=[&](const TCHAR* K,double Def){double V=Def;(*Focus)->TryGetNumberField(K,V);return V;};
                const double SpeedPct=(ReadNum(TEXT("castSpeedMultiplier"),1.)-1.)*100.;
                const double CostPct=(ReadNum(TEXT("manaCostMultiplier"),1.)-1.)*100.;
                const double MovePct=(ReadNum(TEXT("movementMultiplier"),0.67)-1.)*100.;
                const double IntPct=ReadNum(TEXT("interruptMaxManaFraction"),0.25)*100.;
                Out.Summary.Add(FColdSteelTooltipRow::Metric(ColdSteelDetail::Fields::FocusCastSpeed.Id,ColdSteelDetail::Fields::FocusCastSpeed.Label,
                    (SpeedPct>0.?TEXT("+"):TEXT(""))+Format(SpeedPct,0)+TEXT("%"),SpeedPct>=0.?1:-1));
                Out.Summary.Add(FColdSteelTooltipRow::Metric(ColdSteelDetail::Fields::FocusManaCost.Id,ColdSteelDetail::Fields::FocusManaCost.Label,
                    (CostPct>0.?TEXT("+"):TEXT(""))+Format(CostPct,0)+TEXT("%"),CostPct<=0.?1:-1));
                Out.Summary.Add(FColdSteelTooltipRow::Metric(ColdSteelDetail::Fields::FocusMoveSpeed.Id,ColdSteelDetail::Fields::FocusMoveSpeed.Label,
                    (MovePct>0.?TEXT("+"):TEXT(""))+Format(MovePct,0)+TEXT("%"),MovePct>=0.?1:-1));
                Out.Summary.Add(FColdSteelTooltipRow::Metric(ColdSteelDetail::Fields::FocusInterruptPenalty.Id,ColdSteelDetail::Fields::FocusInterruptPenalty.Label,
                    TEXT("-")+Format(IntPct,0)+TEXT("%"),-1));
            }
        }
    }
    else
    {
        const bool bHasTone=Values.ContainsByPredicate([](const auto& V){return V.Core&&V.Tone!=0;});
        const bool bHasNeutralCore=Values.ContainsByPredicate([](const auto& V){return V.Core&&V.Tone==0;});
        if(bHasTone&&!bHasNeutralCore)
        {
            auto Signed=[&](const FMetric& V)
            {
                FString Text=Format(V.Value,V.Digits)+V.Unit;
                if(!Text.StartsWith(TEXT("+"))&&!Text.StartsWith(TEXT("-")))Text=TEXT("+")+Text;
                return Text;
            };
            TArray<FMetric> Buffs,Debuffs;
            for(const auto& V:Values)if(V.Core)(V.Tone>0?Buffs:Debuffs).Add(V);
            if(!Buffs.IsEmpty())
            {
                Out.Summary.Add({TEXT("增益"),FString(),1,true});
                for(const auto& V:Buffs)Out.Summary.Add(FColdSteelTooltipRow::Metric(V.Key,V.Label,Signed(V),V.Tone));
            }
            if(!Debuffs.IsEmpty())
            {
                Out.Summary.Add({TEXT("减益"),FString(),-1,true});
                for(const auto& V:Debuffs)Out.Summary.Add(FColdSteelTooltipRow::Metric(V.Key,V.Label,Signed(V),V.Tone));
            }
        }
        else for(const auto& V:Values)if(V.Core&&Out.Summary.Num()<4)Out.Summary.Add(FColdSteelTooltipRow::Metric(V.Key,V.Label,Format(V.Value,V.Digits)+V.Unit));
    }
    if(ColdSteelInventory::IsShield(Item))Out.ValueScope=TEXT("物理与魔法防御随强化等级成长，仅装备于当前武器组副手槽时生效；防御减伤、耗体、弹反与移速为持盾格挡实值（主手双手武器不可并用）。");
    else if(Item.Definition==TEXT("ue_alchemy_spellbook"))Out.ValueScope=TEXT("装备魔攻按当前智力、精神与强化等级计算；装备于当前副手时生效。");
    else if(ColdSteelInventory::IsBow(Item))Out.ValueScope=ColdSteelWeaponText::BowScope;
    else if(PojunGrip::Installed(Item))Out.ValueScope=TEXT("按破军长柄的双手锤式普通挥击计算攻击距离和单次攻击体力。");
    else if(ColdSteelInventory::IsTwoHandedSword(Item))Out.ValueScope=TEXT("按当前角色、强化和改造计算，以普通攻击为准；伤害未计暴击、要害和目标防御。体力为单次攻击消耗；最大攻击距离含突刺。");
    else if(ColdSteelInventory::IsTwoHandedBlunt(Item))Out.ValueScope=TEXT("按当前角色、强化和改造计算，以普通钝击为准；伤害未计暴击、要害和目标防御。体力为单次普通攻击消耗；最大攻击距离为普通挥击范围。");
    else if(ColdSteelInventory::IsFishingRod(Item))Out.ValueScope=TEXT("1×4 垂钓装备；装备至主手武器槽持握，后续支持翠影湖与东溪抛竿垂钓。");
    else if(ColdSteelInventory::IsEquippedProductionTool(Item))Out.ValueScope=TEXT("按当前角色与改造计算，以单次挥砍为准；伤害未计暴击、要害、目标防御及距离衰减。采集数值独立列出。");
    else if(Weapon)Out.ValueScope=TEXT("按当前角色、强化和改造计算，以单次射击为准；武器总伤害未计弹种倍率、暴击、要害、目标防御及距离衰减。后坐力指数越低越好，枪械稳定性越高越好。");
    else if(Values.ContainsByPredicate([](const auto& V){return V.Key==TEXT("damage");}))Out.ValueScope=TEXT("按当前角色、强化和改造计算，以普通攻击为准；伤害未计暴击、要害和目标防御。");
    else if(!Values.IsEmpty())Out.ValueScope=TEXT("物品属性；防御包含强化，属性加成按物品标注显示。");
    if(Out.Summary.Num()<4&&!Out.Summary.ContainsByPredicate([](const auto& R){return R.bSection&&(R.Label==TEXT("增益")||R.Label==TEXT("减益"));})&&!Out.Cards.IsEmpty())
    {
        // 祭品／材料这类没有 Weapons 评估的物品，其增益与代价都在目录 stats 里，
        // 数值自带正负号。旧逻辑只按固定白名单取前四行，会把「移动速度 +2%」丢掉、
        // 只剩代价，或只留半边；这里按符号分「增益 / 减益」两块，与 2.23 摘要规则一致。
        // 整行仍是目录原文，不重新计算，也不截断行数。
        const auto& Rows=Out.Cards.Last().Rows;
        auto ToneOf=[](const FString& Value)
        {
            if(Value.StartsWith(TEXT("-")))return -1;
            if(Value.StartsWith(TEXT("+")))return 1;
            return 0;
        };
        const bool bSigned=Rows.ContainsByPredicate([&](const auto& R)
            {return !R.bSection&&!R.Label.IsEmpty()&&ToneOf(R.Value)!=0;});
        if(bSigned)
        {
            TArray<FColdSteelTooltipRow> Buffs,Debuffs,Neutral;
            for(const auto& R:Rows)
            {
                if(R.bSection||R.Label.IsEmpty())continue;
                const int32 Tone=R.Tone!=0?R.Tone:ToneOf(R.Value);
                // 没有正负号的行不是数值修正，而是该物品独有的具名机制
                // （金刚不坏、月影、点石成金、血藤寄生……）。这些不能因为
                // 分组就被丢掉，单独排在增益块最前面、保留原文。
                // Tone 记 1：渲染层按 Tone>0 取金色、否则取墨黑（＝减益色），
                // 留 0 会让机制行看起来像代价。
                if(Tone==0)Neutral.Add({R.Label,R.Value,1});
                else (Tone>0?Buffs:Debuffs).Add({R.Label,R.Value,Tone});
            }
            TArray<FColdSteelTooltipRow> Ordered;
            Ordered.Append(Neutral);
            Ordered.Append(Buffs);
            if(!Ordered.IsEmpty())
            {
                Out.Summary.Add({TEXT("增益"),FString(),1,true});
                Out.Summary.Append(Ordered);
            }
            if(!Debuffs.IsEmpty())
            {
                Out.Summary.Add({TEXT("减益"),FString(),-1,true});
                Out.Summary.Append(Debuffs);
            }
        }
        else
        {
            const TSet<FString> CoreLabels={TEXT("恢复生命"),TEXT("恢复魔法"),TEXT("恢复最大生命"),TEXT("恢复最大魔法"),TEXT("冷却时间"),TEXT("堆叠数量"),TEXT("物理攻击"),TEXT("魔法攻击"),TEXT("最大生命"),TEXT("最大魔法")};
            for(const auto& R:Rows)if(!R.bSection&&CoreLabels.Contains(R.Label)&&Out.Summary.Num()<4)
                if(!Out.Summary.ContainsByPredicate([&](const auto& Existing){return Existing.Label==R.Label;}))Out.Summary.Add(R);
        }
    }
    if(Out.Summary.IsEmpty())Out.Summary.Add({TEXT("分类"),Out.Type});
    // 套装信息排在数值下方、对比之前：先看这件穿上有多少，再看凑齐能给什么。
    // 主卡构建时已算过并写进 Out.Set／bHasSet；没算过才补算，
    // 避免同一个物品把装备五槽数两遍。
    if(!Out.bHasSet)Out.bHasSet=BuildSetInfo(Item,Model,Out.Set);

    // Scheme B V2 头部加工徽章、展陈角标、悬停高亮条与补充机械特殊性质。
    if(G&&G->ModifiableWeapon(Item.Definition))
    {
        const TArray<FString> AllSlots=G->Slots(Item.Definition);
        Out.ModTotalSlots=AllSlots.Num();
        const FGunsmithParts InstalledParts=G->Installed(Item);
        for(const FString& SlotKey:AllSlots)
            if(const FString* PartId=InstalledParts.Find(SlotKey);PartId&&G->Option(Item.Definition,SlotKey,*PartId))
                ++Out.ModInstalledCount;
        if(Out.DetailKind==EKind::Staff)
        {
            const FString SpecKey=ColdSteelStaffUI::Specialty(InstalledParts);
            Out.StaffSpecialtyLabel=SpecKey.IsEmpty()?TEXT("通用魔导"):(ColdSteelStaffUI::SpecialtyName(SpecKey)+TEXT("专精"));
            const auto CrownState=ColdSteelStaffUI::Crown(InstalledParts);
            Out.bCrownInstalled=CrownState.bInstalled;
            Out.bCrownActive=CrownState.bActive;
        }
    }
    for(const auto& Card:Out.Cards)
    {
        if(Card.Role==FColdSteelTooltipCard::ERole::Enchantment)
        {
            Out.bHasEnchantment=true;
            if(const auto* Affix=Card.Rows.FindByPredicate([](const auto& R){return R.FieldId==ColdSteelDetail::Fields::Affix.Id;}))
                Out.EnchantAffixName=Affix->Value;
            TArray<FString> Snippets;
            for(const auto& R:Card.Rows)
            {
                if(R.bSection||R.FieldId==ColdSteelDetail::Fields::Affix.Id||R.Value.IsEmpty())continue;
                Snippets.Add(R.Label.IsEmpty()?R.Value:(R.Label+TEXT(" ")+R.Value));
                if(Snippets.Num()>=2)break;
            }
            if(!Snippets.IsEmpty())
            {
                FColdSteelTooltipHighlight H;
                H.Title=Out.EnchantAffixName.IsEmpty()?TEXT("附魔效果"):(TEXT("附魔 · ")+Out.EnchantAffixName);
                H.Badge=TEXT("词缀激活");
                H.Body=FString::Join(Snippets,TEXT(" · "));
                H.Style=0;
                Out.HoverHighlights.Add(MoveTemp(H));
            }
        }
    }
    // 头部角标（供展陈槽与固定详情头使用）
    if(Weapon)
    {
        Out.HeaderTags.Add(ColdSteelWeaponStats::AmmoName(Weapon->Ammo));
        const FGunsmithStats GunS=G->CalculateItem(Item,G->Installed(Item));
        if(GunS.BurstCount>1)Out.HeaderTags.Add(FString::Printf(TEXT("%d 连发"),GunS.BurstCount));
        else if(GunS.bSemiAutoOnly)Out.HeaderTags.Add(TEXT("半自动"));
        else Out.HeaderTags.Add(TEXT("全自动"));
    }
    else if(Out.DetailKind==EKind::Bow)
    {
        Out.HeaderTags.Add(Model?Model->AmmoLabel(Model->AmmoDefinitionFor(Item)):TEXT("箭矢"));
        Out.HeaderTags.Add(TEXT("无声射击"));
    }
    else if(Out.DetailKind==EKind::Melee)
    {
        Out.HeaderTags.Add(ColdSteelInventory::IsOneHandedMelee(Item)?TEXT("单手主/副"):TEXT("双手 · 占副手"));
        if(Item.Definition==TEXT("ue_rune_sword"))Out.HeaderTags.Add(TEXT("G 唤飞剑"));
    }
    else if(Out.DetailKind==EKind::Shield)
    {
        Out.HeaderTags.Add(TEXT("仅限副手"));
    }
    else if(Out.DetailKind==EKind::Staff)
    {
        Out.HeaderTags.Add(TEXT("单手主手 · 可配副手"));
        if(!Out.StaffSpecialtyLabel.IsEmpty())Out.HeaderTags.Add(Out.StaffSpecialtyLabel);
    }
    else if(Out.DetailKind==EKind::Spellbook)
    {
        Out.HeaderTags.Add(TEXT("主 / 副手"));
        Out.HeaderTags.Add(TEXT("专注典籍"));
    }
    // 非盾牌的可改造武器生成紧凑绿改造亮点条（盾牌已有专属 6 行 SummaryPreview）
    if(Out.DetailKind!=EKind::Shield && Out.ModInstalledCount>0)
    {
        for(const auto& Card:Out.Cards)
        {
            if(Card.Role!=FColdSteelTooltipCard::ERole::Modification)continue;
            TArray<FString> Gains,Costs;
            bool bInTotal=false;
            const TCHAR* NBSP=TEXT("\u00A0");
            for(const auto& R:Card.Rows)
            {
                if(R.bSection){bInTotal=(R.FieldId==TEXT("section:mod_total"));continue;}
                if(!bInTotal||R.Value.IsEmpty())continue;
                const FString CleanVal=R.Value.Replace(TEXT(" "),NBSP);
                const FString Piece=R.Label.IsEmpty()?CleanVal:(R.Label+FString(NBSP)+CleanVal);
                if(R.Tone<0)Costs.Add(Piece);else Gains.Add(Piece);
            }
            TArray<FString> PickedGains,PickedCosts;
            for(int32 I=0;I<FMath::Min(3,Gains.Num());++I)PickedGains.Add(Gains[I]);
            for(int32 I=0;I<FMath::Min(2,Costs.Num());++I)PickedCosts.Add(Costs[I]);
            if(!PickedGains.IsEmpty()||!PickedCosts.IsEmpty())
            {
                FColdSteelTooltipHighlight H;
                H.Title=Out.DetailKind==EKind::Staff&&!Out.StaffSpecialtyLabel.IsEmpty()
                    ?(TEXT("杖件构筑 · ")+Out.StaffSpecialtyLabel)
                    :TEXT("改造亮点");
                H.Badge=Out.DetailKind==EKind::Staff&&Out.bCrownInstalled
                    ?(Out.bCrownActive?TEXT("杖冠已激活"):TEXT("杖冠未激活"))
                    :FString::Printf(TEXT("已改 %d/%d 槽"),Out.ModInstalledCount,Out.ModTotalSlots);
                H.Body=FString::Join(PickedGains,TEXT(" · "));
                if(!PickedCosts.IsEmpty())
                    H.SecondaryBody=TEXT("代价：")+FString::Join(PickedCosts,TEXT(" · "));
                H.Style=1;
                Out.HoverHighlights.Add(MoveTemp(H));
            }
            break;
        }
    }
    // 品类专属悬停亮点：弓箭无声/被动、法杖晶辉照明、魔法书专注警示
    if(Out.DetailKind==EKind::Bow && !Out.Traits.IsEmpty())
    {
        TArray<FString> Brief;
        for(const auto& T:Out.Traits)
        {
            if(T.Text.StartsWith(TEXT("无声射击")))Brief.Add(TEXT("无声射击"));
            else if(T.Text.Len()<=16)Brief.Add(T.Text);
            if(Brief.Num()>=4)break;
        }
        if(!Brief.IsEmpty())
        {
            FColdSteelTooltipHighlight H;
            H.Title=TEXT("本弓特性");
            H.Badge=TEXT("仅弱点暴击");
            H.Body=FString::Join(Brief,TEXT(" · "));
            H.Style=2;
            Out.HoverHighlights.Add(MoveTemp(H));
        }
    }
    else if(Out.DetailKind==EKind::Staff && Out.ModInstalledCount==0)
    {
        FColdSteelTooltipHighlight H;
        H.Title=TEXT("自带功能 · 晶辉照明");
        H.Badge=TEXT("按 G 开关");
        H.Body=TEXT("无冷却无消耗照明 · 可搭副手魔法书开启右键专注施法");
        H.Style=2;
        Out.HoverHighlights.Add(MoveTemp(H));
    }
    else if(Out.DetailKind==EKind::Spellbook)
    {
        FColdSteelTooltipHighlight H;
        H.Title=TEXT("专注警示 · 搭配法杖右键触发");
        H.Badge=TEXT("不可快速近战");
        H.Body=TEXT("展开书本后激活施速与省蓝增益；受击打断立即损失最大魔法值 25%（主动收书不扣蓝）。");
        H.Style=3;
        Out.HoverHighlights.Add(MoveTemp(H));
        if(Out.Traits.IsEmpty())
        {
            Out.Traits.Add({TEXT("magic"),TEXT("法杖专注协同：搭配法杖右键展开书本进入专注，完全展开后获得施法速度与省蓝增益。")});
            Out.Traits.Add({TEXT("drawback"),TEXT("专注代价与中断：进入专注即减速且禁用快速近战；受击打断扣除最大魔法值的 25%（最低扣至 0）。")});
            Out.Traits.Add({TEXT("mechanic"),TEXT("安全退出：主动合书或切换装备时增益与减速同步结束，不扣除魔法值。")});
        }
    }
    else if(Out.DetailKind==EKind::Shield && Out.Traits.IsEmpty())
    {
        Out.Traits.Add({TEXT("mechanic"),TEXT("副手防御核心：仅限副手槽且当前武器组激活时生效；主手配单手近战时提供全额格挡与弹反延长，与主手双手武器不可并用。")});
    }

    const FColdSteelItem* ComparedOther=nullptr;
    if(Model)
    {
        int32 CompareSlot=INDEX_NONE;
        if(Item.Place==1)CompareSlot=Item.Cell;
        else
        {
            CompareSlot=ActiveWeaponTarget(*Model,Item).Slot;
            if(CompareSlot==INDEX_NONE)
                for(int32 Index=0;Index<SlotNames().Num();++Index)if(CanEquip(Item,Index)){CompareSlot=Index;break;}
        }
        if(CompareSlot!=INDEX_NONE)
        {
            const auto* Other=Model->Equipped(CompareSlot);
            if(!Other){Out.ComparisonTitle=SlotNames()[CompareSlot]+TEXT("为空");}
            else if(Other->InstanceId==Item.InstanceId){Out.ComparisonTitle=TEXT("当前已装备此物品");}
            else
            {
                ComparedOther=Other;
                Out.ComparisonTitle=TEXT("对比 ")+SlotNames()[CompareSlot]+TEXT(" · ")+Text(*Other,TEXT("name"));
                if(ColdSteelInventory::IsBow(Item)||ColdSteelInventory::IsBow(*Other))Out.ComparisonTitle+=TEXT(" · 弓按满弓伤害比较");
                if(ColdSteelInventory::IsTwoHandedSword(Item)&&ColdSteelInventory::IsTwoHandedSword(*Other))
                {
                    const bool AreaBefore=ColdSteelMelee::Evaluate(*Other,Model).QuickCombat.bAreaHit;
                    const bool AreaAfter=ColdSteelMelee::Evaluate(Item,Model).QuickCombat.bAreaHit;
                    if(AreaBefore!=AreaAfter)
                        Out.Comparison.Add(FColdSteelTooltipRow::Metric(TEXT("quick_hit_mode"),TEXT("快速近战命中方式"),AreaAfter?TEXT("单目标 → 范围多目标（范围不变）"):TEXT("范围多目标 → 单目标"),AreaAfter?1:-1));
                }
                const auto Before=Metrics(*Other,Model,G);
                const bool bBothShields=IsShield(Item)&&IsShield(*Other);
                auto IsOptionalZeroBaseline=[bBothShields](FName Key)
                {
                    const FString TextKey=Key.ToString();
                    return TextKey.StartsWith(TEXT("bonus:"))||(bBothShields&&TextKey.StartsWith(TEXT("shield_opt:")));
                };
                for(const auto& B:Before)if(IsOptionalZeroBaseline(B.Key)&&!Values.ContainsByPredicate([&](const auto& V){return V.Key==B.Key;}))
                {auto Missing=B;Missing.Value=0;Values.Add(Missing);}
                for(const auto& V:Values)
                {
                    const auto* B=Before.FindByPredicate([&](const auto& Entry){return Entry.Key==V.Key;});
                    if(!B&&!IsOptionalZeroBaseline(V.Key))continue;
                    const double Base=B?B->Value:0,Delta=V.Value-Base;
                    const int32 Tone=Format(Delta,V.Digits)==TEXT("0")?0:((Delta>0)!=V.Lower?1:-1);
                    const FString Difference=(Tone!=0&&Delta>0?TEXT("+"):TEXT(""))+Format(Delta,V.Digits)+V.Unit;
                    auto& Change=Out.Comparison.Add_GetRef({V.Label,Difference+TEXT("  (")+Format(Base,V.Digits)+TEXT(" → ")+Format(V.Value,V.Digits)+TEXT(")"),Tone,false,false,Difference});
                    Change.FieldId=V.Key;
                }
            }
        }
    }
    // 应用 12 子类标尺引擎：为六大武器类核心指标填充归一化双段进度条与基准刻线。
    ColdSteelTooltipBenchmarks::Apply(Item,ComparedOther,Model,G,Out);
}
