#pragma once
#include "CoreMinimal.h"
#include "ColdSteelWeaponText.h"
struct FColdSteelTooltipRow;

namespace ColdSteelDetail
{
enum class EGroup : uint8 { Handling, Ammo, Bow, Melee, Casting, Defense, Ballistics, Recoil, Enhancement, Formula, Other };
enum class EKind : uint8;
struct FField
{
    const TCHAR* Id;
    const TCHAR* Label;
    const TCHAR* Unit;
    EGroup Group;
    const TCHAR* Caption=nullptr;
};
namespace Fields
{
    inline constexpr FField EffectiveRange{TEXT("effective_range"),ColdSteelWeaponText::EffectiveRange,TEXT(" m"),EGroup::Handling};
    inline constexpr FField ADS{TEXT("ads"),ColdSteelWeaponText::ADS,TEXT(" ms"),EGroup::Handling};
    inline constexpr FField Ammo{TEXT("ammo"),ColdSteelWeaponText::Ammo,TEXT(""),EGroup::Ammo};
    inline constexpr FField Rounds{TEXT("rounds"),TEXT("子弹数"),TEXT(" 发"),EGroup::Ammo,TEXT("当前弹量")};
    inline constexpr FField Reload{TEXT("reload"),ColdSteelWeaponText::Reload,TEXT(" s"),EGroup::Ammo};
    inline constexpr FField EmptyReload{TEXT("empty_reload"),ColdSteelWeaponText::EmptyReload,TEXT(" s"),EGroup::Ammo};
    inline constexpr FField DrawTime{TEXT("draw_seconds"),ColdSteelWeaponText::DrawTime,TEXT(" s"),EGroup::Bow};
    inline constexpr FField NockTime{TEXT("nock_seconds"),ColdSteelWeaponText::NockTime,TEXT(" s"),EGroup::Bow};
    inline constexpr FField BowChargeStamina{TEXT("bow_charge_stamina"),ColdSteelWeaponText::BowChargeStamina,TEXT(" /s"),EGroup::Bow};
    inline constexpr FField RhythmWindow{TEXT("rhythm_window"),ColdSteelWeaponText::RhythmWindow,TEXT(" s"),EGroup::Bow};
    inline constexpr FField AttackDistance{TEXT("melee_reach"),ColdSteelWeaponText::AttackDistance,TEXT(" m"),EGroup::Melee};
    inline constexpr FField BlockStaminaCost{TEXT("block_stamina"),ColdSteelWeaponText::BlockStaminaCost,TEXT(""),EGroup::Melee};
    inline constexpr FField BlockReduction{TEXT("block_reduction"),TEXT("格挡伤害减免"),TEXT("%"),EGroup::Melee};
    inline constexpr FField SlashReach{TEXT("slash_reach"),TEXT("普通挥砍距离"),TEXT(" m"),EGroup::Melee};
    inline constexpr FField EquipmentMagicAttack{TEXT("equipment_magic_attack"),ColdSteelWeaponText::EquipmentMagicAttack,TEXT(""),EGroup::Casting};
    inline constexpr FField ManaCost{TEXT("mana_cost"),ColdSteelWeaponText::ManaCost,TEXT("%"),EGroup::Casting};
    inline constexpr FField CastSpeed{TEXT("cast_speed"),ColdSteelWeaponText::CastSpeed,TEXT("%"),EGroup::Casting};
    inline constexpr FField FocusCastSpeed{TEXT("focus_cast_speed"),TEXT("专注施法速度"),TEXT("%"),EGroup::Casting};
    inline constexpr FField FocusManaCost{TEXT("focus_mana_cost"),TEXT("专注法术耗蓝"),TEXT("%"),EGroup::Casting};
    inline constexpr FField FocusMoveSpeed{TEXT("focus_move_speed"),TEXT("专注移动速度"),TEXT("%"),EGroup::Casting};
    inline constexpr FField FocusInterruptPenalty{TEXT("focus_interrupt_penalty"),TEXT("打断扣蓝惩罚"),TEXT("%"),EGroup::Casting};
    inline constexpr FField Defense{TEXT("defense"),TEXT("防御力"),TEXT(""),EGroup::Defense};
    inline constexpr FField MagicDefense{TEXT("magic_defense"),TEXT("魔法防御力"),TEXT(""),EGroup::Defense};
    inline constexpr FField ShieldBlockReduction{TEXT("shield_block_reduction"),ColdSteelWeaponText::ShieldBlockReduction,TEXT("%"),EGroup::Defense};
    inline constexpr FField ShieldBlockStamina{TEXT("shield_block_stamina"),ColdSteelWeaponText::BlockStaminaCost,TEXT(""),EGroup::Defense};
    inline constexpr FField ShieldParrySeconds{TEXT("shield_parry_seconds"),ColdSteelWeaponText::ParrySeconds,TEXT(" s"),EGroup::Defense};
    inline constexpr FField ShieldGuardMoveSpeed{TEXT("shield_guard_move_speed"),ColdSteelWeaponText::ShieldGuardMoveSpeed,TEXT("%"),EGroup::Defense};
    inline constexpr FField ShieldGuardStamina{TEXT("shield_guard_stamina"),ColdSteelWeaponText::ShieldGuardStamina,TEXT("%"),EGroup::Defense};
    inline constexpr FField ShieldParryWindow{TEXT("shield_parry_window"),ColdSteelWeaponText::ShieldParryWindow,TEXT("%"),EGroup::Defense};
    inline constexpr FField ShieldGuardRaiseSpeed{TEXT("shield_guard_raise_speed"),ColdSteelWeaponText::ShieldGuardRaiseSpeed,TEXT("%"),EGroup::Defense};
    inline constexpr FField ShieldParryStunSeconds{TEXT("shield_parry_stun_seconds"),ColdSteelWeaponText::ParryStunSeconds,TEXT(" s"),EGroup::Defense};
    inline constexpr FField BasePhysical{TEXT("base_physical_damage"),ColdSteelWeaponText::BasePhysical,TEXT(""),EGroup::Ballistics};
    inline constexpr FField AddedPhysical{TEXT("added_physical_damage"),ColdSteelWeaponText::AddedPhysical,TEXT(""),EGroup::Ballistics};
    inline constexpr FField AddedMagic{TEXT("added_magic_damage"),ColdSteelWeaponText::AddedMagic,TEXT(""),EGroup::Ballistics};
    inline constexpr FField AmmoAdjustedDamage{TEXT("ammo_adjusted_damage"),ColdSteelWeaponText::AmmoAdjustedDamage,TEXT(""),EGroup::Ballistics};
    inline constexpr FField Rate{TEXT("fire_rate"),TEXT("理论射速"),TEXT(" 发/分"),EGroup::Ballistics};
    inline constexpr FField BurstRate{TEXT("burst_rate"),TEXT("组内理论射速"),TEXT(" 发/分"),EGroup::Ballistics};
    inline constexpr FField ProjectileSpeed{TEXT("projectile_speed"),ColdSteelWeaponText::ProjectileSpeed,TEXT(" m/s"),EGroup::Ballistics};
    inline constexpr FField CriticalBonus{TEXT("weakpoint_damage"),ColdSteelWeaponText::CriticalBonus,TEXT("%"),EGroup::Ballistics};
    inline constexpr FField AmmoEffect{TEXT("ammo_effect"),ColdSteelWeaponText::AmmoEffect,TEXT(""),EGroup::Ballistics};
    inline constexpr FField RecoilIndex{TEXT("recoil"),ColdSteelWeaponText::RecoilIndex,TEXT(""),EGroup::Recoil};
    inline constexpr FField Stability{TEXT("stability"),ColdSteelWeaponText::Stability,TEXT(" /100"),EGroup::Recoil};
    inline constexpr FField FirstJump{TEXT("first_jump"),TEXT("首发上跳"),TEXT("°"),EGroup::Recoil};
    inline constexpr FField FollowJump{TEXT("follow_jump"),TEXT("连射上跳/发"),TEXT("°"),EGroup::Recoil};
    inline constexpr FField ADSFirst{TEXT("ads_first_horizontal"),TEXT("ADS首发水平/发"),TEXT("°"),EGroup::Recoil,TEXT("ADS 首发水平/发")};
    inline constexpr FField ADSLimit{TEXT("ads_horizontal_limit"),TEXT("ADS水平上限/发"),TEXT("°"),EGroup::Recoil,TEXT("ADS 水平上限/发")};
    inline constexpr FField HipSpreadMultiplier{TEXT("hip_spread"),ColdSteelWeaponText::HipSpreadMultiplier,TEXT("×"),EGroup::Recoil};
    inline constexpr FField Recovery{TEXT("recoil_recovery"),TEXT("枪械稳定性·回稳90%"),TEXT(" ms"),EGroup::Recoil,TEXT("回稳至 90% 耗时")};
    inline constexpr FField PelletSpreadMultiplier{TEXT("pellet_spread"),ColdSteelWeaponText::PelletSpreadMultiplier,TEXT("×"),EGroup::Recoil};
    inline constexpr FField SpreadGrowth{TEXT("spread_growth"),TEXT("连点扩散增速"),TEXT("%"),EGroup::Recoil};
    inline constexpr FField MobileRecoil{TEXT("mobile_recoil"),TEXT("移动/滞空后坐"),TEXT("%"),EGroup::Recoil};
    inline constexpr FField EnhancementLimit{TEXT("enhancement_limit"),ColdSteelWeaponText::EnhancementLimit,TEXT(""),EGroup::Enhancement};
    inline constexpr FField BasePhysicalDefense{TEXT("base_physical_defense"),TEXT("基础物理防御"),TEXT(""),EGroup::Enhancement};
    inline constexpr FField BaseMagicDefense{TEXT("base_magic_defense"),TEXT("基础魔法防御"),TEXT(""),EGroup::Enhancement};
    inline constexpr FField DefenseGrowth{TEXT("defense_per_level"),TEXT("每级强化防御"),TEXT(""),EGroup::Enhancement};
    inline constexpr FField MagicDefenseGrowth{TEXT("magic_defense_per_level"),TEXT("每级强化魔法防御"),TEXT(""),EGroup::Enhancement};
    inline constexpr FField AttackFormula{TEXT("formula_attack"),TEXT("攻击力计算公式"),TEXT(""),EGroup::Formula,TEXT("基础攻击力")};
    inline constexpr FField EnhancedAttackFormula{TEXT("formula_attack_enhanced"),TEXT("强化后攻击力公式 · L=强化等级"),TEXT(""),EGroup::Formula,TEXT("强化后攻击力")};
    inline constexpr FField MagicAttackFormula{TEXT("formula_magic"),ColdSteelWeaponText::MagicAttackFormula,TEXT(""),EGroup::Formula,TEXT("基础魔攻")};
    inline constexpr FField EnhancedMagicFormula{TEXT("formula_magic_enhanced"),ColdSteelWeaponText::EnhancedMagicAttackFormula,TEXT(""),EGroup::Formula,TEXT("强化后魔攻")};
    inline constexpr FField PhysicalDefenseFormula{TEXT("formula_defense"),ColdSteelWeaponText::PhysicalDefenseFormula,TEXT(""),EGroup::Formula,TEXT("物理防御公式")};
    inline constexpr FField MagicDefenseFormula{TEXT("formula_magic_defense"),ColdSteelWeaponText::MagicDefenseFormula,TEXT(""),EGroup::Formula,TEXT("魔法防御公式")};
    inline constexpr FField ThrowDamage{TEXT("throw_damage"),TEXT("中心魔伤"),TEXT(""),EGroup::Ballistics};
    inline constexpr FField ThrowBurstDamage{TEXT("throw_burst_damage"),TEXT("引爆魔伤"),TEXT(""),EGroup::Ballistics};
    inline constexpr FField ThrowBurnDps{TEXT("throw_burn_dps"),TEXT("每秒燃烧"),TEXT(" /s"),EGroup::Ballistics};
    inline constexpr FField ThrowFullBurn{TEXT("throw_full_burn"),TEXT("理论满烧"),TEXT(""),EGroup::Ballistics};
    inline constexpr FField ThrowRadius{TEXT("throw_radius"),TEXT("作用半径"),TEXT(" m"),EGroup::Handling};
    inline constexpr FField ThrowFuse{TEXT("throw_fuse"),TEXT("引信时间"),TEXT(" s"),EGroup::Handling};
    inline constexpr FField ThrowDuration{TEXT("throw_duration"),TEXT("燃烧持续"),TEXT(" s"),EGroup::Handling};
    inline constexpr FField ThrowKnockback{TEXT("throw_knockback"),TEXT("爆炸击退"),TEXT(" m/s"),EGroup::Ballistics};
    inline constexpr FField ThrowToughness{TEXT("throw_toughness"),TEXT("削韧冲击"),TEXT(""),EGroup::Ballistics};
    inline constexpr FField ThrowStun{TEXT("throw_stun"),TEXT("基础眩晕"),TEXT(" s"),EGroup::Handling};
    inline constexpr FField ThrowHumanoidStun{TEXT("throw_humanoid_stun"),TEXT("类人眩晕"),TEXT(" s"),EGroup::Handling};
    inline constexpr FField ThrowFormula{TEXT("formula_throw_primary"),TEXT("主效果计算公式"),TEXT(""),EGroup::Formula};
    inline constexpr FField ThrowFormulaSecondary{TEXT("formula_throw_secondary"),TEXT("次级效果公式"),TEXT(""),EGroup::Formula};
    inline constexpr FField ThrowFormulaTertiary{TEXT("formula_throw_tertiary"),TEXT("波及与判定公式"),TEXT(""),EGroup::Formula};
    inline constexpr FField Damage{TEXT("damage"),ColdSteelWeaponText::TotalDamage,TEXT(""),EGroup::Other};
    inline constexpr FField AttackInterval{TEXT("attack_interval"),ColdSteelWeaponText::AttackInterval,TEXT(" ms"),EGroup::Other};
    inline constexpr FField BurstInterval{TEXT("burst_interval"),TEXT("组内射击间隔"),TEXT(" ms"),EGroup::Other};
    inline constexpr FField Capacity{TEXT("capacity"),ColdSteelWeaponText::Capacity,TEXT(" 发"),EGroup::Other};
    inline constexpr FField Fuel{TEXT("torch_fuel"),TEXT("剩余燃时"),TEXT(""),EGroup::Other};
    inline constexpr FField ItemType{TEXT("item_type"),TEXT("分类"),TEXT(""),EGroup::Other};
    inline constexpr FField WeaponType{TEXT("weapon_type"),TEXT("武器类型"),TEXT(""),EGroup::Other};
    inline constexpr FField EquipSlot{TEXT("equip_slot"),TEXT("装备槽位"),TEXT(""),EGroup::Other};
    inline constexpr FField Affix{TEXT("affix"),TEXT("当前词缀"),TEXT(""),EGroup::Other};
    inline constexpr FField Special{TEXT("special"),TEXT("特殊效果"),TEXT(""),EGroup::Other};
}
struct FSection { EGroup Group; const TCHAR* Key; const TCHAR* Title; bool Folded; };
TConstArrayView<FSection> Sections();
TConstArrayView<const FField*> FieldList();
const FField* Find(FName Id);
FName LegacyFieldId(const FString& Label);
bool SameField(const FColdSteelTooltipRow& A,const FColdSteelTooltipRow& B);
int32 ComparisonRank(EKind Kind,FName Field);
namespace Layout
{
    inline constexpr float WideThreshold=435.f, NarrowThreshold=320.f;
    inline constexpr float TitleWidth=93.f, GroupGap=12.f, ValueGap=10.f;
    inline constexpr float LabelWidth=122.f, NarrowLabelWidth=108.f;
    inline constexpr float SideInset=16.f, BodyInset=12.f, TabGap=16.f;
    inline constexpr float RowPadding=2.f, GroupBottom=8.f, DrawerPadding=6.f;
    inline constexpr float HeaderIcon=98.f, NarrowHeaderIcon=62.f;
    inline constexpr float OverviewValue=23.f, OverviewText=16.f;
    inline constexpr float HoverWidth=424.f, Width=832.f, SingleWingWidth=540.f, NonEquipPinnedWidth=448.f, DualWingMinViewport=1280.f;
    inline bool Wide(float W){return W>WideThreshold;}
    inline float GroupRail(float W,float Scale){return Wide(W)?(TitleWidth+GroupGap)/Scale:0.f;}
    inline float ValueRail(float W,float Content,float Scale){return FMath::Min(Content*.46f,((W<=NarrowThreshold?NarrowLabelWidth:LabelWidth)+ValueGap)/Scale);}
}
}
