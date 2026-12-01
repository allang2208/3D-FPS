#include "ColdSteelDetailRules.h"
#include "ColdSteelItemTooltipData.h"

namespace ColdSteelDetail
{
TConstArrayView<const FField*> FieldList()
{
    using namespace Fields;
    static const FField* const Items[]={
        &EffectiveRange, &ADS,
        &Ammo, &Rounds, &Reload, &EmptyReload,
        &DrawTime, &NockTime, &BowChargeStamina, &RhythmWindow,
        &AttackDistance, &BlockStaminaCost, &BlockReduction, &SlashReach,
        &EquipmentMagicAttack, &ManaCost, &CastSpeed,
        &Defense, &MagicDefense, &ShieldGuardStamina, &ShieldParryWindow,
        &BasePhysical, &AddedPhysical, &AddedMagic, &AmmoAdjustedDamage, &Rate, &BurstRate, &ProjectileSpeed, &CriticalBonus, &AmmoEffect,
        &RecoilIndex, &Stability, &FirstJump, &FollowJump, &ADSFirst, &ADSLimit, &HipSpreadMultiplier, &Recovery, &PelletSpreadMultiplier, &SpreadGrowth, &MobileRecoil,
        &EnhancementLimit, &DefenseGrowth, &MagicDefenseGrowth,
        &AttackFormula, &EnhancedAttackFormula, &MagicAttackFormula, &EnhancedMagicFormula, &PhysicalDefenseFormula, &MagicDefenseFormula,
        &Damage, &AttackInterval, &BurstInterval, &Capacity, &Fuel, &ItemType, &WeaponType, &EquipSlot, &Affix, &Special,
    };
    return MakeArrayView(Items);
}
const FField* Find(FName Id)
{
    static const TMap<FName,const FField*> ById=[]{
        TMap<FName,const FField*> Map;
        for(auto* F:FieldList())Map.Add(FName(F->Id),F);
        return Map;
    }();
    return ById.FindRef(Id);
}
// Old and free-form catalogue rows can still arrive with just a label. Resolve once at ingestion.
FName LegacyFieldId(const FString& Label)
{
    static const TMap<FString,FName> ByLabel=[]{
        TMap<FString,FName> Map;
        for(auto* F:FieldList())Map.Add(F->Label,FName(F->Id));
        return Map;
    }();
    return ByLabel.FindRef(Label);
}
bool SameField(const FColdSteelTooltipRow& A,const FColdSteelTooltipRow& B)
{
    if(!A.FieldId.IsNone() && !B.FieldId.IsNone())return A.FieldId==B.FieldId;
    return A.Label==B.Label;
}
TConstArrayView<FSection> Sections()
{
    static constexpr FSection Items[]={
        {EGroup::Handling,TEXT("handling"),TEXT("射击与操控"),false},
        {EGroup::Ammo,TEXT("ammo"),TEXT("弹药与换弹"),false},
        {EGroup::Bow,TEXT("draw"),TEXT("弓术与消耗"),false},
        {EGroup::Melee,TEXT("melee"),TEXT("近战与格挡"),false},
        {EGroup::Casting,TEXT("casting"),TEXT("施法与资源"),false},
        {EGroup::Defense,TEXT("defense"),TEXT("防御"),false},
        {EGroup::Ballistics,TEXT("ballistics"),TEXT("伤害与弹道"),true},
        {EGroup::Recoil,TEXT("recoil"),TEXT("后坐与散布"),true},
    };
    return MakeArrayView(Items);
}
int32 ComparisonRank(EKind Kind,FName Id)
{
    static const FName Gun[]={Fields::Damage.Id,Fields::AttackInterval.Id,Fields::BurstInterval.Id,Fields::Capacity.Id,Fields::Reload.Id,Fields::EmptyReload.Id,Fields::EffectiveRange.Id,Fields::RecoilIndex.Id};
    static const FName Bow[]={Fields::Damage.Id,Fields::DrawTime.Id,Fields::NockTime.Id,Fields::EffectiveRange.Id,TEXT("bow_stamina")};
    static const FName Melee[]={Fields::Damage.Id,Fields::AttackInterval.Id,TEXT("melee_stamina"),Fields::AttackDistance.Id,TEXT("quick_hit_mode")};
    static const FName Magic[]={Fields::EquipmentMagicAttack.Id,TEXT("bonus:magicCooldownPercent"),TEXT("bonus:magicCostPercent"),TEXT("bonus:castSpeedPercent"),Fields::Damage.Id};
    static const FName Armor[]={Fields::Defense.Id,Fields::MagicDefense.Id,Fields::ShieldGuardStamina.Id,Fields::ShieldParryWindow.Id,TEXT("bonus:moveSpeedPercent"),TEXT("bonus:sprintStaminaCost"),TEXT("bonus:maxHp"),TEXT("bonus:maxHpPercent")};
    static const FName Tool[]={TEXT("harvest_damage"),TEXT("harvest_yield"),TEXT("harvest_reach"),TEXT("bonus_harvest"),TEXT("melee_stamina"),Fields::Damage.Id};
    TConstArrayView<FName> Order;
    switch(Kind)
    {
        case EKind::Firearm:Order=Gun;break;
        case EKind::Bow:Order=Bow;break;
        case EKind::Melee:Order=Melee;break;
        case EKind::Magic:Order=Magic;break;
        case EKind::Armor:Order=Armor;break;
        case EKind::Tool:Order=Tool;break;
        default:break;
    }
    const int32 Index=Order.IndexOfByKey(Id);
    return Index==INDEX_NONE?MAX_int32:Index;
}
}
