#include "ColdSteelSpellRewards.h"
#include "ColdSteelSpellCrafting.h"
#include "ColdSteelSpellFeedback.h"
#include "../Monsters/UnknownSpellCombat.h"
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
#include "HolyLightDamage.h"
#include "HolyLightTargets.h"
#include "FPSHolyRenewalComponent.h"
#include "Components/PrimitiveComponent.h"
#include "Engine/GameInstance.h"
#include "Kismet/GameplayStatics.h"

FColdSteelSkillProgress UColdSteelStatusModel::HolyLightProgress() const
{return Current.Skills.FindRef(HolyLightSkill.Id);}

FHolyLightCast UColdSteelStatusModel::HolyLightStats(int32 AtLevel,bool bApplySpecs) const
{
    const int32 L=FMath::Clamp(AtLevel<0?HolyLightProgress().Level:AtLevel,1,HolyLightSkill.MaxLevel);
    const auto& T=HolyLightSkill.HolyLight;FHolyLightCast C;
    C.AmountBase=T.AmountBase+L*T.AmountPerLevel;
    C.MagicMultiplier=T.MagicBase+L*T.MagicPerLevel;
    C.IntelligenceMultiplier=T.IntelligenceBase+L*T.IntelligencePerLevel;
    C.WisdomMultiplier=T.WisdomBase+L*T.WisdomPerLevel;
    const double Matk=Derived(TEXT("matk")),Int=Attribute(TEXT("int")),Wis=Attribute(TEXT("wis"));
    const double Base=FMath::FloorToDouble(C.AmountBase+Matk*C.MagicMultiplier+Int*C.IntelligenceMultiplier+Wis*C.WisdomMultiplier);
    // Dedicated heal curve prevents endgame healing from overshooting player MaxHP by 7x+.
    const double HealBase=FMath::FloorToDouble(15.+4.*L+Matk*(.15+.04*L)+Int*(.35+.12*L)+Wis*(.55+.18*L));
    C.Cooldown=T.Cooldown-(L-1)/T.CooldownLevelStep*T.CooldownStepReduction;
    C.Range=T.Range*T.UnitsToCM;C.AimRadius=T.AimRadius*T.UnitsToCM;
    C.ZombieMultiplier=T.ZombieMultiplier;C.Duration=T.Duration;C.Fade=T.Fade;
    C.TopWidth=T.TopWidth*T.UnitsToCM;C.BottomWidth=T.BottomWidth*T.UnitsToCM;C.Height=T.Height*T.UnitsToCM;C.DissolveRatio=T.DissolveRatio;
    C.CriticalChance=Derived(TEXT("crit"));C.CriticalDamageBonus=CriticalStrikeEffect().CriticalDamageBonus;
    const auto Rune=ColdSteelMelee::EquippedModifiers(this);
    C.MagicDamageBonus=(1+SetEffect(TEXT("magicDamage")))*Rune.MagicDamage-1;
    double DamageFactor=1,HealFactor=1,CooldownReduction=0;
    float HealShieldBonus=0.f;
    const int32 Chain=ColdSteelSpellCrafting::ChainSpellStacks(RuntimePawn());
    if(const auto* Item=Equipped();Item&&ColdSteelInventory::Text(*Item,TEXT("weaponType"))==TEXT("staff"))
        if(auto* E=GetGameInstance()->GetSubsystem<UColdSteelEnhancementSystem>())
        {
            auto Craft=[&](const TCHAR* Key){return E->CraftEffect(*Item,Key);};
            ColdSteelSpellCrafting::ApplyCriticalStats(C,*E,*Item,Chain);
            CooldownReduction=Craft(TEXT("magicCooldownPercent"));C.Range*=1+Craft(TEXT("magicRangePercent"));C.AimRadius*=1+Craft(TEXT("magicRangePercent"));
            C.CastSpeed=FMath::Max(.1f,float(1+Craft(TEXT("castSpeedPercent"))));
            DamageFactor=(1+Craft(TEXT("magicDamagePercent"))+Craft(TEXT("lightDamagePercent")))*(1+Chain*Craft(TEXT("chainSpellDamagePercent")));
            ColdSteelSpellCrafting::ApplyChainAndCastHaste(C,*E,*Item);
            C.RenewalStacks=Craft(TEXT("holyLightHoTStacks"));C.RenewalSeconds=E->CraftEffect(*Item,TEXT("holyLightHoTSeconds"),3);
            C.HealHasteStacks=Craft(TEXT("lightHasteStacks"));C.HealHasteSeconds=E->CraftEffect(*Item,TEXT("lightHasteDuration"),5000)/1000;
            C.ZombieMultiplier*=1.f+float(FMath::Max(0.,Craft(TEXT("lightUndeadDamagePercent"))));
            HealShieldBonus=float(FMath::Max(0.,Craft(TEXT("magicHealShieldPercent"))));
            HealFactor+=HealShieldBonus+Craft(TEXT("lightHealPercent"));
        }
    C.Range*=float(MagicRangeMultiplier());
    C.ManaCost=SpellManaCost(TEXT("holyLight"),L);

    // ── 圣光 7 节点专精（skill-tree.json:specializations.holyLight，HolyLightSpec20261129）──
    if(bApplySpecs)
    {
        const auto* Spec=ColdSteelSkillTree::FindSpec(TEXT("holyLight"));
        auto NodeParam=[Spec](FName NodeId,const TCHAR* Key,float Default)
        {
            const auto* N=Spec?Spec->Find(NodeId):nullptr;
            return N?N->Param(Key,Default):Default;
        };

        // 1) 庇护路：慈光愈合 (radiantMend) + 净罪圣佑 (purifyAegis)
        const int32 MendRank=SpecRank(TEXT("holyLight"),TEXT("radiantMend"));
        if(MendRank>0)
        {
            HealFactor*=1.+double(SpecStat(TEXT("holyLight"),TEXT("healPercent")))/100.;
            const int32 AddStacks=FMath::RoundToInt(MendRank>=3
                ?NodeParam(TEXT("radiantMend"),TEXT("renewalStacksRank3"),4.f)
                :MendRank==2
                    ?NodeParam(TEXT("radiantMend"),TEXT("renewalStacksRank2"),3.f)
                    :NodeParam(TEXT("radiantMend"),TEXT("renewalStacksRank1"),2.f));
            C.RenewalStacks+=FMath::Max(0,AddStacks);
            C.RenewalSeconds=FMath::Max(C.RenewalSeconds,NodeParam(TEXT("radiantMend"),TEXT("renewalSeconds"),4.f));
        }
        const int32 PurifyRank=SpecRank(TEXT("holyLight"),TEXT("purifyAegis"));
        if(PurifyRank>0)
        {
            C.CleanseCount=FMath::Max(0,FMath::RoundToInt(PurifyRank>=2
                ?NodeParam(TEXT("purifyAegis"),TEXT("cleanseRank2"),4.f)
                :NodeParam(TEXT("purifyAegis"),TEXT("cleanseRank1"),2.f)));
            const float WardPct=PurifyRank>=2
                ?NodeParam(TEXT("purifyAegis"),TEXT("wardReductionRank2"),32.f)
                :NodeParam(TEXT("purifyAegis"),TEXT("wardReductionRank1"),20.f);
            C.WardReduction=FMath::Clamp(WardPct/100.f,0.f,.75f);
            C.WardSeconds=FMath::Max(.5f,PurifyRank>=2
                ?NodeParam(TEXT("purifyAegis"),TEXT("wardSecondsRank2"),6.f)
                :NodeParam(TEXT("purifyAegis"),TEXT("wardSecondsRank1"),4.5f));
            C.CleanseHealPercent=FMath::Max(0.f,(PurifyRank>=2
                ?NodeParam(TEXT("purifyAegis"),TEXT("cleanseHealPercentRank2"),10.f)
                :NodeParam(TEXT("purifyAegis"),TEXT("cleanseHealPercentRank1"),6.f))/100.f);
            C.CleanseHealMaxCount=FMath::Clamp(FMath::RoundToInt(NodeParam(TEXT("purifyAegis"),TEXT("cleanseHealMaxCount"),3.f)),1,10);
        }

        // 2) 惩戒路：炽烈圣裁 (searingRadiance) + 神罚烙印 (judgmentBrand)
        const int32 SmiteRank=SpecRank(TEXT("holyLight"),TEXT("searingRadiance"));
        if(SmiteRank>0)
        {
            DamageFactor*=1.+double(SpecStat(TEXT("holyLight"),TEXT("damagePercent")))/100.;
            C.ZombieMultiplier=SmiteRank>=3
                ?NodeParam(TEXT("searingRadiance"),TEXT("zombieMultiplierRank3"),3.f)
                :SmiteRank==2
                    ?NodeParam(TEXT("searingRadiance"),TEXT("zombieMultiplierRank2"),2.6f)
                    :NodeParam(TEXT("searingRadiance"),TEXT("zombieMultiplierRank1"),2.3f);
            C.SmiteToughness=SmiteRank>=3
                ?NodeParam(TEXT("searingRadiance"),TEXT("toughnessRank3"),280.f)
                :SmiteRank==2
                    ?NodeParam(TEXT("searingRadiance"),TEXT("toughnessRank2"),200.f)
                    :NodeParam(TEXT("searingRadiance"),TEXT("toughnessRank1"),120.f);
        }
        const int32 BrandRank=SpecRank(TEXT("holyLight"),TEXT("judgmentBrand"));
        if(BrandRank>0)
        {
            const float PenPct=BrandRank>=3?NodeParam(TEXT("judgmentBrand"),TEXT("ignoreResistRank3"),35.f)
                :BrandRank==2?NodeParam(TEXT("judgmentBrand"),TEXT("ignoreResistRank2"),25.f)
                :NodeParam(TEXT("judgmentBrand"),TEXT("ignoreResistRank1"),15.f);
            C.MagicPenetration=FMath::Clamp(C.MagicPenetration+PenPct/100.f,0.f,.95f);
            C.SplashRadiusCM=FMath::Max(0.f,NodeParam(TEXT("judgmentBrand"),TEXT("splashRadiusMeters"),3.5f)*100.f);
            const float SplashPct=BrandRank>=3?NodeParam(TEXT("judgmentBrand"),TEXT("splashDamageRank3"),70.f)
                :BrandRank==2?NodeParam(TEXT("judgmentBrand"),TEXT("splashDamageRank2"),55.f)
                :NodeParam(TEXT("judgmentBrand"),TEXT("splashDamageRank1"),40.f);
            C.SplashDamageRatio=FMath::Clamp(SplashPct/100.f,0.f,2.f);
            const float ShredPct=BrandRank>=3?NodeParam(TEXT("judgmentBrand"),TEXT("shredRank3"),30.f)
                :BrandRank==2?NodeParam(TEXT("judgmentBrand"),TEXT("shredRank2"),22.f)
                :NodeParam(TEXT("judgmentBrand"),TEXT("shredRank1"),15.f);
            C.MagicShredRatio=FMath::Clamp(ShredPct/100.f,0.f,.90f);
            C.MagicShredSeconds=FMath::Max(.5f,NodeParam(TEXT("judgmentBrand"),TEXT("shredSeconds"),5.f));
            C.WeaknessStacks=FMath::Clamp(FMath::RoundToInt(BrandRank>=3
                ?NodeParam(TEXT("judgmentBrand"),TEXT("weaknessStacksRank3"),3.f)
                :BrandRank==2
                    ?NodeParam(TEXT("judgmentBrand"),TEXT("weaknessStacksRank2"),2.f)
                    :NodeParam(TEXT("judgmentBrand"),TEXT("weaknessStacksRank1"),1.f)),0,5);
        }

        // 3) 恩典路：圣辉远照 (beaconReach) + 恩典涌流 (graceOverflow)
        const int32 ReachRank=SpecRank(TEXT("holyLight"),TEXT("beaconReach"));
        if(ReachRank>0)
        {
            C.Range+=SpecStat(TEXT("holyLight"),TEXT("rangeMeters"))*100.f;
            C.AimRadius+=float(ReachRank)*NodeParam(TEXT("beaconReach"),TEXT("aimRadiusMetersPerRank"),.8f)*100.f;
            const float CdPct=FMath::Clamp(float(ReachRank)*NodeParam(TEXT("beaconReach"),TEXT("cooldownReductionPercentPerRank"),4.f)/100.f,0.f,.35f);
            C.Cooldown=FMath::Max(2.f,C.Cooldown*(1.f-CdPct));
            C.CastSpeed*=1.f+float(ReachRank)*NodeParam(TEXT("beaconReach"),TEXT("castSpeedPercentPerRank"),10.f)/100.f;
        }
        const int32 GraceRank=SpecRank(TEXT("holyLight"),TEXT("graceOverflow"));
        if(GraceRank>0)
        {
            const float ManaRedPct=GraceRank>=2
                ?NodeParam(TEXT("graceOverflow"),TEXT("manaReductionRank2"),24.f)
                :NodeParam(TEXT("graceOverflow"),TEXT("manaReductionRank1"),12.f);
            ColdSteelSpellCrafting::ApplySpecManaDiscount(C.ManaCost,T.ManaCost,ManaRedPct/100.f);
            const int32 HasteAdd=FMath::RoundToInt(GraceRank>=2
                ?NodeParam(TEXT("graceOverflow"),TEXT("hasteStacksRank2"),2.f)
                :NodeParam(TEXT("graceOverflow"),TEXT("hasteStacksRank1"),1.f));
            C.CastHasteStacks+=FMath::Max(0,HasteAdd);
            C.CastHasteDuration=FMath::Max(C.CastHasteDuration,NodeParam(TEXT("graceOverflow"),TEXT("hasteSeconds"),5.f));
            C.EmergencyHpRatio=FMath::Clamp(NodeParam(TEXT("graceOverflow"),TEXT("emergencyHpPercent"),50.f)/100.f,.05f,.95f);
            C.RefluxCooldownRefund=GraceRank>=2
                ?NodeParam(TEXT("graceOverflow"),TEXT("cooldownRefundRank2"),2.f)
                :NodeParam(TEXT("graceOverflow"),TEXT("cooldownRefundRank1"),1.2f);
            C.RefluxManaRefund=GraceRank>=2
                ?NodeParam(TEXT("graceOverflow"),TEXT("manaRefundRank2"),10.f)
                :NodeParam(TEXT("graceOverflow"),TEXT("manaRefundRank1"),6.f);
        }

        // 4) 核心：光盾圣耀 (martyrAegisCore)
        if(SpecRank(TEXT("holyLight"),TEXT("martyrAegisCore"))>0)
        {
            C.bMartyrAegisCore=true;
            C.ShieldConvertRatio=FMath::Clamp(NodeParam(TEXT("martyrAegisCore"),TEXT("shieldConvertPercent"),60.f)/100.f,.1f,2.f);
            C.ShieldMaxHpRatio=FMath::Clamp(NodeParam(TEXT("martyrAegisCore"),TEXT("shieldMaxHpPercent"),35.f)/100.f*(1.f+HealShieldBonus),.05f,1.25f);
            C.ShieldDurationSeconds=FMath::Clamp(NodeParam(TEXT("martyrAegisCore"),TEXT("shieldDurationSeconds"),8.f),1.f,30.f);
            C.NovaRadiusCM=FMath::Clamp(NodeParam(TEXT("martyrAegisCore"),TEXT("novaRadiusMeters"),4.5f)*100.f,100.f,1200.f);
            C.NovaDamageRatio=FMath::Clamp(NodeParam(TEXT("martyrAegisCore"),TEXT("novaDamagePercent"),120.f)/100.f,.2f,3.f);
            C.NovaStunSeconds=FMath::Clamp(NodeParam(TEXT("martyrAegisCore"),TEXT("novaStunSeconds"),1.5f),0.f,5.f);
            C.NovaKnockbackCM=FMath::Clamp(NodeParam(TEXT("martyrAegisCore"),TEXT("novaKnockbackCM"),180.f),0.f,600.f);
            C.BlindRadiusCM=FMath::Clamp(NodeParam(TEXT("martyrAegisCore"),TEXT("blindRadiusMeters"),3.5f)*100.f,100.f,1000.f);
            C.BlindStunSeconds=FMath::Clamp(NodeParam(TEXT("martyrAegisCore"),TEXT("blindStunSeconds"),1.6f),0.f,5.f);
            C.BlindZombieBonusRatio=FMath::Clamp(NodeParam(TEXT("martyrAegisCore"),TEXT("blindZombieBonusPercent"),35.f)/100.f,0.f,2.f);
        }
    }

    // Light healing uses dedicated HealBase and never inherits damage-only, chain damage or critical modifiers.
    C.Healing=FMath::FloorToFloat(HealBase*HealFactor);
    C.Damage=FMath::FloorToFloat(Base*DamageFactor*MagicImplementMultiplier());
    ColdSteelSpellCrafting::ApplyCooldownMultipliers(C.Cooldown,CooldownReduction,SetEffect(TEXT("cooldown")),
        Rune.SkillCooldown*Rune.MagicCooldown);
    ApplySpellCastSpeed(C.CastSpeed);
    return C;
}

bool UColdSteelStatusModel::BeginHolyLightCast(const FHolyLightCast& Spell)
{
    if(HolyLightCooldown()>0){Message=TEXT("圣光尚未就绪");return false;}
    if(!CanSpendMana(Spell.ManaCost)){Message=TEXT("魔法不足");return false;}
    SyncRuntime();auto P=Snapshot();const float Paid=HasInfiniteMana()?0.f:Spell.ManaCost;if(Paid>0.f)P.Mana-=Paid;
    P.HolyLightCooldown=HasNoAbilityCooldown()?0.f:Spell.Cooldown;P.HolyLightCooldownDuration=P.HolyLightCooldown;
    const bool bOk=CommitState(P);
    if(bOk)ArmStaffCrownManaRefund(Paid);
    return bOk;
}

bool UColdSteelStatusModel::ApplyHolyLightHit(APawn* Shooter,AActor* Target,const FVector& Origin,const FHolyLightCast& Spell,float Damage,FHolyLightRewards& Batch,bool bTrain,float BonusToughness,bool* bOutKill)
{
    if(bOutKill)*bOutKill=false;
    if(UnknownSpell::IsCaster(Shooter))
    {
        const bool Applied=UnknownSpell::Hit(Shooter,Target,Damage,Spell.CriticalChance,Spell.CriticalDamageBonus,
            Spell.MagicDamageBonus,Spell.MagicPenetration,UHolyLightDamage::StaticClass());
        
        if(Applied)++Batch.Hits;
        return Applied;
    }
    if(Shooter && Shooter->HasAuthority() && Damage>0)
        if(auto* Pane=UWardBreakableGlass::IntactPane(Target))
        {Pane->BreakAt(Pane->GetComponentLocation(),Pane->GetComponentLocation()-Origin);return false;}
    auto* Combat=IsValid(Target)?Target->FindComponentByClass<UMonsterCombatComponent>():nullptr;
    if(!Shooter||!Shooter->IsPlayerControlled()||!Shooter->HasAuthority()||Target==Shooter||!Combat||Combat->IsDead()||HolyLightTargets::IsFriendly(Target)||!HolyLightTargets::IsZombie(Target))return false;
    FFireballRewards Rewards;Rewards.Victim=Target;TGuardValue<FFireballRewards*> Scope(ActiveFireballRewards,&Rewards);
    bool Critical=false;
    // A locked spell has no aimed bone contact; it can randomly crit but cannot invent a headshot.
    const CombatFormulaRuntime::MagicHit Context{Spell.CriticalChance,Spell.CriticalDamageBonus,Spell.MagicPenetration,Spell.MagicDamageBonus,&Critical,false};
    TGuardValue<const CombatFormulaRuntime::MagicHit*> MagicScope(CombatFormulaRuntime::ActiveMagicHit,&Context);
    const FVector End=Target->GetActorLocation();
    FHitResult Hit(Target,Cast<UPrimitiveComponent>(Target->GetRootComponent()),End,(Origin-End).GetSafeNormal());
    Hit.TraceStart=Origin;Hit.TraceEnd=End;
    StarMarrow::FHitRecovery CrystalRecovery(Shooter,Target,Spell.StarMarrow);
    const float ZombieMul=HolyLightTargets::IsZombie(Target)?(Spell.ZombieMultiplier*(Spell.bMartyrAegisCore?(1.f+Spell.BlindZombieBonusRatio):1.f)):1.f;
    auto Deal=[&](){return UGameplayStatics::ApplyPointDamage(Target,FMath::FloorToFloat(Damage*ZombieMul),(End-Origin).GetSafeNormal(),Hit,Shooter->GetController(),Shooter,UHolyLightDamage::StaticClass());};
    const float Applied=BonusToughness>0.f?Combat->ApplyHitWithToughnessScale(1.f,Deal,-1.f,BonusToughness):Deal();
    CrystalRecovery.Finish(Applied);
    Batch.KillRewards.Append(Rewards.Kills);
    if(Applied<=0)return false;
    if(bOutKill)*bOutKill=Combat->IsDead();
    ColdSteelSpellFeedback::NotifyHit(Shooter,Target,Applied,*Combat,Critical,true,EStaffSpellElement::Light);
    if(bTrain&&!Target->ActorHasTag(TEXT("Summoned"))&&!Target->ActorHasTag(TEXT("NoSkillTraining")))
    {
        ColdSteelSpellRewards::RecordTrainingHit(Batch,*Combat,Critical);
    }
    return true;
}

void UColdSteelStatusModel::FinishHolyLightCast(const FHolyLightRewards& Batch)
{
    if(Batch.Hits<=0&&Batch.Kills<=0&&Batch.KillRewards.IsEmpty()&&Batch.RefluxCooldownRefund<=0.f&&Batch.RefluxManaRefund<=0.f)return;
    SyncRuntime();auto P=Snapshot();const auto& T=HolyLightSkill.HolyLight;
    if(Batch.RefluxCooldownRefund>0.f&&!HasNoAbilityCooldown()&&P.HolyLightCooldown>0.f)
    {
        const float BeforeCd=P.HolyLightCooldown;
        const float FloorCd=FMath::Min(BeforeCd,1.5f);
        P.HolyLightCooldown=FMath::Max(FloorCd,P.HolyLightCooldown-Batch.RefluxCooldownRefund);
        if(P.HolyLightCooldown<BeforeCd)++CooldownReductionRevisions.FindOrAdd(TEXT("holyLight"));
    }
    if(Batch.Hits>0||Batch.Kills>0)
    {
        ColdSteelSkills::AddExperience(P,HolyLightSkill,Batch.Hits*T.HitExperience+Batch.Kills*T.KillExperience);
        ColdSteelSpellRewards::AccumulateCriticalTraining(P,CriticalStrikeSkill,Batch.CriticalHits,Batch.CriticalKills);
    }
    ColdSteelSpellRewards::AccumulateKillExperience(P,Batch.KillRewards,*this);
    if(StageTraining(MoveTemp(P)))for(const auto& K:Batch.KillRewards)RewardedVictims.Add(K.Key);
    if(Batch.RefluxManaRefund>0.f&&!HasInfiniteMana())
        if(auto* Pawn=RuntimePawn();Pawn&&Pawn->HasAuthority())
            RestoreMagicCrystalResources(Pawn,0.f,Batch.RefluxManaRefund);
}

bool UColdSteelStatusModel::ApplyHolyLightHealing(AActor* Target,const FHolyLightCast& Spell,FHolyLightRewards& Batch,APawn* Caster)
{
    if(!HolyLightTargets::IsFriendly(Target)||!HolyLightTargets::IsAlive(Target))return false;
    const float MaxHp=HolyLightTargets::MaximumHealth(Target);
    const float BeforeHp=HolyLightTargets::CurrentHealth(Target);
    auto* Status=UCombatStatusFormula::GetOrAdd(Target);
    int32 Cleansed=0;
    if(Status&&Spell.CleanseCount>0)Cleansed=Status->CleanseDebuffs(Spell.CleanseCount);
    const float CleanseBonusHeal=(Cleansed>0&&Spell.CleanseHealPercent>0.f&&MaxHp>0.f)
        ?FMath::FloorToFloat(MaxHp*Spell.CleanseHealPercent*float(FMath::Min(Cleansed,Spell.CleanseHealMaxCount))):0.f;
    const float TotalHeal=Spell.Healing+CleanseBonusHeal;
    const float ActualHealed=HolyLightTargets::Heal(Target,TotalHeal);
    if(Spell.RenewalStacks>0)UFPSHolyRenewalComponent::Apply(Target,Spell.RenewalStacks,Spell.RenewalSeconds);
    if(Status)
    {
        if(Spell.WardReduction>0.f&&Spell.WardSeconds>0.f)
            Status->AddHolyWard(FMath::Clamp(1.f-Spell.WardReduction,.05f,1.f),Spell.WardSeconds);
        if(Spell.HealHasteStacks>0)Status->AddHaste(Spell.HealHasteStacks,Spell.HealHasteSeconds);
        // Core: Martyr Aegis — convert 100% overheal into an 8 s golden shield (cap 35% MaxHP) that detonates a 4.5 m Radiant Nova on break/expiry.
        if(Spell.bMartyrAegisCore&&MaxHp>0.f)
        {
            const float Overflow=FMath::Max(0.f,TotalHeal-ActualHealed)*Spell.ShieldConvertRatio;
            const float MaxShield=FMath::FloorToFloat(MaxHp*Spell.ShieldMaxHpRatio);
            if(Overflow>=1.f&&MaxShield>=1.f)
            {
                const float NovaDmg=FMath::FloorToFloat(Spell.Damage*Spell.NovaDamageRatio);
                Status->AddHolyAegis(Caster?Caster:RuntimePawn(),Overflow,MaxShield,Spell.ShieldDurationSeconds,
                    Spell.NovaRadiusCM,NovaDmg,Spell.ZombieMultiplier*(1.f+Spell.BlindZombieBonusRatio),
                    Spell.NovaStunSeconds,Spell.NovaKnockbackCM,Spell.SmiteToughness,
                    Spell.MagicPenetration,Spell.CriticalChance,Spell.CriticalDamageBonus,Spell.MagicDamageBonus);
            }
        }
    }
    // Grace Overflow emergency rescue (<50% HP before heal) reflux
    if(Spell.EmergencyHpRatio>0.f&&MaxHp>0.f&&(BeforeHp/MaxHp)<Spell.EmergencyHpRatio)
    {
        Batch.RefluxCooldownRefund=FMath::Max(Batch.RefluxCooldownRefund,Spell.RefluxCooldownRefund);
        Batch.RefluxManaRefund=FMath::Max(Batch.RefluxManaRefund,Spell.RefluxManaRefund);
    }
    ColdSteelSpellCrafting::TryTriggerCrownManaRefund(Caster?Caster:RuntimePawn());
    ColdSteelStaffPendant::OnAllyHealed(Caster?Caster:RuntimePawn(),Target);
    // A valid friendly target trains once, including a full-health self cast, as in the source.
    if(!Target->ActorHasTag(TEXT("NoSkillTraining")))++Batch.Hits;
    return true;
}
