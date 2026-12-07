#include "../UI/ColdSteelStatusModel.h"
#include "../UI/ColdSteelEnhancementSystem.h"
#include "../Weapons/MeleeWeaponStats.h"
#include "../Combat/CombatStatusFormula.h"
#include "../FPSGAMECharacter.h"
#include "../Multiplayer/ColdSteelPlayerState.h"
#include "ColdSteelSkillRules.h"
#include "ColdSteelSkillTree.h"
#include "ColdSteelSpellCrafting.h"
#include "Engine/GameInstance.h"

FIceArmorCast UColdSteelStatusModel::IceArmorStats(int32 AtLevel,bool bApplySpecs) const
{
    const auto& T=IceArmorSkill.IceArmor;
    const int32 L=FMath::Clamp(AtLevel<0?MasteryProgress(TEXT("iceArmor")).Level:AtLevel,1,IceArmorSkill.MaxLevel);
    const float K=L-1,G=K/FMath::Max(1,IceArmorSkill.MaxLevel-1),M=Derived(TEXT("matk"));
    FIceArmorCast C;C.PhysicalDefense=FMath::FloorToFloat(T.PhysicalBase+K*T.PhysicalPerLevel+M*T.PhysicalMagic);
    C.MagicDefense=FMath::FloorToFloat(T.MagicBase+K*T.MagicPerLevel+M*T.MagicMagic);
    C.Duration=T.DurationBase+FMath::FloorToFloat(T.DurationGrowth*G);C.Radius=T.RadiusBase+G*T.RadiusGrowth;
    C.PulseSeconds=T.PulseSeconds;C.ChillSeconds=T.ChillSeconds+G*T.ChillGrowth;C.SlowPerStack=T.SlowPerStack;
    const float BaseLevelMana=T.ManaBase+K*T.ManaPerLevel;
    C.Cooldown=T.Cooldown-FMath::FloorToFloat(T.CooldownReduction*G);C.ManaCost=SpellManaCost(TEXT("iceArmor"),L);
    const auto Rune=ColdSteelMelee::EquippedModifiers(this);float Reduction=0;
    const int32 Chain=ColdSteelSpellCrafting::ChainSpellStacks(RuntimePawn());
    C.MagicAttack=M;
    C.CriticalChance=Derived(TEXT("crit"));
    C.CriticalDamageBonus=CriticalStrikeEffect().CriticalDamageBonus;
    C.MagicDamageBonus=(1.f+SetEffect(TEXT("magicDamage")))*Rune.MagicDamage-1.f;
    double DamageFactor=MagicImplementMultiplier();
    float ChillDurationBonus=0.f,HealShieldBonus=0.f;
    if(const auto* Item=Equipped();Item&&ColdSteelInventory::Text(*Item,TEXT("weaponType"))==TEXT("staff"))
        if(auto* E=GetGameInstance()->GetSubsystem<UColdSteelEnhancementSystem>())
        {
            auto Craft=[&](const TCHAR* Key){return E->CraftEffect(*Item,Key);};
            C.ToughnessScale=1.f+float(FMath::Max(0.,Craft(TEXT("iceToughnessPercent"))));
            ChillDurationBonus=float(FMath::Max(0.,Craft(TEXT("iceChillDurationBonusSec"))));
            HealShieldBonus=float(FMath::Max(0.,Craft(TEXT("magicHealShieldPercent"))));
            ColdSteelSpellCrafting::ApplyCriticalStats(C,*E,*Item,Chain);
            Reduction=float(Craft(TEXT("magicCooldownPercent")));
            C.CastSpeed=FMath::Max(.1f,1.f+float(Craft(TEXT("castSpeedPercent"))));
            DamageFactor*=(1.+Craft(TEXT("magicDamagePercent"))+Craft(TEXT("iceDamagePercent")))*(1.+Chain*Craft(TEXT("chainSpellDamagePercent")));
            ColdSteelSpellCrafting::ApplyChainAndCastHaste(C,*E,*Item);
        }
    C.StaffDamageFactor=float(DamageFactor);

    if(bApplySpecs)
    {
        const auto* Spec=ColdSteelSkillTree::FindSpec(TEXT("iceArmor"));
        auto NodeParam=[Spec](FName NodeId,const TCHAR* Key,float Default)
        {
            const auto* N=Spec?Spec->Find(NodeId):nullptr;
            return N?N->Param(Key,Default):Default;
        };

        // 1. Bastion line: 永冻重铠 (+defense & DR) & 寒刺反噬 (melee thorns + extra chill + ranged chill)
        const int32 PlateRank=SpecRank(TEXT("iceArmor"),TEXT("permafrostPlate"));
        if(PlateRank>0)
        {
            const float DefScale=1.f+SpecStat(TEXT("iceArmor"),TEXT("defensePercent"))/100.f;
            C.PhysicalDefense=FMath::FloorToFloat(C.PhysicalDefense*DefScale);
            C.MagicDefense=FMath::FloorToFloat(C.MagicDefense*DefScale);
            C.DamageReduction=FMath::Clamp(float(PlateRank)*NodeParam(TEXT("permafrostPlate"),TEXT("damageReductionPerRank"),5.f)/100.f,0.f,.50f);
        }
        const int32 ThornsRank=SpecRank(TEXT("iceArmor"),TEXT("glacialThorns"));
        if(ThornsRank>0)
        {
            C.ThornsMagicRatio=(ThornsRank>=2?NodeParam(TEXT("glacialThorns"),TEXT("magicRatioRank2"),60.f)
                :NodeParam(TEXT("glacialThorns"),TEXT("magicRatioRank1"),35.f))/100.f;
            C.ThornsDefRatio=(ThornsRank>=2?NodeParam(TEXT("glacialThorns"),TEXT("defRatioRank2"),65.f)
                :NodeParam(TEXT("glacialThorns"),TEXT("defRatioRank1"),40.f))/100.f;
            C.ThornsExtraMeleeChill=FMath::Clamp(FMath::RoundToInt(NodeParam(TEXT("glacialThorns"),TEXT("extraMeleeChill"),1.f)),0,5);
            C.ThornsToughness=ThornsRank>=2?NodeParam(TEXT("glacialThorns"),TEXT("toughnessRank2"),130.f)
                :NodeParam(TEXT("glacialThorns"),TEXT("toughnessRank1"),70.f);
            C.ThornsRangedChill=FMath::Clamp(FMath::RoundToInt(NodeParam(TEXT("glacialThorns"),TEXT("rangedChillStacks"),1.f)),0,5);
            C.ThornsIcd=FMath::Max(.15f,NodeParam(TEXT("glacialThorns"),TEXT("icdSeconds"),.8f));
        }

        // 2. Frost line: 凛寒扩域 (+radius, faster pulse, +chill duration) & 极寒压制 (pulse damage, weakness, deep chill bonus)
        const int32 AuraRank=SpecRank(TEXT("iceArmor"),TEXT("bitterAura"));
        if(AuraRank>0)
        {
            C.Radius*=1.f+SpecStat(TEXT("iceArmor"),TEXT("auraRadiusPercent"))/100.f;
            C.PulseSeconds=FMath::Max(.6f,C.PulseSeconds-float(AuraRank)*NodeParam(TEXT("bitterAura"),TEXT("pulseReductionPerRank"),.2f));
            C.ChillSeconds+=float(AuraRank)*NodeParam(TEXT("bitterAura"),TEXT("chillDurationPerRank"),.6f);
        }
        const int32 BindRank=SpecRank(TEXT("iceArmor"),TEXT("frostbindChill"));
        if(BindRank>0)
        {
            C.PulseBaseDamage=BindRank>=2?NodeParam(TEXT("frostbindChill"),TEXT("baseDamageRank2"),16.f)
                :NodeParam(TEXT("frostbindChill"),TEXT("baseDamageRank1"),8.f);
            C.PulseMagicRatio=(BindRank>=2?NodeParam(TEXT("frostbindChill"),TEXT("magicRatioRank2"),36.f)
                :NodeParam(TEXT("frostbindChill"),TEXT("magicRatioRank1"),20.f))/100.f;
            C.PulseWeaknessStacks=FMath::Clamp(FMath::RoundToInt(NodeParam(TEXT("frostbindChill"),TEXT("weaknessStacks"),1.f)),0,5);
            C.DeepChillThreshold=FMath::Clamp(FMath::RoundToInt(NodeParam(TEXT("frostbindChill"),TEXT("deepChillThreshold"),5.f)),1,10);
            C.DeepExtraChill=FMath::Clamp(FMath::RoundToInt(NodeParam(TEXT("frostbindChill"),TEXT("deepExtraChill"),1.f)),0,5);
            C.DeepChillToughness=BindRank>=2?NodeParam(TEXT("frostbindChill"),TEXT("deepToughnessRank2"),110.f)
                :NodeParam(TEXT("frostbindChill"),TEXT("deepToughnessRank1"),60.f);
        }

        // 3. Flow line: 凝霜绵延 (+duration, -cooldown%, -mana%) & 冰心回涌 (MP/HP regen + CD refund)
        const int32 EndureRank=SpecRank(TEXT("iceArmor"),TEXT("enduringFrost"));
        if(EndureRank>0)
        {
            C.Duration+=SpecStat(TEXT("iceArmor"),TEXT("durationSeconds"));
            const float CdPct=FMath::Clamp(float(EndureRank)*NodeParam(TEXT("enduringFrost"),TEXT("cooldownReductionPercentPerRank"),5.f)/100.f,0.f,.35f);
            C.Cooldown=FMath::Max(4.f,C.Cooldown*(1.f-CdPct));
            const float ManaCut=FMath::Clamp(float(EndureRank)*NodeParam(TEXT("enduringFrost"),TEXT("manaReductionPercentPerRank"),8.f)/100.f,0.f,.75f);
            ColdSteelSpellCrafting::ApplySpecManaDiscount(C.ManaCost,BaseLevelMana,ManaCut);
        }
        const int32 RecRank=SpecRank(TEXT("iceArmor"),TEXT("frostRecovery"));
        if(RecRank>0)
        {
            C.ManaRegenPerSecond=RecRank>=2?NodeParam(TEXT("frostRecovery"),TEXT("manaPerSecRank2"),4.5f)
                :NodeParam(TEXT("frostRecovery"),TEXT("manaPerSecRank1"),2.5f);
            C.HpRegenPerSecond=RecRank>=2?NodeParam(TEXT("frostRecovery"),TEXT("hpPerSecRank2"),5.5f)
                :NodeParam(TEXT("frostRecovery"),TEXT("hpPerSecRank1"),3.f);
            C.CooldownRefundPerTrigger=RecRank>=2?NodeParam(TEXT("frostRecovery"),TEXT("cooldownRefundRank2"),1.4f)
                :NodeParam(TEXT("frostRecovery"),TEXT("cooldownRefundRank1"),.8f);
            C.MaxCooldownRefundTriggers=FMath::Clamp(FMath::RoundToInt(NodeParam(TEXT("frostRecovery"),TEXT("maxRefundTriggers"),6.f)),0,16);
        }

        // 4. Capstone core: 碎甲寒爆 (Frost Shield + 5.5m shatter nova on shield break / expiry / recast)
        if(SpecRank(TEXT("iceArmor"),TEXT("shatterAegisCore"))>0)
        {
            C.bShatterAegisCore=true;
            const float HpRatio=FMath::Clamp(NodeParam(TEXT("shatterAegisCore"),TEXT("shieldHpPercent"),18.f)/100.f,0.f,1.f);
            const float DefRatio=FMath::Clamp(NodeParam(TEXT("shatterAegisCore"),TEXT("shieldDefPercent"),120.f)/100.f,0.f,5.f);
            C.FrostShieldMax=FMath::Max(1.f,FMath::FloorToFloat((Derived(TEXT("maxHp"))*HpRatio+C.PhysicalDefense*DefRatio)*(1.f+HealShieldBonus)));
            C.NovaRadiusCM=FMath::Max(150.f,NodeParam(TEXT("shatterAegisCore"),TEXT("novaRadiusMeters"),5.5f)*100.f);
            C.NovaMagicRatio=FMath::Clamp(NodeParam(TEXT("shatterAegisCore"),TEXT("novaMagicPercent"),110.f)/100.f,.1f,5.f);
            C.NovaDefRatio=FMath::Clamp(NodeParam(TEXT("shatterAegisCore"),TEXT("novaDefPercent"),150.f)/100.f,0.f,5.f);
            C.NovaToughness=FMath::Max(0.f,NodeParam(TEXT("shatterAegisCore"),TEXT("novaToughness"),260.f));
            C.NovaChillStacks=FMath::Clamp(FMath::RoundToInt(NodeParam(TEXT("shatterAegisCore"),TEXT("novaChillStacks"),4.f)),0,10);
            C.NovaFreezeThreshold=FMath::Clamp(FMath::RoundToInt(NodeParam(TEXT("shatterAegisCore"),TEXT("freezeThreshold"),4.f)),1,10);
            C.NovaFreezeSeconds=FMath::Max(0.f,NodeParam(TEXT("shatterAegisCore"),TEXT("freezeSeconds"),1.5f));
        }
    }

    C.ChillSeconds+=ChillDurationBonus;
    C.Cooldown*=ColdSteelSpellCrafting::AuraCooldownMultiplier(Reduction,float(SetEffect(TEXT("cooldown"))),
        Rune.SkillCooldown,Rune.MagicCooldown);
    // Guardrail: cap uptime <= 0.85 so Ice Armor cannot be recasted permanently while active.
    C.Cooldown=FMath::Max(C.Cooldown,C.Duration/.85f);
    ApplySpellCastSpeed(C.CastSpeed);
    C.CastExperience=T.CastExperience;C.MeleeExperience=T.MeleeExperience;C.RangedExperience=T.RangedExperience;C.ExperienceCap=T.ExperienceCap;C.TrainingSourceInterval=T.TrainingSourceInterval;
    return C;
}
bool UColdSteelStatusModel::BeginIceArmorCast(const FIceArmorCast& Spell)
{
    if(IceArmorCooldown()>0||!CanSpendMana(Spell.ManaCost))return false;
    if(const auto* P=RuntimePawn())if(const auto* S=P->FindComponentByClass<UCombatStatusFormula>();S&&S->IsImmune())return false;
    SyncRuntime();auto P=Snapshot();const float Paid=HasInfiniteMana()?0.f:Spell.ManaCost;if(Paid>0.f)P.Mana-=Paid;
    P.IceArmorCooldown=P.IceArmorCooldownDuration=HasNoAbilityCooldown()?0.f:Spell.Cooldown;
    const bool bOk=CommitState(MoveTemp(P));
    if(bOk)ArmStaffCrownManaRefund(Paid);
    return bOk;
}
void UColdSteelStatusModel::ApplyIceArmorReflux(float CooldownSeconds)
{
    if(CooldownSeconds<=0.f||HasNoAbilityCooldown())return;
    SyncRuntime();auto P=Snapshot();
    const float Before=P.IceArmorCooldown;
    if(Before<=0.f)return;
    const float FloorCd=FMath::Min(Before,4.f);
    P.IceArmorCooldown=FMath::Max(FloorCd,Before-CooldownSeconds);
    if(P.IceArmorCooldown<Before)
    {
        ++CooldownReductionRevisions.FindOrAdd(TEXT("iceArmor"));
        StageTraining(MoveTemp(P));
        if(bNetShadowProfile)
            if(auto* Pawn=RuntimePawn())
                if(auto* PS=Pawn->GetPlayerState<AColdSteelPlayerState>())PS->MarkGuestProfileDirty();
    }
}
void UColdSteelStatusModel::FinishIceArmorTraining(int32 Experience)
{
    if(Experience<=0)return;SyncRuntime();auto P=Snapshot();ColdSteelSkills::AddExperience(P,IceArmorSkill,Experience);StageTraining(MoveTemp(P));
}
