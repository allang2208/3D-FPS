#include "ColdSteelSpellRewards.h"
#include "../Weapons/Bow/EclipseBowMark.h"
#include "ColdSteelSpellCrafting.h"
#include "ColdSteelSpellFeedback.h"
#include "../Monsters/UnknownSpellCombat.h"
#include "../Combat/RangedAttackQuery.h"
#include "../UI/ColdSteelStatusModel.h"
#include "../Dungeons/WardBreakableGlass.h"
#include "../UI/ColdSteelEnhancementSystem.h"
#include "../Combat/CombatFormulaRuntime.h"
#include "../Combat/CombatStatusFormula.h"
#include "../Weapons/MeleeWeaponStats.h"
#include "../Monsters/MonsterCombatComponent.h"
#include "../FPSGAMECharacter.h"
#include "ColdSteelSkillRules.h"
#include "ColdSteelSkillTree.h"
#include "FPSElectricMagicComponent.h"
#include "LightningDamage.h"
#include "../Production/ThunderHammerRunes.h"
#include "../Production/ThunderHammerPommel.h"
#include "Components/PrimitiveComponent.h"
#include "Engine/GameInstance.h"
#include "Kismet/GameplayStatics.h"

FColdSteelSkillProgress UColdSteelStatusModel::LightningProgress() const
{return Current.Skills.FindRef(LightningSkill.Id);}

FLightningCast UColdSteelStatusModel::LightningStats(int32 AtLevel,bool bApplyFocus,bool bApplySpecs) const
{
    const int32 L=FMath::Clamp(AtLevel<0?LightningProgress().Level:AtLevel,1,LightningSkill.MaxLevel);
    const auto& T=LightningSkill.Lightning;FLightningCast C;
    C.DamageBase=T.DamageBase+L*T.DamagePerLevel;
    C.MagicMultiplier=T.MagicBase+L*T.MagicPerLevel;C.IntelligenceMultiplier=T.IntelligenceBase+L*T.IntelligencePerLevel;
    const double Matk=Derived(TEXT("matk")),Intelligence=Attribute(TEXT("int"));
    C.Count=T.CountBase+(L-1)/T.CountLevelStep;C.Cooldown=T.Cooldown;
    C.Range=T.Range*T.UnitsToCM;C.AimRadius=T.AimRadius*T.UnitsToCM;C.ChainRange=T.ChainRange*T.UnitsToCM;
    C.StunSeconds=T.StunBase+L*T.StunPerLevel;C.ChainDecay=T.ChainDecay;
    C.Duration=T.Duration;C.Fade=T.Fade;C.Segments=T.Segments;C.Jitter=T.Jitter;
    C.ElectrifyStacks=T.ElectrifyStacks;C.ElectrifyDuration=T.ElectrifyDuration;C.ElectricBonusPerStack=T.ElectricBonusPerStack;
    C.OverloadStacks=T.OverloadStacks;C.OverloadStun=T.OverloadStun;C.OverloadRange=T.OverloadRange*T.UnitsToCM;
    ThunderHammerRunes::Configure(C,ActiveProductionTool()?ActiveProductionTool():Equipped());
    C.OverloadDamage=FMath::FloorToFloat(T.OverloadBase+Matk*T.OverloadMagic+Intelligence*T.OverloadIntelligence);
    C.CriticalChance=Derived(TEXT("crit"));C.CriticalDamageBonus=CriticalStrikeEffect().CriticalDamageBonus;
    const auto Rune=ColdSteelMelee::EquippedModifiers(this);
    C.MagicDamageBonus=(1+SetEffect(TEXT("magicDamage")))*Rune.MagicDamage-1;
    double DamageFactor=1,CooldownReduction=0;
    const int32 Chain=ColdSteelSpellCrafting::ChainSpellStacks(RuntimePawn());
    if(const auto* Item=Equipped();Item&&ColdSteelInventory::Text(*Item,TEXT("weaponType"))==TEXT("staff"))
        if(auto* E=GetGameInstance()->GetSubsystem<UColdSteelEnhancementSystem>())
        {
            auto Craft=[&](const TCHAR* Key){return E->CraftEffect(*Item,Key);};
            ColdSteelSpellCrafting::ApplyCriticalStats(C,*E,*Item,Chain);
            CooldownReduction=Craft(TEXT("magicCooldownPercent"))+Craft(TEXT("electricCooldownPercent"));C.Range*=1+Craft(TEXT("magicRangePercent"));
            const double Area=1+Craft(TEXT("magicRangePercent"));C.AimRadius*=Area;C.ChainRange*=Area;
            C.CastSpeed=FMath::Max(.1f,float(1+Craft(TEXT("castSpeedPercent"))+Craft(TEXT("electricCastSpeedPercent"))));
            C.StunExtensionSeconds=Craft(TEXT("electricStunExtendMs"))/1000;
            DamageFactor+=Craft(TEXT("magicDamagePercent"));
            ColdSteelSpellCrafting::ApplyChainAndCastHaste(C,*E,*Item);
            if(ColdSteelSpellCrafting::HasStaffSpecialty(*Item,TEXT("electric")))
                DamageFactor+=Craft(TEXT("electricDamagePercent"));
            DamageFactor*=1+Chain*Craft(TEXT("chainSpellDamagePercent"));
        }
    C.Range*=float(MagicRangeMultiplier());
    if(bApplySpecs)
    {
        const auto* Spec=ColdSteelSkillTree::FindSpec(TEXT("lightningStrike"));
        auto NodeParam=[Spec](FName NodeId,const TCHAR* Key,float Default)
        {
            const auto* N=Spec?Spec->Find(NodeId):nullptr;
            return N?N->Param(Key,Default):Default;
        };

        // 1. Chain line: 弧光延链 (+targets & +chainRange) & 递进增压 (no decay + per-hop ramp + toughness)
        const int32 ArcRank=SpecRank(TEXT("lightningStrike"),TEXT("arcRelay"));
        if(ArcRank>0)
        {
            C.Count+=FMath::RoundToInt(SpecStat(TEXT("lightningStrike"),TEXT("extraTargets")));
            C.ChainRange+=ArcRank*NodeParam(TEXT("arcRelay"),TEXT("chainRangeMetersPerRank"),1.2f)*100.f;
        }
        const int32 SurgeRank=SpecRank(TEXT("lightningStrike"),TEXT("surgeConduct"));
        if(SurgeRank>0)
        {
            C.ChainDecay=0.f;
            const float RampPct=SurgeRank>=2?NodeParam(TEXT("surgeConduct"),TEXT("rampPercentRank2"),12.f)
                :NodeParam(TEXT("surgeConduct"),TEXT("rampPercentRank1"),6.f);
            C.ChainRampPerHop=FMath::Clamp(RampPct/100.f,0.f,.5f);
            C.ChainRampMaxHops=FMath::Clamp(FMath::RoundToInt(NodeParam(TEXT("surgeConduct"),TEXT("rampMaxHops"),6.f)),1,12);
            C.HopToughness=SurgeRank>=2?NodeParam(TEXT("surgeConduct"),TEXT("toughnessRank2"),150.f)
                :NodeParam(TEXT("surgeConduct"),TEXT("toughnessRank1"),80.f);
        }

        // 2. Overload line: 高压感电 (+stacks, +duration, +electricBonus) & 超导过载 (lower threshold, +range, +damage, magic shred)
        const int32 HvRank=SpecRank(TEXT("lightningStrike"),TEXT("highVoltage"));
        if(HvRank>0)
        {
            const int32 Stacks=HvRank>=3?FMath::RoundToInt(NodeParam(TEXT("highVoltage"),TEXT("stacksRank3"),3.f))
                :HvRank==2?FMath::RoundToInt(NodeParam(TEXT("highVoltage"),TEXT("stacksRank2"),2.f))
                :FMath::RoundToInt(NodeParam(TEXT("highVoltage"),TEXT("stacksRank1"),2.f));
            C.ElectrifyStacks=FMath::Max(C.ElectrifyStacks,Stacks);
            C.ElectrifyDuration+=HvRank*NodeParam(TEXT("highVoltage"),TEXT("durationBonusPerRank"),1.f);
            const float BonusPct=HvRank>=3?NodeParam(TEXT("highVoltage"),TEXT("electricBonusRank3"),6.f)
                :HvRank==2?NodeParam(TEXT("highVoltage"),TEXT("electricBonusRank2"),5.f)
                :NodeParam(TEXT("highVoltage"),TEXT("electricBonusRank1"),4.f);
            C.ElectricBonusPerStack=FMath::Max(C.ElectricBonusPerStack,BonusPct/100.f);
        }
        const int32 ScRank=SpecRank(TEXT("lightningStrike"),TEXT("superconduct"));
        if(ScRank>0)
        {
            const int32 Thresh=ScRank>=3?FMath::RoundToInt(NodeParam(TEXT("superconduct"),TEXT("thresholdRank3"),3.f))
                :ScRank==2?FMath::RoundToInt(NodeParam(TEXT("superconduct"),TEXT("thresholdRank2"),4.f))
                :FMath::RoundToInt(NodeParam(TEXT("superconduct"),TEXT("thresholdRank1"),4.f));
            C.OverloadStacks=FMath::Clamp(Thresh,1,C.OverloadStacks);
            const float RangeBonusM=ScRank>=3?NodeParam(TEXT("superconduct"),TEXT("rangeBonusRank3Meters"),3.25f)
                :ScRank==2?NodeParam(TEXT("superconduct"),TEXT("rangeBonusRank2Meters"),2.25f)
                :NodeParam(TEXT("superconduct"),TEXT("rangeBonusRank1Meters"),1.25f);
            C.OverloadRange+=FMath::Max(0.f,RangeBonusM*100.f);
            const float DmgBonusPct=ScRank>=3?NodeParam(TEXT("superconduct"),TEXT("damageBonusRank3"),110.f)
                :ScRank==2?NodeParam(TEXT("superconduct"),TEXT("damageBonusRank2"),70.f)
                :NodeParam(TEXT("superconduct"),TEXT("damageBonusRank1"),35.f);
            C.OverloadDamage=FMath::FloorToFloat(C.OverloadDamage*(1.f+FMath::Max(0.f,DmgBonusPct/100.f)));
            const float ShredPct=ScRank>=3?NodeParam(TEXT("superconduct"),TEXT("shredRank3"),30.f)
                :ScRank==2?NodeParam(TEXT("superconduct"),TEXT("shredRank2"),22.f)
                :NodeParam(TEXT("superconduct"),TEXT("shredRank1"),15.f);
            C.OverloadMagicShredRatio=FMath::Clamp(ShredPct/100.f,0.f,.90f);
            C.OverloadMagicShredSeconds=FMath::Max(0.f,NodeParam(TEXT("superconduct"),TEXT("shredSeconds"),4.f));
        }

        // 3. Tempo line: 远距锁雷 (+range, +aimRadius, -cooldown%, +castSpeed) & 静电回涌 (+crit, +critDmg, overload/kill CD+MP reflux)
        const int32 FarRank=SpecRank(TEXT("lightningStrike"),TEXT("farReach"));
        if(FarRank>0)
        {
            C.Range+=SpecStat(TEXT("lightningStrike"),TEXT("rangeMeters"))*100.f;
            C.AimRadius+=FarRank*NodeParam(TEXT("farReach"),TEXT("aimRadiusMetersPerRank"),.6f)*100.f;
            const float CdPct=FMath::Clamp(FarRank*NodeParam(TEXT("farReach"),TEXT("cooldownReductionPercentPerRank"),4.f)/100.f,0.f,.35f);
            C.Cooldown=FMath::Max(2.f,C.Cooldown*(1.f-CdPct));
            C.CastSpeed*=1.f+FarRank*NodeParam(TEXT("farReach"),TEXT("castSpeedPercentPerRank"),10.f)/100.f;
        }
        const int32 RefluxRank=SpecRank(TEXT("lightningStrike"),TEXT("staticReflux"));
        if(RefluxRank>0)
        {
            const float CritAdd=RefluxRank>=2?NodeParam(TEXT("staticReflux"),TEXT("critChanceRank2"),16.f)
                :NodeParam(TEXT("staticReflux"),TEXT("critChanceRank1"),8.f);
            const float CritDmgPct=RefluxRank>=2?NodeParam(TEXT("staticReflux"),TEXT("critDamageRank2"),35.f)
                :NodeParam(TEXT("staticReflux"),TEXT("critDamageRank1"),20.f);
            C.CriticalChance+=FMath::Max(0.f,CritAdd);
            C.CriticalDamageBonus+=FMath::Max(0.f,CritDmgPct/100.f);
            C.RefluxCooldownRefund=RefluxRank>=2?NodeParam(TEXT("staticReflux"),TEXT("cooldownRefundRank2"),1.f)
                :NodeParam(TEXT("staticReflux"),TEXT("cooldownRefundRank1"),.6f);
            C.RefluxManaRefund=RefluxRank>=2?NodeParam(TEXT("staticReflux"),TEXT("manaRefundRank2"),6.f)
                :NodeParam(TEXT("staticReflux"),TEXT("manaRefundRank1"),4.f);
            C.RefluxMaxTriggers=FMath::Clamp(FMath::RoundToInt(NodeParam(TEXT("staticReflux"),TEXT("maxTriggersPerCast"),4.f)),0,12);
        }

        // 4. Core keystone: 孤雷回弹 (bounce back on 2+ targets; sky thunder burst on lone isolated target)
        if(SpecRank(TEXT("lightningStrike"),TEXT("voltaicBounceCore"))>0)
        {
            C.bVoltaicBounceCore=true;
            C.BounceRepeatDamageRatio=FMath::Clamp(NodeParam(TEXT("voltaicBounceCore"),TEXT("repeatDamagePercent"),75.f)/100.f,.1f,1.5f);
            C.SkyThunderDelaySeconds=FMath::Clamp(NodeParam(TEXT("voltaicBounceCore"),TEXT("skyThunderDelaySeconds"),.28f),.08f,1.5f);
            C.SkyThunderPerHopRatio=FMath::Clamp(NodeParam(TEXT("voltaicBounceCore"),TEXT("skyThunderPerHopPercent"),35.f)/100.f,.05f,1.5f);
            C.SkyThunderMaxHops=FMath::Clamp(FMath::RoundToInt(NodeParam(TEXT("voltaicBounceCore"),TEXT("skyThunderMaxHops"),4.f)),1,8);
            C.SkyThunderElectrifyStacks=FMath::Clamp(FMath::RoundToInt(NodeParam(TEXT("voltaicBounceCore"),TEXT("skyThunderElectrifyStacks"),1.f)),0,10);
            C.SkyThunderToughness=FMath::Max(0.f,NodeParam(TEXT("voltaicBounceCore"),TEXT("skyThunderToughness"),180.f));
        }
    }
    C.Count=FMath::Clamp(C.Count,1,16);
    C.Damage=FMath::FloorToFloat(FMath::FloorToDouble(C.DamageBase+Matk*C.MagicMultiplier+Intelligence*C.IntelligenceMultiplier)*DamageFactor*MagicImplementMultiplier());
    C.ManaCost=SpellManaCost(TEXT("lightningStrike"),L,bApplyFocus);
    ColdSteelSpellCrafting::ApplyCooldownMultipliers(C.Cooldown,CooldownReduction,SetEffect(TEXT("cooldown")),
        Rune.SkillCooldown*Rune.MagicCooldown);
    if(bApplyFocus)ApplySpellCastSpeed(C.CastSpeed);
    return C;
}

bool UColdSteelStatusModel::BeginLightningCast(const FLightningCast& Spell)
{
    if(LightningCooldown()>0){Message=TEXT("闪电尚未就绪");return false;}
    if(!CanSpendMana(Spell.ManaCost)){Message=TEXT("魔法不足");return false;}
    SyncRuntime();auto P=Snapshot();const float Paid=HasInfiniteMana()?0.f:Spell.ManaCost;if(Paid>0.f)P.Mana-=Paid;
    P.LightningCooldown=HasNoAbilityCooldown()?0.f:Spell.Cooldown;P.LightningCooldownDuration=P.LightningCooldown;
    const bool bOk=CommitState(P);
    if(bOk)ArmStaffCrownManaRefund(Paid);
    return bOk;
}

bool UColdSteelStatusModel::ApplyLightningHit(APawn* Shooter,AActor* Target,const FVector& Origin,const FLightningCast& Spell,float Damage,FLightningRewards& Batch,bool bTrain,const FHitResult* DirectHit,FEclipseBowShot* EclipseShot,float BonusToughness,bool* bOutKill)
{
    if(bOutKill)*bOutKill=false;
    if(UnknownSpell::IsCaster(Shooter))
    {
        const bool Applied=UnknownSpell::Hit(Shooter,Target,Damage,Spell.CriticalChance,Spell.CriticalDamageBonus,
            Spell.MagicDamageBonus,Spell.MagicPenetration,ULightningDamage::StaticClass(),DirectHit&&ColdSteelSkills::IsCriticalHit(*DirectHit));
        if(Applied)UCombatStatusFormula::GetOrAdd(Target)->AddStunWithExtension(bTrain?Spell.StunSeconds:0.f,Spell.StunExtensionSeconds);
        if(Applied)++Batch.Hits;
        return Applied;
    }
    if(Shooter && Shooter->HasAuthority() && Damage>0)
        if(auto* Pane=UWardBreakableGlass::IntactPane(Target))
        {Pane->BreakAt(Pane->GetComponentLocation(),Pane->GetComponentLocation()-Origin);return false;}
    auto* Combat=IsValid(Target)?Target->FindComponentByClass<UMonsterCombatComponent>():nullptr;
    if(!Shooter||!Shooter->IsPlayerControlled()||!Shooter->HasAuthority()||Target==Shooter||!Combat||Combat->IsDead()||RangedAttackQuery::IsFriendlyUnit(Shooter,Target))return false;
    const bool bTrainable=bTrain&&!Target->ActorHasTag(TEXT("Summoned"))&&!Target->ActorHasTag(TEXT("NoSkillTraining"));
    FFireballRewards Rewards;Rewards.Victim=Target;TGuardValue<FFireballRewards*> Scope(ActiveFireballRewards,&Rewards);
    bool Critical=false;
    float CritChance=Spell.CriticalChance;
    if(const auto* Electric=Shooter->FindComponentByClass<UFPSElectricMagicComponent>())
        CritChance=FMath::Clamp(CritChance+Electric->StormResonanceCritChanceBonus(),0.f,100.f);
    // Only a real beam trace against this target can grant a guaranteed weakpoint critical.
    const CombatFormulaRuntime::MagicHit Context{CritChance,Spell.CriticalDamageBonus,Spell.MagicPenetration,Spell.MagicDamageBonus,&Critical,DirectHit&&DirectHit->GetActor()==Target&&ColdSteelSkills::IsCriticalHit(*DirectHit)};
    TGuardValue<const CombatFormulaRuntime::MagicHit*> MagicScope(CombatFormulaRuntime::ActiveMagicHit,&Context);
    const FVector End=Target->GetActorLocation();
    FHitResult Hit(Target,Cast<UPrimitiveComponent>(Target->GetRootComponent()),End,(Origin-End).GetSafeNormal());
    if(DirectHit&&DirectHit->GetActor()==Target)Hit=*DirectHit;
    Hit.TraceStart=Origin;Hit.TraceEnd=End;
    StarMarrow::FHitRecovery CrystalRecovery(Shooter,Target,Spell.StarMarrow);
    FEclipseBowImpact EclipseImpact(EclipseShot, Target);
    auto Deal=[&](){return UGameplayStatics::ApplyPointDamage(Target,Damage,(End-Origin).GetSafeNormal(),Hit,Shooter->GetController(),Shooter,ULightningDamage::StaticClass());};
    const float Applied=BonusToughness>0.f?Combat->ApplyHitWithToughnessScale(1.f,Deal,-1.f,BonusToughness):Deal();
    EclipseImpact.Confirm(Applied);
    CrystalRecovery.Finish(Applied);
    Batch.KillRewards.Append(Rewards.Kills);
    if(Applied<=0)return false;
    const bool bKilled=!IsValid(Target)||Target->IsActorBeingDestroyed()||(IsValid(Combat)&&Combat->IsDead());
    if(bOutKill)*bOutKill=bKilled;
    ThunderHammerPommel::ConfirmElectricDamage(Shooter,Spell,Applied);
    // The bell extends an existing stun; overload splash receives only the bell,
    // not the direct lightning strike's native stun.
    if(!bKilled&&IsValid(Combat)&&(bTrain||Spell.StunExtensionSeconds>0))
        UCombatStatusFormula::GetOrAdd(Target)->AddStunWithExtension(bTrain?Spell.StunSeconds:0.f,Spell.StunExtensionSeconds);
    if(IsValid(Target)&&IsValid(Combat))
        ColdSteelSpellFeedback::NotifyHit(Shooter,Target,Applied,*Combat,Critical,true,EStaffSpellElement::Electric);
    if(bTrainable)
    {
        ++Batch.Hits;
        if(bKilled)++Batch.Kills;
        if(Critical){++Batch.CriticalHits;if(bKilled)++Batch.CriticalKills;}
    }
    return true;
}

void UColdSteelStatusModel::ApplyLightningReflux(float CooldownSeconds,float ManaAmount)
{
    if(CooldownSeconds<=0.f&&ManaAmount<=0.f)return;
    if(CooldownSeconds>0.f&&!HasNoAbilityCooldown())
    {
        SyncRuntime();auto P=Snapshot();
        const float BeforeCd=P.LightningCooldown;
        if(BeforeCd>0.f)
        {
            const float FloorCd=FMath::Min(BeforeCd,2.f);
            P.LightningCooldown=FMath::Max(FloorCd,BeforeCd-CooldownSeconds);
            if(P.LightningCooldown<BeforeCd)
            {
                ++CooldownReductionRevisions.FindOrAdd(TEXT("lightningStrike"));
                StageTraining(MoveTemp(P));
            }
        }
    }
    if(ManaAmount>0.f&&!HasInfiniteMana())
        if(auto* Pawn=RuntimePawn();Pawn&&Pawn->HasAuthority())
            RestoreMagicCrystalResources(Pawn,0.f,ManaAmount);
}

void UColdSteelStatusModel::FinishLightningCast(const FLightningRewards& Batch,bool bElementalArrow)
{
    SyncRuntime();auto P=Snapshot();const auto& T=LightningSkill.Lightning;
    if(!bElementalArrow&&Batch.RefluxCooldownRefund>0.f&&!HasNoAbilityCooldown())
    {
        const float BeforeCd=P.LightningCooldown;
        const float FloorCd=FMath::Min(BeforeCd,2.f);
        P.LightningCooldown=FMath::Max(FloorCd,P.LightningCooldown-Batch.RefluxCooldownRefund);
        if(P.LightningCooldown<BeforeCd)++CooldownReductionRevisions.FindOrAdd(TEXT("lightningStrike"));
    }
    if(bElementalArrow)StageElementalArrowTraining(P,Batch.Hits,Batch.Kills);
    ColdSteelSpellRewards::AccumulateHitKillTraining(P,LightningSkill,T,Batch.Hits,Batch.Kills,Batch.Hits>=2);
    ColdSteelSpellRewards::AccumulateCriticalTraining(P,CriticalStrikeSkill,Batch.CriticalHits,Batch.CriticalKills);
    ColdSteelSpellRewards::AccumulateKillExperience(P,Batch.KillRewards,*this);
    if(StageTraining(MoveTemp(P)))for(const auto& K:Batch.KillRewards)RewardedVictims.Add(K.Key);
    if(!bElementalArrow&&Batch.RefluxManaRefund>0.f&&!HasInfiniteMana())
        if(auto* Pawn=RuntimePawn();Pawn&&Pawn->HasAuthority())
            RestoreMagicCrystalResources(Pawn,0.f,Batch.RefluxManaRefund);
}
