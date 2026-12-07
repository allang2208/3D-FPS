#pragma once

#include "../UI/ColdSteelEnhancementSystem.h"
#include "../Combat/CombatItemFormula.h"
#include "../Combat/CombatStatusFormula.h"
#include "Dom/JsonObject.h"
#include "GameFramework/Pawn.h"

namespace ColdSteelSpellCrafting
{
inline int32 ChainSpellStacks(const APawn* Pawn)
{
    const auto* Status=Pawn?Pawn->FindComponentByClass<UCombatStatusFormula>():nullptr;
    return Status?Status->ChainSpellStacks():0;
}

inline bool HasStaffSpecialty(const FColdSteelItem& Item,const TCHAR* Expected)
{
    const auto Data=CombatItemFormula::ReadOnly(Item);
    const TSharedPtr<FJsonObject>* Effects=nullptr;FString Specialty;
    return Data&&Data->TryGetObjectField(TEXT("_craftEffects"),Effects)
        &&(*Effects)->TryGetStringField(TEXT("staffSpecialty"),Specialty)&&Specialty==Expected;
}

// Unified 20% cooldown floor includes runes so stacked CDR never breaches 80% max reduction.
inline void ApplyCooldownMultipliers(float& Cooldown,double CooldownReduction,
    double SetCooldownReduction,double RuneMultiplier)
{
    const double Combined=double(1.0-CooldownReduction)*(1.0-SetCooldownReduction)*FMath::Max(0.,RuneMultiplier);
    Cooldown=FMath::Clamp(float(double(Cooldown)*FMath::Max(.2,Combined)),0.f,300.f);
}

// Buff cooldowns share the same unified 20% cooldown floor across staff, set, and runes.
inline double AuraCooldownMultiplier(float CooldownReduction,float SetCooldownReduction,
    double SkillCooldown,double MagicCooldown)
{
    return FMath::Max(.2,double(1.f-CooldownReduction)*double(1.f-SetCooldownReduction)*FMath::Max(0.,SkillCooldown)*FMath::Max(0.,MagicCooldown));
}

// Specialization MP discounts respect the unified 20% base-cost floor (never dropping below max(1, 20% base)).
inline void ApplySpecManaDiscount(float& ManaCost,float BaseLevelCost,float DiscountRatio)
{
    const float Ratio=FMath::Clamp(DiscountRatio,0.f,.75f);
    const float FloorCost=FMath::Max(1.f,FMath::FloorToFloat(FMath::Max(0.f,BaseLevelCost)*.20f));
    ManaCost=FMath::Max(FloorCost,FMath::FloorToFloat(ManaCost*(1.f-Ratio)));
}

// The caller retains staff eligibility and the position of each group of reads.
template <typename TCast>
inline void ApplyCriticalStats(TCast& Spell,const UColdSteelEnhancementSystem& Enhancement,
    const FColdSteelItem& Item,int32 ChainStacks=0)
{
    Spell.CriticalChance+=100*(Enhancement.Effect(Item,TEXT("critRate"))
        +Enhancement.CraftEffect(Item,TEXT("critChancePercent"))
        +Enhancement.CraftEffect(Item,TEXT("magicCritPercent")));
    const int32 OverheatStacks=FMath::Max(1,FMath::RoundToInt(Enhancement.CraftEffect(Item,TEXT("crownChainMaxStacks"),5.0)));
    if(ChainStacks>=OverheatStacks)
        Spell.CriticalChance+=100*Enhancement.CraftEffect(Item,TEXT("crownOverheatCritPercent"));
    Spell.MagicPenetration=Enhancement.Effect(Item,TEXT("magicPenetrationPercent"))
        +Enhancement.CraftEffect(Item,TEXT("magicPenetrationPercent"));
}

template <typename TCast>
inline void ApplyChainAndCastHaste(TCast& Spell,const UColdSteelEnhancementSystem& Enhancement,
    const FColdSteelItem& Item)
{
    // Heat Crown chain stacking is granted centrally in UColdSteelStatusModel::NotifyMagicReleased().
    Spell.bGrantChain=false;
    Spell.CastHasteStacks=Enhancement.CraftEffect(Item,TEXT("castHasteStacks"));
    Spell.CastHasteDuration=Enhancement.CraftEffect(Item,TEXT("castHasteDuration"),5000)/1000;
}

/** Wreath Crown one-shot mana refund on confirmed spell hit or friendly heal (server authoritative). */
FPSGAME_API void TryTriggerCrownManaRefund(AActor* Caster);
}
