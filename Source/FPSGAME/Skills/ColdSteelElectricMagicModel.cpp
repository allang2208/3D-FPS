#include "../UI/ColdSteelStatusModel.h"
#include "ColdSteelSkillTree.h"
#include "ColdSteelSpellCrafting.h"
#include "LightningHasteSpeed.h"
#include "../FPSGAMECharacter.h"
#include "../UI/ColdSteelEnhancementSystem.h"
#include "../Weapons/MeleeWeaponStats.h"
#include "ColdSteelSpellRewards.h"
#include "Engine/GameInstance.h"
#include "Kismet/GameplayStatics.h"

const FColdSteelSkillDefinition& UColdSteelStatusModel::ElectricMagicDefinition(FName Id) const
{return Id==TEXT("stormDomain")?StormDomainSkill:ThunderLanceSkill;}
FColdSteelSkillProgress UColdSteelStatusModel::ElectricMagicProgress(FName Id) const
{return Current.Skills.FindRef(Id);}
float UColdSteelStatusModel::ElectricMagicCooldown(FName Id) const
{return HasNoAbilityCooldown()?0.f:Current.ElectricCooldowns.FindRef(Id);}
float UColdSteelStatusModel::ElectricMagicCooldownDuration(FName Id) const
{return Current.ElectricCooldownDurations.FindRef(Id);}
FElectricMagicCast UColdSteelStatusModel::ElectricMagicStats(FName Id,int32 AtLevel,bool bApplySpecs) const
{
    const auto& D=ElectricMagicDefinition(Id);const auto& T=D.ElectricMagic;
    const int32 L=FMath::Clamp(AtLevel<0?ElectricMagicProgress(Id).Level:AtLevel,1,D.MaxLevel);
    const float Growth=float(L-1)/FMath::Max(1,D.MaxLevel-1);
    const int32 DamageLevel=L-1;
    FElectricMagicCast C;C.Hit=LightningStats(-1,false,false);auto& H=C.Hit;
    H.DamageBase=T.DamageBase+DamageLevel*T.DamagePerLevel;
    H.MagicMultiplier=T.MagicBase+DamageLevel*T.MagicPerLevel;H.IntelligenceMultiplier=T.IntelligenceBase+DamageLevel*T.IntelligencePerLevel;
    H.Cooldown=T.Cooldown-FMath::FloorToFloat(Growth*T.CooldownReduction);
    H.Range=(T.RangeBase+L*T.RangePerLevel)*T.UnitsToCM;
    H.ChainRange=T.ChainRange*T.UnitsToCM;H.Count=1+T.ChainExtraBase+(L-1)/FMath::Max(1,T.ChainLevelStep);
    H.ChainDecay=T.ChainDecay;H.StunSeconds=T.StunSeconds;
    H.ElectrifyStacks=T.ElectrifyStacks;H.ElectrifyDuration=T.ElectrifySeconds;
    H.Duration=Id==TEXT("stormDomain")?.42f:T.BeamHold;H.Fade=Id==TEXT("stormDomain")?.22f:T.BeamFade;
    H.Segments=Id==TEXT("stormDomain")?9:2;H.Jitter=Id==TEXT("stormDomain")?.10f:0.f;
    C.Radius=(T.RadiusBase+L*T.RadiusPerLevel)*T.UnitsToCM;
    C.Duration=T.Duration+FMath::FloorToFloat(Growth*T.DurationGrowth);C.StrikeSeconds=T.StrikeSeconds;
    C.MinCharge=T.MinCharge/LightningHaste::ActionSpeed(RuntimePawn());C.MaxCharge=T.MaxCharge/LightningHaste::ActionSpeed(RuntimePawn());C.ChargeBonus=T.ChargeBonus;C.StackDamage=T.StackDamage;C.bRequiresStaff=T.bRequiresStaff;
    C.HalfWidth=T.HalfWidth*T.UnitsToCM;C.Knockback=(T.KnockbackBase+FMath::FloorToFloat(Growth*T.KnockbackGrowth))*T.UnitsToCM;
    C.EndRadius=T.EndRadius*T.UnitsToCM;
    const auto Rune=ColdSteelMelee::EquippedModifiers(this);
    const int32 Chain=ColdSteelSpellCrafting::ChainSpellStacks(RuntimePawn());
    double DamageFactor=1,CooldownReduction=0;
    if(const auto* Item=Equipped();Item&&ColdSteelInventory::Text(*Item,TEXT("weaponType"))==TEXT("staff"))
        if(auto* E=GetGameInstance()->GetSubsystem<UColdSteelEnhancementSystem>())
        {
            auto Craft=[&](const TCHAR* Key){return E->CraftEffect(*Item,Key);};
            CooldownReduction=Craft(TEXT("magicCooldownPercent"))+Craft(TEXT("electricCooldownPercent"));
            const float CastSpeedBonus=float(FMath::Max(0.,Craft(TEXT("castSpeedPercent"))));
            const float ElecSpeed=float(FMath::Max(0.,Craft(TEXT("electricCastSpeedPercent"))));
            H.CastSpeed=FMath::Max(.1f,float(1.+Craft(TEXT("castSpeedPercent"))+ElecSpeed));
            const float TotalChargeSpeed=CastSpeedBonus+ElecSpeed;
            if(TotalChargeSpeed>0.f)
            {
                const float ChargeDiv=1.f+TotalChargeSpeed;
                C.MinCharge=FMath::Max(.15f,C.MinCharge/ChargeDiv);
                C.MaxCharge=FMath::Max(.30f,C.MaxCharge/ChargeDiv);
            }
            const float Range=float(1+Craft(TEXT("magicRangePercent")));H.Range*=Range;H.ChainRange*=Range;C.Radius*=Range;
            H.StunExtensionSeconds=Craft(TEXT("electricStunExtendMs"))/1000;
            DamageFactor+=Craft(TEXT("magicDamagePercent"));
            if(ColdSteelSpellCrafting::HasStaffSpecialty(*Item,TEXT("electric")))
                DamageFactor+=Craft(TEXT("electricDamagePercent"));
            DamageFactor*=1+Chain*Craft(TEXT("chainSpellDamagePercent"));
        }
    H.Range*=float(MagicRangeMultiplier());
    H.Damage=FMath::FloorToFloat(FMath::FloorToDouble(H.DamageBase+Derived(TEXT("matk"))*H.MagicMultiplier+Attribute(TEXT("int"))*H.IntelligenceMultiplier)*DamageFactor*MagicImplementMultiplier());
    const float BaseLevelMana=T.ManaBase+FMath::FloorToFloat(Growth*T.ManaGrowth);
    H.ManaCost=SpellManaCost(Id,L);

    // ── 贯穿雷枪 7 节点专精（skill-tree.json:specializations.thunderLance，ThunderLanceSpec20261129）──
    if(bApplySpecs&&Id==TEXT("thunderLance"))
    {
        const auto* Spec=ColdSteelSkillTree::FindSpec(TEXT("thunderLance"));
        auto NodeParam=[Spec](FName NodeId,const TCHAR* Key,float Default)
        {
            const auto* N=Spec?Spec->Find(NodeId):nullptr;
            return N?N->Param(Key,Default):Default;
        };

        // 1) 贯轨路：磁轨扩束 (wideRail) + 贯体震爆 (pierceSurge)
        const int32 WideRank=SpecRank(TEXT("thunderLance"),TEXT("wideRail"));
        if(WideRank>0)
        {
            const float WidthScale=1.f+SpecStat(TEXT("thunderLance"),TEXT("widthPercent"))/100.f;
            C.HalfWidth*=WidthScale;
            C.BeamVisualWidthScale=FMath::Lerp(1.f,WidthScale,.55f);
            H.Range+=float(WideRank)*NodeParam(TEXT("wideRail"),TEXT("rangeMetersPerRank"),12.f)*100.f;
            C.Knockback*=1.f+float(WideRank)*NodeParam(TEXT("wideRail"),TEXT("knockbackPercentPerRank"),25.f)/100.f;
        }
        const int32 PierceRank=SpecRank(TEXT("thunderLance"),TEXT("pierceSurge"));
        if(PierceRank>0)
        {
            C.PierceRampPerTarget=(PierceRank>=2
                ?NodeParam(TEXT("pierceSurge"),TEXT("pierceRampRank2"),18.f)
                :NodeParam(TEXT("pierceSurge"),TEXT("pierceRampRank1"),10.f))/100.f;
            C.PierceRampMaxStacks=FMath::Clamp(FMath::RoundToInt(NodeParam(TEXT("pierceSurge"),TEXT("maxPierceStacks"),4.f)),1,10);
            C.LanceToughness=PierceRank>=2
                ?NodeParam(TEXT("pierceSurge"),TEXT("toughnessRank2"),300.f)
                :NodeParam(TEXT("pierceSurge"),TEXT("toughnessRank1"),160.f);
            C.EndBlastRadiusCM=(PierceRank>=2
                ?NodeParam(TEXT("pierceSurge"),TEXT("endBlastRadiusRank2"),3.8f)
                :NodeParam(TEXT("pierceSurge"),TEXT("endBlastRadiusRank1"),2.8f))*100.f;
            C.EndBlastDamageRatio=(PierceRank>=2
                ?NodeParam(TEXT("pierceSurge"),TEXT("endBlastDamageRank2"),55.f)
                :NodeParam(TEXT("pierceSurge"),TEXT("endBlastDamageRank1"),35.f))/100.f;
            C.EndBlastElectrifyStacks=FMath::Clamp(FMath::RoundToInt(NodeParam(TEXT("pierceSurge"),TEXT("endBlastElectrifyStacks"),1.f)),0,5);
        }

        // 2) 狙裁路：高压导爆 (voltAmplify) + 穿魔狙心 (railSunder)
        const int32 VoltRank=SpecRank(TEXT("thunderLance"),TEXT("voltAmplify"));
        if(VoltRank>0)
        {
            C.StackDamage+=SpecStat(TEXT("thunderLance"),TEXT("stackDamagePercent"))/100.f;
            C.MaxElectrifyBonusStacks=FMath::Clamp(FMath::RoundToInt(NodeParam(TEXT("voltAmplify"),TEXT("maxElectrifyBonusStacks"),10.f)),1,20);
            const int32 TargetStacks=FMath::RoundToInt(VoltRank>=3
                ?NodeParam(TEXT("voltAmplify"),TEXT("electrifyStacksRank3"),3.f)
                :VoltRank==2
                    ?NodeParam(TEXT("voltAmplify"),TEXT("electrifyStacksRank2"),3.f)
                    :NodeParam(TEXT("voltAmplify"),TEXT("electrifyStacksRank1"),2.f));
            H.ElectrifyStacks=FMath::Max(H.ElectrifyStacks,TargetStacks);
            H.ElectrifyDuration+=float(VoltRank)*NodeParam(TEXT("voltAmplify"),TEXT("electrifyDurationBonusPerRank"),1.f);
        }
        const int32 SunderRank=SpecRank(TEXT("thunderLance"),TEXT("railSunder"));
        if(SunderRank>0)
        {
            const float PenPct=SunderRank>=3?NodeParam(TEXT("railSunder"),TEXT("ignoreResistRank3"),42.f)
                :SunderRank==2?NodeParam(TEXT("railSunder"),TEXT("ignoreResistRank2"),30.f)
                :NodeParam(TEXT("railSunder"),TEXT("ignoreResistRank1"),18.f);
            H.MagicPenetration=FMath::Clamp(H.MagicPenetration+PenPct/100.f,0.f,.95f);
            const float CritDmgPct=SunderRank>=3?NodeParam(TEXT("railSunder"),TEXT("headshotCritDamageRank3"),65.f)
                :SunderRank==2?NodeParam(TEXT("railSunder"),TEXT("headshotCritDamageRank2"),45.f)
                :NodeParam(TEXT("railSunder"),TEXT("headshotCritDamageRank1"),25.f);
            C.HeadshotCritDamageBonus=FMath::Max(0.f,CritDmgPct/100.f);
            const float ShredPct=SunderRank>=3?NodeParam(TEXT("railSunder"),TEXT("shredRank3"),30.f)
                :SunderRank==2?NodeParam(TEXT("railSunder"),TEXT("shredRank2"),22.f)
                :NodeParam(TEXT("railSunder"),TEXT("shredRank1"),15.f);
            C.MagicShredRatio=FMath::Clamp(ShredPct/100.f,0.f,.90f);
            C.MagicShredSeconds=FMath::Max(.5f,NodeParam(TEXT("railSunder"),TEXT("shredSeconds"),5.f));
            C.MagicShredMinElectrify=FMath::Max(1,FMath::RoundToInt(NodeParam(TEXT("railSunder"),TEXT("shredMinElectrify"),3.f)));
        }

        // 3) 迅充路：极速电容 (rapidCapacitor) + 超导回充 (arcReflux)
        const int32 CapRank=SpecRank(TEXT("thunderLance"),TEXT("rapidCapacitor"));
        if(CapRank>0)
        {
            const float ChargeRedPct=CapRank>=3?NodeParam(TEXT("rapidCapacitor"),TEXT("chargeReductionRank3"),38.f)
                :CapRank==2?NodeParam(TEXT("rapidCapacitor"),TEXT("chargeReductionRank2"),26.f)
                :NodeParam(TEXT("rapidCapacitor"),TEXT("chargeReductionRank1"),14.f);
            const float ChargeMul=FMath::Max(.35f,1.f-ChargeRedPct/100.f);
            C.MaxCharge=FMath::Max(.35f,C.MaxCharge*ChargeMul);
            C.MinCharge=FMath::Max(.18f,C.MinCharge*ChargeMul);
            C.SpreadScale=FMath::Clamp(1.f-float(CapRank)*NodeParam(TEXT("rapidCapacitor"),TEXT("spreadReductionPerRank"),25.f)/100.f,0.f,1.f);
            const float ManaCut=FMath::Clamp(float(CapRank)*NodeParam(TEXT("rapidCapacitor"),TEXT("manaReductionPerRank"),8.f)/100.f,0.f,.75f);
            ColdSteelSpellCrafting::ApplySpecManaDiscount(H.ManaCost,BaseLevelMana,ManaCut);
        }
        const int32 RefluxRank=SpecRank(TEXT("thunderLance"),TEXT("arcReflux"));
        if(RefluxRank>0)
        {
            const float CdPct=FMath::Clamp((RefluxRank>=2
                ?NodeParam(TEXT("arcReflux"),TEXT("cooldownBonusPercentRank2"),15.f)
                :NodeParam(TEXT("arcReflux"),TEXT("cooldownBonusPercentRank1"),8.f))/100.f,0.f,.35f);
            H.Cooldown=FMath::Max(4.f,H.Cooldown*(1.f-CdPct));
            C.RefluxCooldownRefund=RefluxRank>=2
                ?NodeParam(TEXT("arcReflux"),TEXT("cooldownRefundRank2"),2.f)
                :NodeParam(TEXT("arcReflux"),TEXT("cooldownRefundRank1"),1.2f);
            C.RefluxManaRefund=RefluxRank>=2
                ?NodeParam(TEXT("arcReflux"),TEXT("manaRefundRank2"),16.f)
                :NodeParam(TEXT("arcReflux"),TEXT("manaRefundRank1"),10.f);
            C.RefluxMaxTriggers=FMath::Clamp(FMath::RoundToInt(NodeParam(TEXT("arcReflux"),TEXT("maxTriggersPerCast"),4.f)),0,10);
        }

        // 4) 核心：行雷过充 (mobileOverchargeCore)
        if(SpecRank(TEXT("thunderLance"),TEXT("mobileOverchargeCore"))>0)
        {
            C.bMobileOverchargeCore=true;
            C.MobileMoveSpeedScale=FMath::Clamp(NodeParam(TEXT("mobileOverchargeCore"),TEXT("moveSpeedPercent"),65.f)/100.f,.25f,1.f);
            C.ChargeDamageReduction=FMath::Clamp(NodeParam(TEXT("mobileOverchargeCore"),TEXT("chargeDamageReductionPercent"),30.f)/100.f,0.f,.75f);
            C.OverchargeSeconds=FMath::Clamp(NodeParam(TEXT("mobileOverchargeCore"),TEXT("overchargeSeconds"),1.f),.2f,3.f);
            C.OverchargeDamageBonus=FMath::Clamp(NodeParam(TEXT("mobileOverchargeCore"),TEXT("overchargeDamageBonusPercent"),35.f)/100.f,0.f,1.5f);
            C.OverchargeWallPierceCM=FMath::Clamp(NodeParam(TEXT("mobileOverchargeCore"),TEXT("wallPierceMeters"),2.f)*100.f,0.f,500.f);
            C.OverchargeStunSeconds=FMath::Clamp(NodeParam(TEXT("mobileOverchargeCore"),TEXT("overchargeStunSeconds"),1.2f),0.f,4.f);
            C.OverchargeBeamWidthScale=FMath::Clamp(NodeParam(TEXT("mobileOverchargeCore"),TEXT("overchargeBeamWidthScale"),1.75f),1.f,3.f);
        }
    }
    // ── 雷暴领域 8 节点双核心互斥专精（skill-tree.json:specializations.stormDomain，StormDomainSpec20261129）──
    else if(bApplySpecs&&Id==TEXT("stormDomain"))
    {
        const auto* Spec=ColdSteelSkillTree::FindSpec(TEXT("stormDomain"));
        auto NodeParam=[Spec](FName NodeId,const TCHAR* Key,float Default)
        {
            const auto* N=Spec?Spec->Find(NodeId):nullptr;
            return N?N->Param(Key,Default):Default;
        };

        // 1) 雷幕路：雷云扩张 (tempestCanopy) + 分叉骤雨 (forkedSquall)
        const int32 CanopyRank=SpecRank(TEXT("stormDomain"),TEXT("tempestCanopy"));
        if(CanopyRank>0)
        {
            const float RadiusScale=1.f+SpecStat(TEXT("stormDomain"),TEXT("radiusPercent"))/100.f;
            C.Radius*=RadiusScale;
            C.Duration+=float(CanopyRank)*NodeParam(TEXT("tempestCanopy"),TEXT("durationBonusPerRank"),1.5f);
            const float IntRedPct=CanopyRank>=3?NodeParam(TEXT("tempestCanopy"),TEXT("strikeIntervalReductionRank3"),26.f)
                :CanopyRank==2?NodeParam(TEXT("tempestCanopy"),TEXT("strikeIntervalReductionRank2"),18.f)
                :NodeParam(TEXT("tempestCanopy"),TEXT("strikeIntervalReductionRank1"),10.f);
            C.StrikeSeconds=FMath::Max(.25f,C.StrikeSeconds*(1.f-FMath::Clamp(IntRedPct/100.f,0.f,.70f)));
        }
        const int32 SquallRank=SpecRank(TEXT("stormDomain"),TEXT("forkedSquall"));
        if(SquallRank>0)
        {
            C.DomainExtraBolts=FMath::Clamp(FMath::RoundToInt(SquallRank>=2
                ?NodeParam(TEXT("forkedSquall"),TEXT("extraBoltsRank2"),2.f)
                :NodeParam(TEXT("forkedSquall"),TEXT("extraBoltsRank1"),1.f)),0,4);
            C.DomainSubBoltDamageRatio=FMath::Clamp((SquallRank>=2
                ?NodeParam(TEXT("forkedSquall"),TEXT("subBoltDamageRank2"),80.f)
                :NodeParam(TEXT("forkedSquall"),TEXT("subBoltDamageRank1"),65.f))/100.f,.2f,1.5f);
            const float TargetChainCM=(SquallRank>=2
                ?NodeParam(TEXT("forkedSquall"),TEXT("chainRangeMetersRank2"),4.8f)
                :NodeParam(TEXT("forkedSquall"),TEXT("chainRangeMetersRank1"),3.6f))*100.f;
            const float BaseChainCM=FMath::Max(1.f,T.ChainRange*T.UnitsToCM);
            H.ChainRange=FMath::Max(H.ChainRange,H.ChainRange*(TargetChainCM/BaseChainCM));
            const float DecayPct=SquallRank>=2
                ?NodeParam(TEXT("forkedSquall"),TEXT("chainDecayRank2"),0.f)
                :NodeParam(TEXT("forkedSquall"),TEXT("chainDecayRank1"),15.f);
            H.ChainDecay=FMath::Clamp(DecayPct/100.f,0.f,.9f);
        }

        // 2) 雷压路：高压雷击 (staticPressure) + 过载催化 (overloadCatalyst)
        const int32 PressureRank=SpecRank(TEXT("stormDomain"),TEXT("staticPressure"));
        if(PressureRank>0)
        {
            const float DmgScale=1.f+SpecStat(TEXT("stormDomain"),TEXT("damagePercent"))/100.f;
            H.Damage=FMath::FloorToFloat(H.Damage*DmgScale);
            H.StunSeconds+=float(PressureRank)*NodeParam(TEXT("staticPressure"),TEXT("stunBonusPerRank"),.15f);
            C.DomainToughness=PressureRank>=3?NodeParam(TEXT("staticPressure"),TEXT("toughnessRank3"),200.f)
                :PressureRank==2?NodeParam(TEXT("staticPressure"),TEXT("toughnessRank2"),140.f)
                :NodeParam(TEXT("staticPressure"),TEXT("toughnessRank1"),80.f);
        }
        const int32 CatRank=SpecRank(TEXT("stormDomain"),TEXT("overloadCatalyst"));
        if(CatRank>0)
        {
            const int32 StackBonus=FMath::RoundToInt(CatRank>=3?NodeParam(TEXT("overloadCatalyst"),TEXT("electrifyBonusRank3"),2.f)
                :CatRank==2?NodeParam(TEXT("overloadCatalyst"),TEXT("electrifyBonusRank2"),1.f)
                :NodeParam(TEXT("overloadCatalyst"),TEXT("electrifyBonusRank1"),1.f));
            H.ElectrifyStacks+=FMath::Max(0,StackBonus);
            H.ElectrifyDuration+=float(CatRank)*NodeParam(TEXT("overloadCatalyst"),TEXT("electrifyDurationBonusPerRank"),1.f);
            const float OvDmgPct=CatRank>=3?NodeParam(TEXT("overloadCatalyst"),TEXT("overloadDamageRank3"),80.f)
                :CatRank==2?NodeParam(TEXT("overloadCatalyst"),TEXT("overloadDamageRank2"),50.f)
                :NodeParam(TEXT("overloadCatalyst"),TEXT("overloadDamageRank1"),25.f);
            H.OverloadDamage=FMath::FloorToFloat(H.OverloadDamage*(1.f+FMath::Max(0.f,OvDmgPct/100.f)));
            const float OvRangeM=CatRank>=3?NodeParam(TEXT("overloadCatalyst"),TEXT("overloadRangeMetersRank3"),2.5f)
                :CatRank==2?NodeParam(TEXT("overloadCatalyst"),TEXT("overloadRangeMetersRank2"),1.8f)
                :NodeParam(TEXT("overloadCatalyst"),TEXT("overloadRangeMetersRank1"),1.f);
            H.OverloadRange+=FMath::Max(0.f,OvRangeM*100.f);
            const float ShredPct=CatRank>=3?NodeParam(TEXT("overloadCatalyst"),TEXT("shredRank3"),30.f)
                :CatRank==2?NodeParam(TEXT("overloadCatalyst"),TEXT("shredRank2"),22.f)
                :NodeParam(TEXT("overloadCatalyst"),TEXT("shredRank1"),15.f);
            C.DomainOverloadShredRatio=FMath::Clamp(ShredPct/100.f,0.f,.90f);
            C.DomainOverloadShredSeconds=FMath::Max(.5f,NodeParam(TEXT("overloadCatalyst"),TEXT("shredSeconds"),5.f));
        }

        // 3) 巡航路：御雷巡航 (stormStride) + 风暴之眼 (eyeOfStorm)
        const int32 StrideRank=SpecRank(TEXT("stormDomain"),TEXT("stormStride"));
        if(StrideRank>0)
        {
            const float MovePct=StrideRank>=3?NodeParam(TEXT("stormStride"),TEXT("moveSpeedRank3"),22.f)
                :StrideRank==2?NodeParam(TEXT("stormStride"),TEXT("moveSpeedRank2"),15.f)
                :NodeParam(TEXT("stormStride"),TEXT("moveSpeedRank1"),8.f);
            C.DomainMoveSpeedScale=1.f+FMath::Clamp(MovePct/100.f,0.f,1.f);
            const float DrPct=StrideRank>=3?NodeParam(TEXT("stormStride"),TEXT("damageReductionRank3"),25.f)
                :StrideRank==2?NodeParam(TEXT("stormStride"),TEXT("damageReductionRank2"),18.f)
                :NodeParam(TEXT("stormStride"),TEXT("damageReductionRank1"),10.f);
            C.DomainDamageReduction=FMath::Clamp(DrPct/100.f,0.f,.75f);
            const float ManaCut=FMath::Clamp(float(StrideRank)*NodeParam(TEXT("stormStride"),TEXT("manaReductionPerRank"),10.f)/100.f,0.f,.75f);
            ColdSteelSpellCrafting::ApplySpecManaDiscount(H.ManaCost,BaseLevelMana,ManaCut);
        }
        const int32 EyeRank=SpecRank(TEXT("stormDomain"),TEXT("eyeOfStorm"));
        if(EyeRank>0)
        {
            const float CdPct=FMath::Clamp((EyeRank>=2
                ?NodeParam(TEXT("eyeOfStorm"),TEXT("cooldownBonusPercentRank2"),18.f)
                :NodeParam(TEXT("eyeOfStorm"),TEXT("cooldownBonusPercentRank1"),10.f))/100.f,0.f,.35f);
            H.Cooldown=FMath::Max(4.f,H.Cooldown*(1.f-CdPct));
            C.DomainRefluxCooldownRefund=EyeRank>=2
                ?NodeParam(TEXT("eyeOfStorm"),TEXT("cooldownRefundRank2"),1.4f)
                :NodeParam(TEXT("eyeOfStorm"),TEXT("cooldownRefundRank1"),.9f);
            C.DomainRefluxManaRefund=EyeRank>=2
                ?NodeParam(TEXT("eyeOfStorm"),TEXT("manaRefundRank2"),12.f)
                :NodeParam(TEXT("eyeOfStorm"),TEXT("manaRefundRank1"),7.f);
            C.DomainRefluxMaxTriggers=FMath::Clamp(FMath::RoundToInt(NodeParam(TEXT("eyeOfStorm"),TEXT("maxTriggersPerCast"),5.f)),0,12);
        }

        // 4) 核心二选一（互斥）：雷脉共鸣 (conduitResonanceCore) vs 风暴信标 (stormBeaconCore)
        if(SpecRank(TEXT("stormDomain"),TEXT("conduitResonanceCore"))>0)
        {
            C.bConduitResonanceCore=true;
            C.ResonanceCooldown=FMath::Clamp(NodeParam(TEXT("conduitResonanceCore"),TEXT("resonanceCooldown"),.5f),.1f,3.f);
            C.ResonanceDamageRatio=FMath::Clamp(NodeParam(TEXT("conduitResonanceCore"),TEXT("resonanceDamagePercent"),115.f)/100.f,.25f,3.f);
            C.ResonanceElectrifyStacks=FMath::Clamp(FMath::RoundToInt(NodeParam(TEXT("conduitResonanceCore"),TEXT("resonanceElectrifyStacks"),2.f)),0,6);
            C.ResonanceCritChanceBonus=FMath::Clamp(NodeParam(TEXT("conduitResonanceCore"),TEXT("resonanceCritChance"),20.f),0.f,100.f);
            C.ResonanceExtendEvery=FMath::Clamp(FMath::RoundToInt(NodeParam(TEXT("conduitResonanceCore"),TEXT("resonanceExtendEvery"),3.f)),1,10);
            C.ResonanceExtendSeconds=FMath::Clamp(NodeParam(TEXT("conduitResonanceCore"),TEXT("resonanceExtendSeconds"),1.2f),0.f,5.f);
            C.ResonanceMaxExtendSeconds=FMath::Clamp(NodeParam(TEXT("conduitResonanceCore"),TEXT("resonanceMaxExtendSeconds"),4.8f),0.f,15.f);
        }
        else if(SpecRank(TEXT("stormDomain"),TEXT("stormBeaconCore"))>0)
        {
            C.bStormBeaconCore=true;
            C.BeaconExtendSeconds=FMath::Clamp(NodeParam(TEXT("stormBeaconCore"),TEXT("beaconExtendSeconds"),3.f),0.f,10.f);
            C.BeaconStrikeRateBonus=FMath::Clamp(NodeParam(TEXT("stormBeaconCore"),TEXT("beaconStrikeRateBonusPercent"),35.f)/100.f,0.f,2.f);
            C.BeaconRadiusBonus=FMath::Clamp(NodeParam(TEXT("stormBeaconCore"),TEXT("beaconRadiusBonusPercent"),20.f)/100.f,0.f,1.5f);
            C.BeaconFinaleRadiusCM=FMath::Clamp(NodeParam(TEXT("stormBeaconCore"),TEXT("beaconFinaleRadiusMeters"),6.f)*100.f,100.f,1600.f);
            C.BeaconFinaleDamageRatio=FMath::Clamp(NodeParam(TEXT("stormBeaconCore"),TEXT("beaconFinaleDamagePercent"),220.f)/100.f,.5f,5.f);
            C.BeaconFinaleStunSeconds=FMath::Clamp(NodeParam(TEXT("stormBeaconCore"),TEXT("beaconFinaleStunSeconds"),1.2f),0.f,4.f);
            C.BeaconFinaleToughness=FMath::Clamp(NodeParam(TEXT("stormBeaconCore"),TEXT("beaconFinaleToughness"),300.f),0.f,1000.f);
        }
    }

    ColdSteelSpellCrafting::ApplyCooldownMultipliers(H.Cooldown,CooldownReduction,SetEffect(TEXT("cooldown")),
        Rune.SkillCooldown*Rune.MagicCooldown);
    // Guardrail: keep Storm Domain baseline uptime <= 0.85 so it cannot run permanently without gaps.
    if(Id==TEXT("stormDomain"))
        H.Cooldown=FMath::Max(H.Cooldown,C.Duration/.85f);
    ApplySpellCastSpeed(H.CastSpeed);
    return C;
}
bool UColdSteelStatusModel::BeginElectricMagicCast(FName Id,const FElectricMagicCast& Spell)
{
    if(!ElectricMagic::IsSkill(Id)||Current.ElectricReservedMana.Contains(Id)||ElectricMagicCooldown(Id)>0||!CanSpendMana(Spell.Hit.ManaCost)||(Spell.bRequiresStaff&&!HasEquippedStaff()))return false;
    SyncRuntime();auto P=Snapshot();const float Before=P.Mana;
    if(!HasInfiniteMana())P.Mana-=Spell.Hit.ManaCost;
    const float Paid=Before-P.Mana;
    P.ElectricReservedMana.Add(Id,Paid);
    P.ElectricCooldowns.Add(Id,HasNoAbilityCooldown()?0.f:Spell.Hit.Cooldown);
    P.ElectricCooldownDurations.Add(Id,P.ElectricCooldowns.FindRef(Id));
    const bool bOk=CommitState(MoveTemp(P));
    if(bOk)ArmStaffCrownManaRefund(Paid);
    return bOk;
}
bool UColdSteelStatusModel::CommitElectricMagicRelease(FName Id)
{
    if(!Current.ElectricReservedMana.Contains(Id))return false;
    if(ElectricMagicDefinition(Id).ElectricMagic.bRequiresStaff&&!HasEquippedStaff())return false;
    SyncRuntime();auto P=Snapshot();P.ElectricReservedMana.Remove(Id);const bool Released=CommitState(MoveTemp(P));
    if(Released)NotifyMagicReleased();return Released;
}
void UColdSteelStatusModel::ApplyStormDomainReflux(float CooldownSeconds,float ManaAmount)
{
    if(CooldownSeconds<=0.f&&ManaAmount<=0.f)return;
    if(CooldownSeconds>0.f&&!HasNoAbilityCooldown())
    {
        SyncRuntime();auto P=Snapshot();
        if(float* Cd=P.ElectricCooldowns.Find(TEXT("stormDomain"));Cd&&!P.ElectricReservedMana.Contains(TEXT("stormDomain"))&&*Cd>0.f)
        {
            const float BeforeCd=*Cd;
            const float FloorCd=FMath::Min(BeforeCd,4.f);
            *Cd=FMath::Max(FloorCd,BeforeCd-CooldownSeconds);
            if(*Cd<BeforeCd)
            {
                ++CooldownReductionRevisions.FindOrAdd(TEXT("stormDomain"));
                StageTraining(MoveTemp(P));
            }
        }
    }
    if(ManaAmount>0.f&&!HasInfiniteMana())
        if(auto* Pawn=RuntimePawn();Pawn&&Pawn->HasAuthority())
            RestoreMagicCrystalResources(Pawn,0.f,ManaAmount);
}
void UColdSteelStatusModel::FinishElectricMagicCast(FName Id,const FElectricMagicRewards& Batch)
{
    if(!ElectricMagic::IsSkill(Id)||(Batch.Hit.Hits<=0&&Batch.RefluxCooldownRefund<=0.f&&Batch.RefluxManaRefund<=0.f))return;
    SyncRuntime();auto P=Snapshot();const auto& D=ElectricMagicDefinition(Id);const auto& T=D.ElectricMagic;const auto& R=Batch.Hit;
    if(Id==TEXT("thunderLance")&&Batch.RefluxCooldownRefund>0.f&&!HasNoAbilityCooldown())
        if(float* Cd=P.ElectricCooldowns.Find(Id);Cd&&!P.ElectricReservedMana.Contains(Id)&&*Cd>0.f)
        {
            const float Before=*Cd;
            const float FloorCd=FMath::Min(Before,3.f);
            *Cd=FMath::Max(FloorCd,*Cd-Batch.RefluxCooldownRefund);
            if(*Cd<Before)++CooldownReductionRevisions.FindOrAdd(Id);
        }
    if(R.Hits>0)
    {
        ColdSteelSpellRewards::AccumulateHitKillTraining(P,D,T,R.Hits,R.Kills,Batch.bMultiHit);
        ColdSteelSpellRewards::AccumulateCriticalTraining(P,CriticalStrikeSkill,R.CriticalHits,R.CriticalKills);
        ColdSteelSpellRewards::AccumulateKillExperience(P,R.KillRewards,*this);
    }
    if(StageTraining(MoveTemp(P)))for(const auto& K:R.KillRewards)RewardedVictims.Add(K.Key);
    if(Id==TEXT("thunderLance")&&Batch.RefluxManaRefund>0.f&&!HasInfiniteMana())
        if(auto* Pawn=RuntimePawn();Pawn&&Pawn->HasAuthority())
            RestoreMagicCrystalResources(Pawn,0.f,Batch.RefluxManaRefund);
}
