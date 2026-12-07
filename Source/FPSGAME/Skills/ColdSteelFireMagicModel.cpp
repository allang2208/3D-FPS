#include "../UI/ColdSteelStatusModel.h"
#include "../Monsters/UnknownSpellCombat.h"
#include "../UI/ColdSteelEnhancementSystem.h"
#include "../Combat/CombatFormulaRuntime.h"
#include "../Combat/CombatStatusFormula.h"
#include "../Weapons/MeleeWeaponStats.h"
#include "../Monsters/MonsterCombatComponent.h"
#include "../FPSGAMECharacter.h"
#include "../Multiplayer/ColdSteelPlayerState.h"
#include "ColdSteelSpellRewards.h"
#include "ColdSteelSpellCrafting.h"
#include "ColdSteelSpellFeedback.h"
#include "ColdSteelSkillTree.h"
#include "FireMagicDamage.h"
#include "HolyLightTargets.h"
#include "Engine/GameInstance.h"
#include "Kismet/GameplayStatics.h"

const FColdSteelSkillDefinition& UColdSteelStatusModel::FireMagicDefinition(FName Id) const
{return Id==TEXT("dragonBreath")?DragonBreathSkill:Id==TEXT("flameArmor")?FlameArmorSkill:MeteorSkill;}
FColdSteelSkillProgress UColdSteelStatusModel::FireMagicProgress(FName Id) const
{return Current.Skills.FindRef(Id);}
float UColdSteelStatusModel::FireMagicCooldown(FName Id) const
{return HasNoAbilityCooldown()?0.f:Id==TEXT("dragonBreath")?Current.DragonBreathCooldown:(Id==TEXT("flameArmor")?Current.FlameArmorCooldown:Current.MeteorCooldown);}
float UColdSteelStatusModel::FireMagicCooldownDuration(FName Id) const
{return Id==TEXT("dragonBreath")?Current.DragonBreathCooldownDuration:Id==TEXT("flameArmor")?Current.FlameArmorCooldownDuration:Current.MeteorCooldownDuration;}

FFireMagicCast UColdSteelStatusModel::FireMagicStats(FName Id,int32 AtLevel,bool bApplySpecs) const
{
    const auto& D=FireMagicDefinition(Id);const auto& T=D.FireMagic;
    const int32 L=FMath::Clamp(AtLevel<0?FireMagicProgress(Id).Level:AtLevel,1,D.MaxLevel);
    const float Growth=float(L-1)/FMath::Max(1,D.MaxLevel-1);
    FFireMagicCast C;C.Skill=Id;C.MagicAttack=Derived(TEXT("matk"));
    const float Intelligence=Attribute(TEXT("int"));
    // Advanced damage tuning starts at level one; flame armor keeps its existing curve.
    const int32 DamageLevel=Id==TEXT("flameArmor")?L:L-1;
    C.Damage=FMath::FloorToFloat(T.DamageBase+DamageLevel*T.DamagePerLevel+C.MagicAttack*(T.MagicBase+DamageLevel*T.MagicPerLevel)+Intelligence*(T.IntelligenceBase+DamageLevel*T.IntelligencePerLevel));
    C.AuraDamage=FMath::FloorToFloat(T.AuraDamageBase+DamageLevel*T.AuraDamagePerLevel+C.MagicAttack*(T.AuraMagicBase+DamageLevel*T.AuraMagicPerLevel)+Intelligence*(T.AuraIntelligenceBase+DamageLevel*T.AuraIntelligencePerLevel));
    C.Radius=(T.RadiusBase+L*T.RadiusPerLevel)*T.UnitsToCM;
    if(Id==TEXT("dragonBreath"))C.Radius=FMath::Lerp(T.RadiusBase,T.RadiusMaximum,Growth);
    C.ArcDegrees=T.ArcDegrees;
    C.AuraRadius=(T.AuraRadiusBase+L*T.AuraRadiusPerLevel)*T.UnitsToCM;
    C.Cooldown=T.Cooldown-FMath::FloorToFloat(Growth*T.CooldownReduction);
    C.Duration=T.DurationBase+FMath::FloorToFloat(Growth*T.DurationGrowth);
    C.Range=T.Range*T.UnitsToCM;C.FallSeconds=T.FallSeconds;C.TickSeconds=T.TickSeconds;
    C.StunSeconds=T.StunSeconds;C.BurnStacks=T.BurnStacks;C.BurnSeconds=T.BurnSeconds;C.BurnMultiplier=T.BurnMultiplier;
    C.AuraBurnStacks=T.AuraBurnStacks;C.AuraBurnSeconds=T.AuraBurnSeconds;C.AuraBurnMultiplier=T.AuraBurnMultiplier;C.bRequiresStaff=T.bRequiresStaff;
    C.CriticalChance=Derived(TEXT("crit"));C.CriticalDamageBonus=CriticalStrikeEffect().CriticalDamageBonus;
    const auto Rune=ColdSteelMelee::EquippedModifiers(this);
    C.MagicDamageBonus=(1+SetEffect(TEXT("magicDamage")))*Rune.MagicDamage-1;
    float DamageFactor=1,CooldownReduction=0;
    const int32 Chain=ColdSteelSpellCrafting::ChainSpellStacks(RuntimePawn());
    if(const auto* Item=Equipped();Item&&ColdSteelInventory::Text(*Item,TEXT("weaponType"))==TEXT("staff"))
        if(auto* E=GetGameInstance()->GetSubsystem<UColdSteelEnhancementSystem>())
        {
            auto Craft=[&](const TCHAR* Key){return E->CraftEffect(*Item,Key);};
            ColdSteelSpellCrafting::ApplyCriticalStats(C,*E,*Item,Chain);
            CooldownReduction=Craft(TEXT("magicCooldownPercent"));
            const float StaffRangeMul=float(1+Craft(TEXT("magicRangePercent")));
            const float FireAreaMul=1.f+float(FMath::Max(0.,Craft(TEXT("fireAreaPercent"))));
            C.Range*=StaffRangeMul;
            C.Radius*=FireAreaMul;
            C.AuraRadius*=FireAreaMul;
            if(Id==TEXT("dragonBreath"))C.Radius*=StaffRangeMul;
            C.CastSpeed=FMath::Max(.1f,float(1+Craft(TEXT("castSpeedPercent"))));
            DamageFactor=(1+Craft(TEXT("magicDamagePercent"))+Craft(TEXT("fireDamagePercent")))*(1+Chain*Craft(TEXT("chainSpellDamagePercent")));
            ColdSteelSpellCrafting::ApplyChainAndCastHaste(C,*E,*Item);
            C.PendantBurnMultiplier=Craft(TEXT("fireBurnDamageMul"));
            C.PendantBurnSeconds=E->CraftEffect(*Item,TEXT("fireBurnDuration"),3000)/1000;
            C.PendantBurnTick=E->CraftEffect(*Item,TEXT("fireBurnTickMs"),500)/1000;
        }
    C.Range*=float(MagicRangeMultiplier());
    if(Id==TEXT("dragonBreath"))C.Radius=FMath::Min(4500.f,C.Radius*float(MagicRangeMultiplier()));
    DamageFactor*=MagicImplementMultiplier();C.Damage=FMath::FloorToFloat(C.Damage*DamageFactor);C.AuraDamage=FMath::FloorToFloat(C.AuraDamage*DamageFactor);
    if(bApplySpecs&&Id==TEXT("meteor"))
    {
        const auto* Spec=ColdSteelSkillTree::FindSpec(TEXT("meteor"));
        auto NodeParam=[Spec](FName NodeId,const TCHAR* Key,float Default)
        {
            const auto* N=Spec?Spec->Find(NodeId):nullptr;
            return N?N->Param(Key,Default):Default;
        };

        // 1. Impact line: 天崩裂地 (impact radius + edge damage floor) & 碎甲震荡 (toughness + fire vulnerability)
        const int32 BlastRank=SpecRank(TEXT("meteor"),TEXT("cataclysmBlast"));
        if(BlastRank>0)
        {
            const float RadiusPct=SpecStat(TEXT("meteor"),TEXT("impactRadiusPercent"));
            C.Radius*=1.f+RadiusPct/100.f;
            const float FloorAdd=BlastRank*NodeParam(TEXT("cataclysmBlast"),TEXT("edgeFloorPerRank"),10.f)/100.f;
            C.ImpactEdgeMinRatio=FMath::Clamp(.5f+FloorAdd,.5f,.95f);
        }
        const int32 ShatterRank=SpecRank(TEXT("meteor"),TEXT("armorShatter"));
        if(ShatterRank>0)
        {
            C.ImpactToughness=ShatterRank>=3?NodeParam(TEXT("armorShatter"),TEXT("toughnessRank3"),460.f)
                :ShatterRank==2?NodeParam(TEXT("armorShatter"),TEXT("toughnessRank2"),320.f)
                :NodeParam(TEXT("armorShatter"),TEXT("toughnessRank1"),180.f);
            const float VulnPct=ShatterRank>=3?NodeParam(TEXT("armorShatter"),TEXT("fireVulnRank3"),28.f)
                :ShatterRank==2?NodeParam(TEXT("armorShatter"),TEXT("fireVulnRank2"),20.f)
                :NodeParam(TEXT("armorShatter"),TEXT("fireVulnRank1"),12.f);
            C.FireVulnBonus=FMath::Clamp(VulnPct/100.f,0.f,1.f);
            C.FireVulnSeconds=NodeParam(TEXT("armorShatter"),TEXT("fireVulnSeconds"),4.f);
        }

        // 2. Molten field line: 焦土延燃 (duration + tick damage) & 熔岩泥沼 (slow + tick burn stacks)
        const int32 ScorchRank=SpecRank(TEXT("meteor"),TEXT("scorchedEarth"));
        if(ScorchRank>0)
        {
            C.Duration+=SpecStat(TEXT("meteor"),TEXT("auraDurationSeconds"));
            const float TickPct=ScorchRank*NodeParam(TEXT("scorchedEarth"),TEXT("auraDamagePercentPerRank"),12.f);
            C.AuraDamage=FMath::FloorToFloat(C.AuraDamage*(1.f+TickPct/100.f));
        }
        const int32 MireRank=SpecRank(TEXT("meteor"),TEXT("magmaMire"));
        if(MireRank>0)
        {
            const int32 BurnAdd=FMath::RoundToInt(SpecStat(TEXT("meteor"),TEXT("auraBurnStacks")));
            if(BurnAdd>0)
            {
                C.AuraBurnStacks+=BurnAdd;
                C.AuraBurnSeconds=NodeParam(TEXT("magmaMire"),TEXT("auraBurnSeconds"),3.5f);
                C.AuraBurnMultiplier=NodeParam(TEXT("magmaMire"),TEXT("auraBurnMultiplier"),.4f);
            }
            const float SlowPct=MireRank>=2?NodeParam(TEXT("magmaMire"),TEXT("slowRank2Percent"),50.f)
                :NodeParam(TEXT("magmaMire"),TEXT("slowRank1Percent"),30.f);
            C.AuraSlowPercent=FMath::Clamp(SlowPct/100.f,0.f,.90f);
            C.AuraSlowSeconds=NodeParam(TEXT("magmaMire"),TEXT("slowSeconds"),1.2f);
        }

        // 3. Orbit tempo line: 急坠星轨 (shorter fall + longer cast range) & 星能回涌 (CD/MP refund per hit)
        const int32 OrbitRank=SpecRank(TEXT("meteor"),TEXT("swiftOrbit"));
        if(OrbitRank>0)
        {
            C.FallSeconds=FMath::Max(.25f,C.FallSeconds-SpecStat(TEXT("meteor"),TEXT("fallReductionSeconds")));
            C.Range+=OrbitRank*NodeParam(TEXT("swiftOrbit"),TEXT("rangeMetersPerRank"),3.5f)*100.f;
        }
        const int32 RefluxRank=SpecRank(TEXT("meteor"),TEXT("astralReflux"));
        if(RefluxRank>0)
        {
            C.CooldownRefundPerHit=RefluxRank>=2?NodeParam(TEXT("astralReflux"),TEXT("cooldownRank2"),1.5f)
                :NodeParam(TEXT("astralReflux"),TEXT("cooldownRank1"),1.f);
            C.ManaRefundPerHit=RefluxRank>=2?NodeParam(TEXT("astralReflux"),TEXT("manaRank2"),8.f)
                :NodeParam(TEXT("astralReflux"),TEXT("manaRank1"),5.f);
            C.RefluxMaxHits=FMath::Max(1,FMath::RoundToInt(NodeParam(TEXT("astralReflux"),TEXT("maxCountedHits"),6.f)));
        }

        // 4. Capstone core: 星陨连雨 (3 satellite meteor shards + 1.5s molten field extension)
        if(SpecRank(TEXT("meteor"),TEXT("starfallCore"))>0)
        {
            C.bStarfallCore=true;
            C.StarfallCount=FMath::Clamp(FMath::RoundToInt(NodeParam(TEXT("starfallCore"),TEXT("shardCount"),3.f)),1,6);
            C.StarfallInterval=FMath::Max(.15f,NodeParam(TEXT("starfallCore"),TEXT("shardInterval"),.35f));
            C.StarfallDamageRatio=FMath::Clamp(NodeParam(TEXT("starfallCore"),TEXT("shardDamagePercent"),35.f)/100.f,.05f,1.5f);
            C.StarfallRadiusRatio=FMath::Clamp(NodeParam(TEXT("starfallCore"),TEXT("shardRadiusPercent"),50.f)/100.f,.2f,1.f);
            C.StarfallStunSeconds=FMath::Max(0.f,NodeParam(TEXT("starfallCore"),TEXT("shardStunSeconds"),.8f));
            C.StarfallToughness=FMath::Max(0.f,NodeParam(TEXT("starfallCore"),TEXT("shardToughness"),150.f));
            C.StarfallExtendDuration=FMath::Max(0.f,NodeParam(TEXT("starfallCore"),TEXT("extendDurationSeconds"),1.5f));
        }
    }
    else if(bApplySpecs&&Id==TEXT("dragonBreath"))
    {
        const auto* Spec=ColdSteelSkillTree::FindSpec(TEXT("dragonBreath"));
        auto NodeParam=[Spec](FName NodeId,const TCHAR* Key,float Default)
        {
            const auto* N=Spec?Spec->Find(NodeId):nullptr;
            return N?N->Param(Key,Default):Default;
        };

        // 1. Scorch line: 炽热升温 (per-target hit ramp + 1 burn stack/tick) & 龙焰熔抗 (>=3 hits -> magic shred + bonus crit)
        const int32 RampRank=SpecRank(TEXT("dragonBreath"),TEXT("thermalRamp"));
        if(RampRank>0)
        {
            const float RampPct=RampRank>=3?NodeParam(TEXT("thermalRamp"),TEXT("rampPercentRank3"),10.f)
                :RampRank==2?NodeParam(TEXT("thermalRamp"),TEXT("rampPercentRank2"),7.f)
                :NodeParam(TEXT("thermalRamp"),TEXT("rampPercentRank1"),4.f);
            C.DragonRampPerStack=FMath::Clamp(RampPct/100.f,0.f,.5f);
            C.DragonRampMaxStacks=FMath::Clamp(FMath::RoundToInt(NodeParam(TEXT("thermalRamp"),TEXT("maxStacks"),6.f)),1,20);
            C.DragonRampDecaySeconds=FMath::Max(.5f,NodeParam(TEXT("thermalRamp"),TEXT("decaySeconds"),1.5f));
            C.BurnStacks+=FMath::Max(1,FMath::RoundToInt(NodeParam(TEXT("thermalRamp"),TEXT("burnStacks"),1.f)));
            C.BurnSeconds=FMath::Max(.5f,NodeParam(TEXT("thermalRamp"),TEXT("burnSeconds"),2.5f));
            C.BurnMultiplier=RampRank>=3?NodeParam(TEXT("thermalRamp"),TEXT("burnMulRank3"),.40f)
                :RampRank==2?NodeParam(TEXT("thermalRamp"),TEXT("burnMulRank2"),.32f)
                :NodeParam(TEXT("thermalRamp"),TEXT("burnMulRank1"),.25f);
        }
        const int32 MeltRank=SpecRank(TEXT("dragonBreath"),TEXT("armorMelt"));
        if(MeltRank>0)
        {
            C.DragonMeltTriggerHits=FMath::Clamp(FMath::RoundToInt(NodeParam(TEXT("armorMelt"),TEXT("triggerHits"),3.f)),1,10);
            const float ShredPct=MeltRank>=3?NodeParam(TEXT("armorMelt"),TEXT("shredRank3"),38.f)
                :MeltRank==2?NodeParam(TEXT("armorMelt"),TEXT("shredRank2"),28.f)
                :NodeParam(TEXT("armorMelt"),TEXT("shredRank1"),18.f);
            C.DragonMeltShredRatio=FMath::Clamp(ShredPct/100.f,0.f,.90f);
            C.DragonMeltShredSeconds=FMath::Max(.5f,NodeParam(TEXT("armorMelt"),TEXT("shredSeconds"),4.f));
            C.DragonMeltCritBonus=MeltRank>=3?NodeParam(TEXT("armorMelt"),TEXT("critRank3"),18.f)
                :MeltRank==2?NodeParam(TEXT("armorMelt"),TEXT("critRank2"),12.f)
                :NodeParam(TEXT("armorMelt"),TEXT("critRank1"),6.f);
        }

        // 2. Dominion line: 宽域炎流 (+arc & +radius) & 龙威热压 (toughness + slow + close-range pushback)
        const int32 WideRank=SpecRank(TEXT("dragonBreath"),TEXT("wideSweeping"));
        if(WideRank>0)
        {
            C.ArcDegrees=FMath::Clamp(C.ArcDegrees+SpecStat(TEXT("dragonBreath"),TEXT("arcDegrees")),30.f,160.f);
            const float RadiusPct=WideRank*NodeParam(TEXT("wideSweeping"),TEXT("radiusPercentPerRank"),8.f);
            C.Radius*=1.f+RadiusPct/100.f;
        }
        const int32 PressureRank=SpecRank(TEXT("dragonBreath"),TEXT("dragonPressure"));
        if(PressureRank>0)
        {
            C.DragonTickToughness=PressureRank>=2?NodeParam(TEXT("dragonPressure"),TEXT("toughnessRank2"),90.f)
                :NodeParam(TEXT("dragonPressure"),TEXT("toughnessRank1"),50.f);
            const float SlowPct=PressureRank>=2?NodeParam(TEXT("dragonPressure"),TEXT("slowRank2"),42.f)
                :NodeParam(TEXT("dragonPressure"),TEXT("slowRank1"),25.f);
            C.DragonSlowPercent=FMath::Clamp(SlowPct/100.f,0.f,.90f);
            C.DragonSlowSeconds=FMath::Max(.3f,NodeParam(TEXT("dragonPressure"),TEXT("slowSeconds"),1.2f));
            C.DragonPushRangeCM=FMath::Max(100.f,NodeParam(TEXT("dragonPressure"),TEXT("pushRangeMeters"),8.f)*100.f);
            C.DragonPushCM=PressureRank>=2?NodeParam(TEXT("dragonPressure"),TEXT("pushRank2CM"),100.f)
                :NodeParam(TEXT("dragonPressure"),TEXT("pushRank1CM"),60.f);
        }

        // 3. Endurance line: 深息绵延 (+duration & -mana) & 龙鳞护息 (DR + light-stagger immunity + early-stop CD refund)
        const int32 DeepRank=SpecRank(TEXT("dragonBreath"),TEXT("deepBreath"));
        if(DeepRank>0)
        {
            C.Duration+=SpecStat(TEXT("dragonBreath"),TEXT("durationSeconds"));
        }
        const int32 ScaleRank=SpecRank(TEXT("dragonBreath"),TEXT("dragonScale"));
        if(ScaleRank>0)
        {
            const float DrPct=ScaleRank>=2?NodeParam(TEXT("dragonScale"),TEXT("damageReductionRank2"),30.f)
                :NodeParam(TEXT("dragonScale"),TEXT("damageReductionRank1"),18.f);
            C.DragonDamageReduction=FMath::Clamp(DrPct/100.f,0.f,.75f);
            C.bDragonLightStaggerResist=true;
            const float RefundPct=ScaleRank>=2?NodeParam(TEXT("dragonScale"),TEXT("earlyStopRefundRank2"),60.f)
                :NodeParam(TEXT("dragonScale"),TEXT("earlyStopRefundRank1"),35.f);
            C.DragonEarlyStopMaxRefund=FMath::Clamp(RefundPct/100.f,0.f,.85f);
        }

        // 4. Capstone core: 炽核贯息 (central +-18 deg core: 0.35s tick, +25% dmg, +20% magic pen, 2x ramp & +4 cap)
        if(SpecRank(TEXT("dragonBreath"),TEXT("focusedCore"))>0)
        {
            C.bDragonFocusedCore=true;
            C.DragonCoreHalfAngleDeg=FMath::Clamp(NodeParam(TEXT("focusedCore"),TEXT("halfAngleDegrees"),18.f),5.f,45.f);
            C.DragonCoreTickSeconds=FMath::Clamp(NodeParam(TEXT("focusedCore"),TEXT("coreTickSeconds"),.35f),.15f,C.TickSeconds);
            C.DragonCoreDamageBonus=FMath::Clamp(NodeParam(TEXT("focusedCore"),TEXT("damageBonusPercent"),25.f)/100.f,0.f,1.5f);
            C.DragonCoreMagicPen=FMath::Clamp(NodeParam(TEXT("focusedCore"),TEXT("magicPenPercent"),20.f)/100.f,0.f,.90f);
            C.DragonCoreRampGain=FMath::Clamp(FMath::RoundToInt(NodeParam(TEXT("focusedCore"),TEXT("stackGain"),2.f)),1,4);
            if(C.DragonRampMaxStacks>0)
                C.DragonRampMaxStacks+=FMath::Clamp(FMath::RoundToInt(NodeParam(TEXT("focusedCore"),TEXT("extraMaxStacks"),4.f)),0,10);
        }
    }
    else if(bApplySpecs&&Id==TEXT("flameArmor"))
    {
        const auto* Spec=ColdSteelSkillTree::FindSpec(TEXT("flameArmor"));
        auto NodeParam=[Spec](FName NodeId,const TCHAR* Key,float Default)
        {
            const auto* N=Spec?Spec->Find(NodeId):nullptr;
            return N?N->Param(Key,Default):Default;
        };

        // 1. Enchant line: 炽锋淬火 (weapon damage + weapon burn) & 焰蚀破防 (magic pen + fire vuln + toughness on burning targets)
        const int32 EdgeRank=SpecRank(TEXT("flameArmor"),TEXT("blazingEdge"));
        if(EdgeRank>0)
        {
            const float WeaponPct=SpecStat(TEXT("flameArmor"),TEXT("weaponDamagePercent"));
            C.Damage=FMath::FloorToFloat(C.Damage*(1.f+WeaponPct/100.f));
            C.ArmorWeaponBurnSeconds=FMath::Max(.5f,NodeParam(TEXT("blazingEdge"),TEXT("burnSeconds"),3.f));
            C.ArmorWeaponBurnMultiplier=EdgeRank>=3?NodeParam(TEXT("blazingEdge"),TEXT("burnMulRank3"),.45f)
                :EdgeRank==2?NodeParam(TEXT("blazingEdge"),TEXT("burnMulRank2"),.40f)
                :NodeParam(TEXT("blazingEdge"),TEXT("burnMulRank1"),.35f);
            C.ArmorWeaponBurnIcd=FMath::Max(.1f,NodeParam(TEXT("blazingEdge"),TEXT("burnIcdSeconds"),.6f));
        }
        const int32 SunderRank=SpecRank(TEXT("flameArmor"),TEXT("cinderSunder"));
        if(SunderRank>0)
        {
            const float PenPct=SunderRank>=2?NodeParam(TEXT("cinderSunder"),TEXT("ignoreResistRank2"),32.f)
                :NodeParam(TEXT("cinderSunder"),TEXT("ignoreResistRank1"),18.f);
            C.MagicPenetration=FMath::Clamp(C.MagicPenetration+PenPct/100.f,0.f,.95f);
            const float VulnPct=SunderRank>=2?NodeParam(TEXT("cinderSunder"),TEXT("fireVulnRank2"),18.f)
                :NodeParam(TEXT("cinderSunder"),TEXT("fireVulnRank1"),10.f);
            C.ArmorSunderFireVuln=FMath::Clamp(VulnPct/100.f,0.f,1.f);
            C.ArmorSunderFireVulnSeconds=FMath::Max(.5f,NodeParam(TEXT("cinderSunder"),TEXT("fireVulnSeconds"),4.f));
            C.ArmorSunderToughness=SunderRank>=2?NodeParam(TEXT("cinderSunder"),TEXT("toughnessRank2"),80.f)
                :NodeParam(TEXT("cinderSunder"),TEXT("toughnessRank1"),45.f);
            C.ArmorSunderIcd=FMath::Max(.1f,NodeParam(TEXT("cinderSunder"),TEXT("sunderIcdSeconds"),.8f));
        }

        // 2. Aura line: 烈焰扩环 (+aura radius & +aura damage) & 余烬压迫 (aura burn/slow + crowd scaling)
        const int32 RingRank=SpecRank(TEXT("flameArmor"),TEXT("searingRing"));
        if(RingRank>0)
        {
            C.AuraRadius*=1.f+SpecStat(TEXT("flameArmor"),TEXT("auraRadiusPercent"))/100.f;
            const float AuraDmgPct=RingRank*NodeParam(TEXT("searingRing"),TEXT("auraDamagePercentPerRank"),15.f);
            C.AuraDamage=FMath::FloorToFloat(C.AuraDamage*(1.f+AuraDmgPct/100.f));
        }
        const int32 MireRank=SpecRank(TEXT("flameArmor"),TEXT("emberMire"));
        if(MireRank>0)
        {
            C.ArmorAuraBurnEveryTicks=FMath::Clamp(FMath::RoundToInt(NodeParam(TEXT("emberMire"),TEXT("burnEveryTicks"),2.f)),1,8);
            C.AuraBurnStacks=FMath::Max(C.AuraBurnStacks,1);
            C.AuraBurnSeconds=FMath::Max(.5f,NodeParam(TEXT("emberMire"),TEXT("burnSeconds"),3.f));
            C.AuraBurnMultiplier=MireRank>=2?NodeParam(TEXT("emberMire"),TEXT("burnMulRank2"),.42f)
                :NodeParam(TEXT("emberMire"),TEXT("burnMulRank1"),.30f);
            const float SlowPct=MireRank>=2?NodeParam(TEXT("emberMire"),TEXT("slowRank2"),32.f)
                :NodeParam(TEXT("emberMire"),TEXT("slowRank1"),20.f);
            C.ArmorAuraSlowPercent=FMath::Clamp(SlowPct/100.f,0.f,.85f);
            C.ArmorAuraSlowSeconds=FMath::Max(.3f,NodeParam(TEXT("emberMire"),TEXT("slowSeconds"),1.2f));
            const float CrowdPct=MireRank>=2?NodeParam(TEXT("emberMire"),TEXT("crowdBonusRank2"),8.f)
                :NodeParam(TEXT("emberMire"),TEXT("crowdBonusRank1"),5.f);
            C.ArmorCrowdBonusPerTarget=FMath::Clamp(CrowdPct/100.f,0.f,.25f);
            C.ArmorCrowdMaxTargets=FMath::Clamp(FMath::RoundToInt(NodeParam(TEXT("emberMire"),TEXT("crowdMaxTargets"),5.f)),1,12);
        }

        // 3. Sustain line: 长明薪火 (+duration, -cooldown%, -mana%) & 火衣护体 (DR, melee retaliate, kill reflux)
        const int32 LastingRank=SpecRank(TEXT("flameArmor"),TEXT("lastingEmber"));
        if(LastingRank>0)
        {
            C.Duration+=SpecStat(TEXT("flameArmor"),TEXT("durationSeconds"));
            const float CdPct=FMath::Clamp(float(LastingRank)*NodeParam(TEXT("lastingEmber"),TEXT("cooldownReductionPercentPerRank"),5.f)/100.f,0.f,.35f);
            C.Cooldown=FMath::Max(4.f,C.Cooldown*(1.f-CdPct));
        }
        const int32 WardRank=SpecRank(TEXT("flameArmor"),TEXT("flameWard"));
        if(WardRank>0)
        {
            const float DrPct=WardRank>=2?NodeParam(TEXT("flameWard"),TEXT("damageReductionRank2"),18.f)
                :NodeParam(TEXT("flameWard"),TEXT("damageReductionRank1"),10.f);
            C.ArmorDamageReduction=FMath::Clamp(DrPct/100.f,0.f,.60f);
            const float RetPct=WardRank>=2?NodeParam(TEXT("flameWard"),TEXT("retaliateRatioRank2"),180.f)
                :NodeParam(TEXT("flameWard"),TEXT("retaliateRatioRank1"),120.f);
            C.ArmorRetaliateRatio=FMath::Clamp(RetPct/100.f,0.f,4.f);
            C.ArmorRetaliateIcd=FMath::Max(.2f,NodeParam(TEXT("flameWard"),TEXT("retaliateIcdSeconds"),1.f));
            C.ArmorKillCooldownRefund=WardRank>=2?NodeParam(TEXT("flameWard"),TEXT("killCooldownRank2"),2.f)
                :NodeParam(TEXT("flameWard"),TEXT("killCooldownRank1"),1.2f);
            C.ArmorKillManaRefund=WardRank>=2?NodeParam(TEXT("flameWard"),TEXT("killManaRank2"),10.f)
                :NodeParam(TEXT("flameWard"),TEXT("killManaRank1"),6.f);
            C.ArmorKillRefluxMax=FMath::Clamp(FMath::RoundToInt(NodeParam(TEXT("flameWard"),TEXT("killRefluxMax"),6.f)),0,16);
        }

        // 4. Capstone core: 焚锋引爆 (weapon hit on >=3 burn detonates 3.2m AoE & extends Flame Armor)
        if(SpecRank(TEXT("flameArmor"),TEXT("cinderDetonateCore"))>0)
        {
            C.bArmorCinderDetonateCore=true;
            C.ArmorDetonateMinStacks=FMath::Clamp(FMath::RoundToInt(NodeParam(TEXT("cinderDetonateCore"),TEXT("minBurnStacks"),3.f)),1,10);
            C.ArmorDetonateConsumeMax=FMath::Clamp(FMath::RoundToInt(NodeParam(TEXT("cinderDetonateCore"),TEXT("consumeMaxStacks"),3.f)),1,10);
            C.ArmorDetonateRadiusCM=FMath::Max(100.f,NodeParam(TEXT("cinderDetonateCore"),TEXT("blastRadiusMeters"),3.2f)*100.f);
            C.ArmorDetonateWeaponRatio=FMath::Clamp(NodeParam(TEXT("cinderDetonateCore"),TEXT("weaponDamagePercent"),140.f)/100.f,.2f,4.f);
            C.ArmorDetonateMagicPerStack=FMath::Clamp(NodeParam(TEXT("cinderDetonateCore"),TEXT("magicPerStackPercent"),25.f)/100.f,0.f,1.5f);
            C.ArmorDetonateToughness=FMath::Max(0.f,NodeParam(TEXT("cinderDetonateCore"),TEXT("blastToughness"),180.f));
            C.ArmorDetonateTargetIcd=FMath::Max(.3f,NodeParam(TEXT("cinderDetonateCore"),TEXT("targetCooldownSeconds"),2.5f));
            C.ArmorDetonateExtendSeconds=FMath::Max(0.f,NodeParam(TEXT("cinderDetonateCore"),TEXT("extendSeconds"),1.f));
            C.ArmorDetonateMaxExtendSeconds=FMath::Max(0.f,NodeParam(TEXT("cinderDetonateCore"),TEXT("maxExtendSeconds"),6.f));
        }
    }
    const float BaseLevelMana=T.ManaBase+FMath::FloorToFloat(Growth*T.ManaGrowth);
    C.ManaCost=SpellManaCost(Id,L);
    if(bApplySpecs&&Id==TEXT("flameArmor"))
    {
        const int32 LastingRank=SpecRank(TEXT("flameArmor"),TEXT("lastingEmber"));
        if(LastingRank>0)
        {
            const auto* Spec=ColdSteelSkillTree::FindSpec(TEXT("flameArmor"));
            const auto* N=Spec?Spec->Find(TEXT("lastingEmber")):nullptr;
            const float Discount=FMath::Clamp(LastingRank*(N?N->Param(TEXT("manaReductionPercentPerRank"),6.f):6.f)/100.f,0.f,.75f);
            ColdSteelSpellCrafting::ApplySpecManaDiscount(C.ManaCost,BaseLevelMana,Discount);
        }
    }
    if(bApplySpecs&&Id==TEXT("dragonBreath"))
    {
        const int32 DeepRank=SpecRank(TEXT("dragonBreath"),TEXT("deepBreath"));
        if(DeepRank>0)
        {
            const auto* Spec=ColdSteelSkillTree::FindSpec(TEXT("dragonBreath"));
            const auto* N=Spec?Spec->Find(TEXT("deepBreath")):nullptr;
            const float Discount=FMath::Clamp(DeepRank*(N?N->Param(TEXT("manaDiscountPercentPerRank"),8.f):8.f)/100.f,0.f,.75f);
            ColdSteelSpellCrafting::ApplySpecManaDiscount(C.ManaCost,BaseLevelMana,Discount);
        }
    }
    ColdSteelSpellCrafting::ApplyCooldownMultipliers(C.Cooldown,CooldownReduction,SetEffect(TEXT("cooldown")),
        Rune.SkillCooldown*Rune.MagicCooldown);
    if(Id==TEXT("flameArmor"))
        C.Cooldown=FMath::Max(C.Cooldown,C.Duration/.85f);
    ApplySpellCastSpeed(C.CastSpeed);
    return C;
}

bool UColdSteelStatusModel::BeginFireMagicCast(const FFireMagicCast& Spell)
{
    if(!FireMagic::IsSkill(Spell.Skill)||FireMagicCooldown(Spell.Skill)>0||!CanSpendMana(Spell.ManaCost))return false;
    if(Spell.Skill==TEXT("flameArmor"))
        if(const auto* Pawn=RuntimePawn())if(const auto* Status=Pawn->FindComponentByClass<UCombatStatusFormula>();Status&&Status->IsImmune())return false;
    if(Spell.Skill==TEXT("dragonBreath")&&Current.bDragonBreathReserved)return false;
    if(FireMagicDefinition(Spell.Skill).FireMagic.bRequiresStaff&&!HasEquippedStaff())return false;
    SyncRuntime();auto P=Snapshot();const float Paid=HasInfiniteMana()?0.f:Spell.ManaCost;if(Paid>0.f)P.Mana-=Paid;
    float& Remaining=Spell.Skill==TEXT("dragonBreath")?P.DragonBreathCooldown:Spell.Skill==TEXT("meteor")?P.MeteorCooldown:P.FlameArmorCooldown;
    float& Duration=Spell.Skill==TEXT("dragonBreath")?P.DragonBreathCooldownDuration:Spell.Skill==TEXT("meteor")?P.MeteorCooldownDuration:P.FlameArmorCooldownDuration;
    if(Spell.Skill==TEXT("dragonBreath")){P.bDragonBreathReserved=true;P.DragonBreathReservedMana=Paid;}
    Duration=Remaining=HasNoAbilityCooldown()?0.f:Spell.Cooldown;
    const bool bOk=CommitState(P);
    if(bOk)ArmStaffCrownManaRefund(Paid);
    return bOk;
}

bool UColdSteelStatusModel::CommitDragonBreathRelease()
{
    if(!Current.bDragonBreathReserved)return false;
    SyncRuntime();auto P=Snapshot();P.bDragonBreathReserved=false;P.DragonBreathReservedMana=0;
    const bool Released=CommitState(MoveTemp(P));
    if(Released)NotifyMagicReleased();return Released;
}

bool UColdSteelStatusModel::ApplyFireMagicHit(APawn* Shooter,AActor* Target,const FFireMagicCast& Spell,float Damage,FFireMagicRewards& Batch,float BonusToughness)
{
    if(UnknownSpell::IsCaster(Shooter))
    {
        const bool Applied=UnknownSpell::Hit(Shooter,Target,Damage,Spell.CriticalChance,Spell.CriticalDamageBonus,
            Spell.MagicDamageBonus,Spell.MagicPenetration,UFireMagicDamage::StaticClass());
        if(Applied&&Spell.PendantBurnMultiplier>0)UCombatStatusFormula::GetOrAdd(Target)->AddBurn(Shooter,Spell.MagicAttack,1,Spell.PendantBurnSeconds,Spell.PendantBurnMultiplier,Spell.PendantBurnTick);
        if(Applied)++Batch.Hits;
        return Applied;
    }
    auto* Combat=IsValid(Target)?Target->FindComponentByClass<UMonsterCombatComponent>():nullptr;
    const bool bFriendlyNpc=Shooter&&!Shooter->IsPlayerControlled()&&Shooter->ActorHasTag(TEXT("Friendly"));
    if(!Shooter||(!Shooter->IsPlayerControlled()&&!bFriendlyNpc)||!Shooter->HasAuthority()||Target==Shooter||!Combat||Combat->IsDead()||HolyLightTargets::IsFriendly(Target))return false;
    // Weapon-triggered bonus hits must not claim a weapon mastery kill, recurse
    // through the weapon hook, or defer character XP for the entire buff duration.
    TGuardValue<FTrainingHit*> TrainingScope(ActiveTrainingHit,nullptr);
    TGuardValue<FFireballRewards*> RewardScope(ActiveFireballRewards,nullptr);
    bool Critical=false;
    const CombatFormulaRuntime::MagicHit Context{Spell.CriticalChance,Spell.CriticalDamageBonus,Spell.MagicPenetration,Spell.MagicDamageBonus,&Critical,false};
    TGuardValue<const CombatFormulaRuntime::MagicHit*> MagicScope(CombatFormulaRuntime::ActiveMagicHit,&Context);
    StarMarrow::FHitRecovery CrystalRecovery(Shooter,Target,Spell.StarMarrow);
    auto Deal=[&](){return UGameplayStatics::ApplyDamage(Target,Damage,Shooter->GetController(),Shooter,UFireMagicDamage::StaticClass());};
    const float Applied=BonusToughness>0.f?Combat->ApplyHitWithToughnessScale(1.f,Deal,-1.f,BonusToughness):Deal();
    CrystalRecovery.Finish(Applied);
    if(Applied<=0)return false;
    // Keep the pendant's burn separate from the meteor's native burn stacks.
    if(Spell.PendantBurnMultiplier>0&&!Combat->IsDead())
        UCombatStatusFormula::GetOrAdd(Target)->AddBurn(Shooter,Spell.MagicAttack,1,
            Spell.PendantBurnSeconds,Spell.PendantBurnMultiplier,Spell.PendantBurnTick);
    ColdSteelSpellFeedback::NotifyHit(Shooter,Target,Applied,*Combat,Critical,true,EStaffSpellElement::Fire);
    if(bFriendlyNpc)
    {
        ++Batch.Hits;
        return true;
    }
    if(!Target->ActorHasTag(TEXT("Summoned"))&&!Target->ActorHasTag(TEXT("NoSkillTraining")))
    {
        ColdSteelSpellRewards::RecordTrainingHit(Batch,*Combat,Critical);
    }
    return true;
}

void UColdSteelStatusModel::ApplyMeteorReflux(int32 HitCount,const FFireMagicCast& Spell)
{
    const int32 Counted=FMath::Min(FMath::Max(0,HitCount),FMath::Max(0,Spell.RefluxMaxHits));
    if(Counted<=0)return;
    const float CdRefund=Counted*FMath::Max(0.f,Spell.CooldownRefundPerHit);
    const float MpRefund=Counted*FMath::Max(0.f,Spell.ManaRefundPerHit);
    if(CdRefund<=0.f&&MpRefund<=0.f)return;
    if(CdRefund>0.f&&!HasNoAbilityCooldown())
    {
        SyncRuntime();
        auto P=Snapshot();
        const float BeforeCd=P.MeteorCooldown;
        if(BeforeCd>0.f)
        {
            P.MeteorCooldown=FMath::Max(0.f,BeforeCd-CdRefund);
            if(P.MeteorCooldown<BeforeCd)
            {
                ++CooldownReductionRevisions.FindOrAdd(TEXT("meteor"));
                StageTraining(MoveTemp(P));
            }
        }
    }
    if(MpRefund>0.f&&!HasInfiniteMana())
        if(auto* Pawn=RuntimePawn();Pawn&&Pawn->HasAuthority())
            RestoreMagicCrystalResources(Pawn,0.f,MpRefund);
}

void UColdSteelStatusModel::ApplyDragonBreathCooldownRefund(float RefundSeconds)
{
    if(RefundSeconds<=0.f||HasNoAbilityCooldown())return;
    SyncRuntime();
    auto P=Snapshot();
    const float BeforeCd=P.DragonBreathCooldown;
    if(BeforeCd<=0.f)return;
    P.DragonBreathCooldown=FMath::Max(0.f,P.DragonBreathCooldown-RefundSeconds);
    if(P.DragonBreathCooldown<BeforeCd)
    {
        ++CooldownReductionRevisions.FindOrAdd(TEXT("dragonBreath"));
        StageTraining(MoveTemp(P));
    }
}

void UColdSteelStatusModel::ApplyFlameArmorReflux(float CooldownSeconds,float ManaAmount)
{
    if(CooldownSeconds<=0.f&&ManaAmount<=0.f)return;
    if(CooldownSeconds>0.f&&!HasNoAbilityCooldown())
    {
        SyncRuntime();
        auto P=Snapshot();
        const float BeforeCd=P.FlameArmorCooldown;
        if(BeforeCd>0.f)
        {
            P.FlameArmorCooldown=FMath::Max(0.f,BeforeCd-CooldownSeconds);
            if(P.FlameArmorCooldown<BeforeCd)
            {
                ++CooldownReductionRevisions.FindOrAdd(TEXT("flameArmor"));
                StageTraining(MoveTemp(P));
                if(bNetShadowProfile)
                    if(auto* Pawn=RuntimePawn())
                        if(auto* PS=Pawn->GetPlayerState<AColdSteelPlayerState>())PS->MarkGuestProfileDirty();
            }
        }
    }
    if(ManaAmount>0.f&&!HasInfiniteMana())
        if(auto* Pawn=RuntimePawn();Pawn&&Pawn->HasAuthority())
            RestoreMagicCrystalResources(Pawn,0.f,ManaAmount);
}

void UColdSteelStatusModel::FinishFireMagicCast(FName Id,const FFireMagicRewards& Batch)
{
    if(!FireMagic::IsSkill(Id)||Batch.Hits<=0)return;
    SyncRuntime();auto P=Snapshot();const auto& D=FireMagicDefinition(Id);const auto& T=D.FireMagic;
    ColdSteelSpellRewards::AccumulateHitKillTraining(P,D,T,Batch.Hits,Batch.Kills,Batch.bMultiHit);
    ColdSteelSpellRewards::AccumulateCriticalTraining(P,CriticalStrikeSkill,Batch.CriticalHits,Batch.CriticalKills);
    // 命中与击杀修炼先落实时档案（StageTraining 内部会在升级时立即写盘）。
    StageTraining(MoveTemp(P));
}
