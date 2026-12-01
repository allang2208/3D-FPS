#include "../UI/ColdSteelStatusModel.h"
#include "ColdSteelSkillTree.h"
#include "ElementalArrowTypes.h"
#include "ColdSteelSkillRules.h"
#include "ColdSteelSpellRewards.h"

FElementalArrowCast UColdSteelStatusModel::ElementalArrowStats(EArrowElement Element,int32 AtLevel,bool bApplySpecs) const
{
    const auto& D=MasteryDefinition(TEXT("elementalArrow"));const auto& T=D.ElementalArrow;
    const int32 L=FMath::Clamp(AtLevel<0?MasteryProgress(D.Id).Level:AtLevel,1,D.MaxLevel);
    const auto* Spec=ColdSteelSkillTree::FindSpec(TEXT("elementalArrow"));
    auto NodeParam=[Spec](FName NodeId,const TCHAR* Key,float Default)
    {
        const auto* N=Spec?Spec->Find(NodeId):nullptr;
        return N?N->Param(Key,Default):Default;
    };
    // Own specializations: 爆燃箭 fire multiplier, 霜凝 chill, 导电 stun; 节能 in ElementalArrowManaCost.
    const float Multiplier=ElementalArrow::DamageMultiplier(T,Element,L)+(bApplySpecs&&Element==EArrowElement::Fire?SpecStat(TEXT("elementalArrow"),TEXT("fireMultiplier")):0.f);
    // Fireball specs are NOT applied in full here; fire arrows take the inherited 50% share below,
    // and the shared burst radius of ice/lightning arrows stays unaffected by fireball specs.
    FElementalArrowCast C;C.Element=Element;C.Fire=FireballStats(-1,false);
    C.Fire.Radius*=T.RadiusMultiplier;
    if(bApplySpecs&&Element==EArrowElement::Fire)
    {
        C.Fire.Radius*=1.f+InheritedFireSpecStat(TEXT("radiusPercent"))/100.f;
        if(Spec&&Spec->InheritNodes.Contains(FName(TEXT("ignite"))))
            if(const int32 Stacks=FMath::RoundToInt(SpecStat(TEXT("fireball"),TEXT("burnStacks")));Stacks>0)
            {
                const auto* Ignite=ColdSteelSkillTree::FindSpec(TEXT("fireball"))->Find(TEXT("ignite"));
                C.Fire.SpecBurnStacks=Stacks;C.Fire.SpecBurnMagicAttack=Derived(TEXT("matk"));
                C.Fire.SpecBurnSeconds=Ignite?Ignite->Param(TEXT("burnSeconds"),3.5f):3.5f;
                C.Fire.SpecBurnMultiplier=(Ignite?Ignite->Param(TEXT("burnMultiplier"),.5f):.5f)*Spec->InheritScale;
            }
        if(SpecRank(TEXT("elementalArrow"),TEXT("embers"))>0)
        {
            C.bEmbers=true;
            C.EmbersRadiusCM=FMath::Max(50.f,NodeParam(TEXT("embers"),TEXT("radiusMeters"),2.f)*100.f);
            C.EmbersSeconds=FMath::Max(.5f,NodeParam(TEXT("embers"),TEXT("seconds"),3.f));
            C.EmbersStacks=FMath::Clamp(FMath::RoundToInt(NodeParam(TEXT("embers"),TEXT("stacks"),1.f)),1,5);
            C.EmbersBurnMagicAttack=Derived(TEXT("matk"));
        }
    }
    C.Radius=C.Fire.Radius;
    if(Element==EArrowElement::Fire){C.Fire.Damage=FMath::FloorToFloat(C.Fire.Damage*Multiplier);C.ManaCost=C.Fire.ManaCost;C.Cooldown=C.Fire.Cooldown;}
    else if(Element==EArrowElement::Ice)
    {
        C.Ice=IceSpikeStats(-1,false);C.Ice.Damage=FMath::FloorToFloat(C.Ice.Damage*Multiplier);
        C.Ice.ChillDuration=T.ChillSeconds+(bApplySpecs?SpecStat(TEXT("elementalArrow"),TEXT("chillSeconds")):0.f);
        C.Ice.ChillSlow=T.ChillSlow;C.Ice.bRefreshChillDuration=true;
        if(bApplySpecs&&SpecRank(TEXT("elementalArrow"),TEXT("freeze"))>0)
        {
            C.FreezeSeconds=FMath::Max(.1f,NodeParam(TEXT("freeze"),TEXT("seconds"),.8f));
            C.FreezePerTargetCooldown=FMath::Max(0.f,NodeParam(TEXT("freeze"),TEXT("perTargetCooldown"),8.f));
        }
        C.ManaCost=C.Ice.ManaCost;C.Cooldown=C.Ice.Cooldown;
    }
    else if(Element==EArrowElement::Lightning)
    {
        C.Lightning=LightningStats(-1,true,false);C.Lightning.Damage=FMath::FloorToFloat(C.Lightning.Damage*Multiplier);
        C.Lightning.StunSeconds=T.StunSeconds+(bApplySpecs?SpecStat(TEXT("elementalArrow"),TEXT("stunSeconds")):0.f);
        C.Lightning.StunExtensionSeconds=0;
        if(bApplySpecs&&SpecRank(TEXT("elementalArrow"),TEXT("arc"))>0)
        {
            C.ArcBounceRadiusCM=FMath::Max(100.f,NodeParam(TEXT("arc"),TEXT("radiusMeters"),6.f)*100.f);
            C.ArcBounceDamageRatio=FMath::Clamp(NodeParam(TEXT("arc"),TEXT("damagePercent"),50.f)/100.f,.05f,1.5f);
        }
        C.ManaCost=C.Lightning.ManaCost;C.Cooldown=C.Lightning.Cooldown;
    }
    if(bApplySpecs&&SpecRank(TEXT("elementalArrow"),TEXT("volley"))>0)
    {
        C.bTripleVolley=true;
        C.VolleyDamageRatio=FMath::Clamp(NodeParam(TEXT("volley"),TEXT("damagePercent"),50.f)/100.f,.1f,1.f);
    }
    if(bApplySpecs)C.ManaCost=ElementalArrowManaCost(C.ManaCost);
    else C.ManaCost=ElementalArrow::ManaCost(T,C.ManaCost);
    return C;
}
bool UColdSteelStatusModel::BuildTripleVolleyCasts(const FElementalArrowCast& Primary,float DrawCharge,float ExtraManaRequired,TArray<FElementalArrowCast>& OutCasts,float& OutDamageScale) const
{
    OutCasts.Reset();
    OutDamageScale=1.f;
    if(!Primary.bTripleVolley||DrawCharge<1.f-.01f||!ElementalArrow::IsElement(Primary.Element))return false;
    const EArrowElement Order[3]={
        Primary.Element,
        Primary.Element==EArrowElement::Fire?EArrowElement::Ice:EArrowElement::Fire,
        Primary.Element==EArrowElement::Lightning?EArrowElement::Ice:EArrowElement::Lightning
    };
    FElementalArrowCast Built[3];
    float TotalMana=FMath::Max(0.f,ExtraManaRequired);
    for(int32 I=0;I<3;++I)
    {
        const EArrowElement E=Order[I];
        if(I==0)
        {
            Built[I]=Primary;
        }
        else
        {
            FString UnusedReason;
            if(!CanPrepareElementalArrow(E,UnusedReason))return false;
            Built[I]=ElementalArrowStats(E);
        }
        TotalMana+=Built[I].ManaCost;
    }
    if(!CanSpendMana(TotalMana))return false;
    const float Ratio=FMath::Clamp(Primary.VolleyDamageRatio,.1f,1.f);
    for(int32 I=0;I<3;++I)
    {
        Built[I].Fire.Damage=FMath::Max(1.f,FMath::FloorToFloat(Built[I].Fire.Damage*Ratio));
        Built[I].Ice.Damage=FMath::Max(1.f,FMath::FloorToFloat(Built[I].Ice.Damage*Ratio));
        Built[I].Lightning.Damage=FMath::Max(1.f,FMath::FloorToFloat(Built[I].Lightning.Damage*Ratio));
        OutCasts.Add(Built[I]);
    }
    // Single fused arrow retains 100% of the bow's own physical arrow damage;
    // only the three fused elemental magic damages above are reduced by 50% each.
    OutDamageScale=1.f;
    return true;
}
float UColdSteelStatusModel::ElementalArrowManaCost(float SpellCost) const
{
    auto T=MasteryDefinition(TEXT("elementalArrow")).ElementalArrow;
    T.ManaCostMultiplier=FMath::Max(.1f,T.ManaCostMultiplier+SpecStat(TEXT("elementalArrow"),TEXT("manaMultiplier")));
    return ElementalArrow::ManaCost(T,SpellCost);
}
void UColdSteelStatusModel::StageElementalArrowTraining(FColdSteelProfile& P,int32 Hits,int32 Kills) const
{
    const auto& D=MasteryDefinition(TEXT("elementalArrow"));
    ColdSteelSkills::AddExperience(P,D,ColdSteelSpellRewards::HitTrainingExperience(D,Hits,Kills,Hits>=2));
}
float UColdSteelStatusModel::ElementalArrowCooldown(EArrowElement Element) const
{return Element==EArrowElement::Fire?FireballCooldown():Element==EArrowElement::Ice?IceSpikeCooldown():Element==EArrowElement::Lightning?LightningCooldown():0.f;}
float UColdSteelStatusModel::ElementalArrowCooldownDuration(EArrowElement Element) const
{return Element==EArrowElement::Fire?Current.FireballCooldownDuration:Element==EArrowElement::Ice?Current.IceSpikeCooldownDuration:Current.LightningCooldownDuration;}
bool UColdSteelStatusModel::CanPrepareElementalArrow(EArrowElement Element,FString& Reason) const
{
    if(!ActiveBow()){Reason=TEXT("需要装备弓");return false;}
    if(Current.bMagicArrowRainReserved){Reason=TEXT("请先取消魔法箭雨");return false;}
    if(MasteryProgress(TEXT("elementalArrow")).Level<1){Reason=TEXT("未学习元素箭");return false;}
    if(!ElementalArrow::IsElement(Element)||MasteryProgress(ElementalArrow::Spell(Element)).Level<1){Reason=TEXT("对应魔法未学习");return false;}
    if((Element==EArrowElement::Fire&&Current.bFireballReserved)||(Element==EArrowElement::Ice&&Current.bIceSpikeReserved))
    {Reason=TEXT("对应魔法正在使用");return false;}
    if(ElementalArrowCooldown(Element)>0.f){Reason=TEXT("对应魔法冷却中");return false;}
    if(!CanSpendMana(ElementalArrowManaCost(SpellManaCost(ElementalArrow::Spell(Element)))))
    {Reason=TEXT("魔法不足");return false;}
    return true;
}
void UColdSteelStatusModel::StageElementalArrowCost(FColdSteelProfile& P,const FElementalArrowCast& C,float BowStaminaCost) const
{
    if(BowStaminaCost>0){P.Stamina=FMath::Max(0.f,P.Stamina-BowStaminaCost);P.StaminaRecoveryDelay=StaminaTuning.RecoveryDelay;}
    if(!HasInfiniteMana())P.Mana-=C.ManaCost;
    const float Cooldown=HasNoAbilityCooldown()?0.f:C.Cooldown;
    if(C.Element==EArrowElement::Fire)P.FireballCooldown=P.FireballCooldownDuration=Cooldown;
    else if(C.Element==EArrowElement::Ice)P.IceSpikeCooldown=P.IceSpikeCooldownDuration=Cooldown;
    else if(C.Element==EArrowElement::Lightning)P.LightningCooldown=P.LightningCooldownDuration=Cooldown;
}
