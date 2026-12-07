#include "../UI/ColdSteelStatusModel.h"
#include "../UI/ColdSteelEnhancementSystem.h"
#include "../UI/ColdSteelItemReadCache.h"
#include "../Combat/CombatFormulaRuntime.h"
#include "../Combat/CombatStatusFormula.h"
#include "../Combat/RangedAttackQuery.h"
#include "../Weapons/MeleeWeaponStats.h"
#include "../Weapons/StarMarrowSpell.h"
#include "../Production/ThunderHammerCall.h"
#include "../Production/ThunderHammerPommel.h"
#include "../Production/ThunderHammerRunes.h"
#include "../Production/ThunderHammerTuning.h"
#include "../Monsters/MonsterCombatComponent.h"
#include "../FPSGAMECharacter.h"
#include "../Multiplayer/ColdSteelPlayerState.h"
#include "ColdSteelSkillRules.h"
#include "ColdSteelSkillTree.h"
#include "ColdSteelSpellCrafting.h"
#include "ColdSteelSpellFeedback.h"
#include "ColdSteelSpellRewards.h"
#include "FPSElectricMagicComponent.h"
#include "FPSLightningHasteComponent.h"
#include "HolyLightTargets.h"
#include "ThunderJudgmentDamage.h"
#include "Engine/GameInstance.h"
#include "Kismet/GameplayStatics.h"

FColdSteelSkillProgress UColdSteelStatusModel::ThunderJudgmentProgress() const
{return Current.Skills.FindRef(TEXT("thunderJudgment"));}
float UColdSteelStatusModel::ThunderJudgmentCooldown() const
{return HasNoAbilityCooldown()?0.f:Current.ThunderJudgmentCooldown;}
float UColdSteelStatusModel::ThunderJudgmentCooldownDuration() const
{return Current.ThunderJudgmentCooldownDuration;}

bool UColdSteelStatusModel::HasEquippedThunderHammer() const
{
    if(const auto* Tool=ActiveProductionTool();Tool&&Tool->Definition==ThunderHammer::Definition)return true;
    if(const auto* Item=Equipped();Item&&Item->Definition==ThunderHammer::Definition)return true;
    return false;
}

bool UColdSteelStatusModel::HasThunderJudgmentWeapon() const
{
    const auto& T=ThunderJudgmentSkill.ThunderJudgment;
    if(!T.bRequiresStaff)return true;
    return HasEquippedStaff()||(T.bAllowsThunderHammer&&HasEquippedThunderHammer());
}

FThunderJudgmentCast UColdSteelStatusModel::ThunderJudgmentStats(int32 AtLevel,bool bApplySpecs) const
{
    const auto& D=ThunderJudgmentSkill;
    const auto& T=D.ThunderJudgment;
    const int32 L=FMath::Clamp(AtLevel<0?ThunderJudgmentProgress().Level:AtLevel,1,D.MaxLevel);
    const float Growth=float(L-1)/FMath::Max(1,D.MaxLevel-1);
    const int32 K=L-1;
    const float MAtk=Derived(TEXT("matk"));

    FThunderJudgmentCast C;
    C.BarrageDamage=FMath::FloorToFloat(T.BarrageDamageBase+K*T.BarrageDamagePerLevel+MAtk*(T.BarrageMagicBase+K*T.BarrageMagicPerLevel));
    C.VerdictDamage=FMath::FloorToFloat(T.VerdictDamageBase+K*T.VerdictDamagePerLevel+MAtk*(T.VerdictMagicBase+K*T.VerdictMagicPerLevel));
    // Share Lightning's overload damage formula (without independent INT bonus or with standard overload tuning).
    const auto& LT=LightningSkill.Lightning;
    C.OverloadDamage=FMath::FloorToFloat(float(LT.OverloadBase)+MAtk*float(LT.OverloadMagic)+float(Attribute(TEXT("int")))*float(LT.OverloadIntelligence));
    C.Radius=FMath::Lerp(T.RadiusBaseCM,T.RadiusMaxCM,Growth);
    C.InnerRadius=FMath::Min(T.InnerRadiusCM,C.Radius);
    C.OuterDamageRatio=T.OuterDamageRatio;
    C.Range=T.RangeCM;
    C.BarrageSplashRadius=T.BarrageSplashRadiusCM;
    C.Cooldown=T.Cooldown-FMath::FloorToFloat(Growth*T.CooldownReduction);
    C.WarningSeconds=T.WarningSeconds;
    C.WaveIntervalSeconds=T.WaveIntervalSeconds;
    C.CollapseSeconds=T.CollapseSeconds;
    C.WaveCount=T.WaveCount;
    C.BoltsPerWave=FMath::Clamp(T.BoltsBase+(K/9),T.BoltsBase,T.BoltsMax);
    C.WebSlowSeconds=T.WebSlowSeconds;
    C.WebSlowPercent=T.WebSlowPercent;
    C.WebToughness=T.WebToughness;
    C.WebElectrifyStacks=T.WebElectrifyStacks;
    C.BarrageElectrifyStacks=T.BarrageElectrifyStacks;
    C.ElectrifyDuration=T.ElectrifySeconds;
    C.ElectricBonusPerStack=LT.ElectricBonusPerStack;
    C.OverloadStacks=LT.OverloadStacks;
    C.OverloadStun=LT.OverloadStun;
    C.OverloadRange=LT.OverloadRange*LT.UnitsToCM;
    C.VerdictToughness=T.VerdictToughness;
    C.VerdictStunSeconds=T.VerdictStunSeconds;
    C.DetonationBonusPerStack=T.DetonationBonusPerStack;
    C.DetonationMaxStacks=T.DetonationMaxStacks;
    C.DetonationOverloadThreshold=T.DetonationOverloadThreshold;
    C.bRequiresStaff=T.bRequiresStaff;
    C.bAllowsThunderHammer=T.bAllowsThunderHammer;

    // Copy GuanLei & JiLei tuning defaults
    C.GuanLeiSnapRadius=T.GuanLeiSnapRadiusCM;
    C.GuanLeiRadiusBonus=T.GuanLeiRadiusBonus;
    C.GuanLeiBarrageBonus=T.GuanLeiBarrageBonus;
    C.GuanLeiShockwaveRadius=T.GuanLeiShockwaveRadiusCM;
    C.GuanLeiShockwaveMultiplier=T.GuanLeiShockwaveMultiplier;
    C.GuanLeiShockwaveToughness=T.GuanLeiShockwaveToughness;
    C.GuanLeiEmpowerSeconds=T.GuanLeiEmpowerSeconds;
    C.GuanLeiRecallMultiplier=T.GuanLeiRecallMultiplier;
    C.GuanLeiRecallElectrifyStacks=T.GuanLeiRecallElectrifyStacks;
    C.GuanLeiFreeHeavySeconds=T.GuanLeiFreeHeavySeconds;
    C.JiLeiResonanceSeconds=T.JiLeiResonanceSeconds;
    C.JiLeiChargeSpeedBonus=T.JiLeiChargeSpeedBonus;
    C.JiLeiCallRadiusCM=T.JiLeiCallRadiusCM;

    C.CriticalChance=Derived(TEXT("crit"));
    C.CriticalDamageBonus=CriticalStrikeEffect().CriticalDamageBonus;
    const auto Rune=ColdSteelMelee::EquippedModifiers(this);
    C.MagicDamageBonus=(1.f+SetEffect(TEXT("magicDamage")))*Rune.MagicDamage-1.f;
    const int32 Chain=ColdSteelSpellCrafting::ChainSpellStacks(RuntimePawn());
    float DamageFactor=MagicImplementMultiplier(),CooldownReduction=0.f;

    // Staff crafting bonuses
    if(const auto* Item=Equipped();Item&&ColdSteelInventory::Text(*Item,TEXT("weaponType"))==TEXT("staff"))
        if(auto* E=GetGameInstance()->GetSubsystem<UColdSteelEnhancementSystem>())
        {
            auto Craft=[&](const TCHAR* Key){return E->CraftEffect(*Item,Key);};
            ColdSteelSpellCrafting::ApplyCriticalStats(C,*E,*Item,Chain);
            CooldownReduction=Craft(TEXT("magicCooldownPercent"))+Craft(TEXT("electricCooldownPercent"));
            C.Range*=1.f+float(Craft(TEXT("magicRangePercent")));
            C.CastSpeed=FMath::Max(.1f,float(1.+Craft(TEXT("castSpeedPercent"))+Craft(TEXT("electricCastSpeedPercent"))));
            C.StunExtensionSeconds=float(Craft(TEXT("electricStunExtendMs"))/1000.);
            float ElecFactor=1.f+float(Craft(TEXT("magicDamagePercent")));
            if(ColdSteelSpellCrafting::HasStaffSpecialty(*Item,TEXT("electric")))
                ElecFactor+=float(Craft(TEXT("electricDamagePercent")));
            DamageFactor*=ElecFactor*(1.f+Chain*float(Craft(TEXT("chainSpellDamagePercent"))));
            ColdSteelSpellCrafting::ApplyChainAndCastHaste(C,*E,*Item);
        }

    // Thunder God Hammer base & JiLei legendary synergies
    const FColdSteelItem* HammerItem=nullptr;
    if(const auto* Tool=ActiveProductionTool();Tool&&Tool->Definition==ThunderHammer::Definition)HammerItem=Tool;
    else if(const auto* Eq=Equipped();Eq&&Eq->Definition==ThunderHammer::Definition)HammerItem=Eq;

    if(HammerItem)
    {
        C.bHammerEquipped=true;
        C.VerdictToughness+=T.HammerVerdictToughnessBonus;
        FLightningCast TempHammer;
        TempHammer.OverloadStun=C.OverloadStun;
        ThunderHammerRunes::Configure(TempHammer,HammerItem);
        C.RuneElectrifyChance=TempHammer.RuneElectrifyChance;
        C.OverloadRetainedStacks=TempHammer.OverloadRetainedStacks;
        C.bEchoRune=TempHammer.bEchoRune;
        C.OverloadStun=TempHammer.OverloadStun;
        C.bLeiXiPommel=TempHammer.bLeiXiPommel;
        const auto Data=ColdSteelItemData::Read(HammerItem->Data);
        const TSharedPtr<FJsonObject>* Parts=nullptr;
        FString HammerRune;
        if(Data&&Data->TryGetObjectField(TEXT("gunsmith_parts"),Parts)&&(*Parts)->TryGetStringField(TEXT("rune"),HammerRune))
            if(HammerRune==TEXT("conduction_rune"))C.bHammerConductionRune=true;

        if(ThunderHammerCall::Installed(*HammerItem))
        {
            C.bJiLeiSynergy=true;
            C.WarningSeconds*=FMath::Max(.25f,1.f-T.JiLeiWarningReduction);
            C.WaveCount=FMath::Max(C.WaveCount,T.JiLeiWaveCount);
            C.WaveIntervalSeconds=FMath::Min(C.WaveIntervalSeconds,T.JiLeiWaveIntervalSeconds);
        }
    }

    // Cross-skill storm synergies (lightningHaste & stormDomain)
    if(const auto* Pawn=RuntimePawn())
    {
        if(const auto* Haste=Pawn->FindComponentByClass<UFPSLightningHasteComponent>();Haste&&Haste->Remaining()>0.f)
        {
            C.bHasteSynergy=true;
            C.WarningSeconds*=FMath::Max(.25f,1.f-T.HasteWarningReduction);
            C.WaveIntervalSeconds=FMath::Min(C.WaveIntervalSeconds,T.HasteWaveIntervalSeconds);
        }
        if(const auto* Electric=Pawn->FindComponentByClass<UFPSElectricMagicComponent>();Electric&&Electric->DomainRemaining()>0.f)
        {
            C.bStormDomainSynergy=true;
            C.BoltsPerWave+=T.StormDomainExtraBolts;
            C.Radius*=1.f+T.StormDomainRadiusBonus;
        }
    }

    C.Range*=float(MagicRangeMultiplier());
    C.BarrageDamage=FMath::FloorToFloat(C.BarrageDamage*DamageFactor);
    C.VerdictDamage=FMath::FloorToFloat(C.VerdictDamage*DamageFactor);
    C.ManaCost=SpellManaCost(TEXT("thunderJudgment"),L);
    if(C.bJiLeiSynergy)C.ManaCost=FMath::Max(1.f,FMath::FloorToFloat(C.ManaCost*(1.f-T.JiLeiManaReduction)));
    C.VerdictCriticalChance=C.CriticalChance+(C.bHasteSynergy?T.HasteVerdictCritBonus:0.f);

    // ── 天罚神雷 7 节点专精（skill-tree.json:specializations.thunderJudgment，ThunderJudgment20261129）──
    if(bApplySpecs)
    {
        const auto* Spec=ColdSteelSkillTree::FindSpec(TEXT("thunderJudgment"));
        auto NodeParam=[Spec](FName NodeId,const TCHAR* Key,float Default)
        {
            const auto* N=Spec?Spec->Find(NodeId):nullptr;
            return N?N->Param(Key,Default):Default;
        };

        // 1) 雷狱路：天网雷牢 (skyWeb) + 万雷齐鸣 (stormBarrage)
        const int32 WebRank=SpecRank(TEXT("thunderJudgment"),TEXT("skyWeb"));
        if(WebRank>0)
        {
            const float RadiusScale=1.f+SpecStat(TEXT("thunderJudgment"),TEXT("radiusPercent"))/100.f;
            C.Radius*=RadiusScale;
            C.Range+=float(WebRank)*NodeParam(TEXT("skyWeb"),TEXT("rangeMetersPerRank"),3.5f)*100.f;
        }
        const int32 BarrageRank=SpecRank(TEXT("thunderJudgment"),TEXT("stormBarrage"));
        if(BarrageRank>0)
        {
            C.BoltsPerWave+=FMath::RoundToInt(SpecStat(TEXT("thunderJudgment"),TEXT("barrageBolts")));
            C.BarrageToughness=BarrageRank>=2
                ?NodeParam(TEXT("stormBarrage"),TEXT("toughnessRank2"),110.f)
                :NodeParam(TEXT("stormBarrage"),TEXT("toughnessRank1"),60.f);
        }

        // 2) 裁决路：感电总爆 (conduitDetonation) + 裂魔神裁 (divineSunder)
        const int32 DetRank=SpecRank(TEXT("thunderJudgment"),TEXT("conduitDetonation"));
        if(DetRank>0)
        {
            C.DetonationBonusPerStack+=SpecStat(TEXT("thunderJudgment"),TEXT("detonationBonusPercent"))/100.f;
            if(DetRank>=2)
                C.DetonationOverloadThreshold=FMath::Min(C.DetonationOverloadThreshold,
                    FMath::Max(1,FMath::RoundToInt(NodeParam(TEXT("conduitDetonation"),TEXT("overloadThresholdRank2"),2.f))));
        }
        const int32 SunderRank=SpecRank(TEXT("thunderJudgment"),TEXT("divineSunder"));
        if(SunderRank>0)
        {
            const float PenPct=SunderRank>=3?NodeParam(TEXT("divineSunder"),TEXT("ignoreResistRank3"),50.f)
                :SunderRank==2?NodeParam(TEXT("divineSunder"),TEXT("ignoreResistRank2"),35.f)
                :NodeParam(TEXT("divineSunder"),TEXT("ignoreResistRank1"),20.f);
            const float ShredPct=SunderRank>=3?NodeParam(TEXT("divineSunder"),TEXT("shredRank3"),38.f)
                :SunderRank==2?NodeParam(TEXT("divineSunder"),TEXT("shredRank2"),28.f)
                :NodeParam(TEXT("divineSunder"),TEXT("shredRank1"),18.f);
            C.VerdictMagicPenetration=FMath::Clamp(PenPct/100.f,0.f,.90f);
            C.VerdictShredRatio=FMath::Clamp(ShredPct/100.f,0.f,.90f);
            C.VerdictShredSeconds=FMath::Max(.5f,NodeParam(TEXT("divineSunder"),TEXT("shredSeconds"),5.f));
        }

        // 3) 天威路：瞬凝雷护 (swiftTempest) + 劫雷回涌 (stormReflux)
        const int32 SwiftRank=SpecRank(TEXT("thunderJudgment"),TEXT("swiftTempest"));
        if(SwiftRank>0)
        {
            const float WarnMul=FMath::Max(.35f,1.f-float(SwiftRank)*NodeParam(TEXT("swiftTempest"),TEXT("warningReductionPerRank"),12.f)/100.f);
            C.WarningSeconds=FMath::Max(.22f,C.WarningSeconds*WarnMul);
            const float ManaCut=FMath::Clamp(float(SwiftRank)*NodeParam(TEXT("swiftTempest"),TEXT("manaReductionPerRank"),8.f)/100.f,0.f,.75f);
            ColdSteelSpellCrafting::ApplySpecManaDiscount(C.ManaCost,T.ManaBase+float(K)*T.ManaPerLevel,ManaCut);
            C.WardSeconds=FMath::Max(.5f,NodeParam(TEXT("swiftTempest"),TEXT("wardSeconds"),3.8f));
            const float WardPct=SwiftRank>=3?NodeParam(TEXT("swiftTempest"),TEXT("wardReductionRank3"),26.f)
                :SwiftRank==2?NodeParam(TEXT("swiftTempest"),TEXT("wardReductionRank2"),18.f)
                :NodeParam(TEXT("swiftTempest"),TEXT("wardReductionRank1"),10.f);
            C.WardReduction=FMath::Clamp(WardPct/100.f,0.f,.75f);
        }
        const int32 RefluxRank=SpecRank(TEXT("thunderJudgment"),TEXT("stormReflux"));
        if(RefluxRank>0)
        {
            C.RefluxCooldownRefund=RefluxRank>=2
                ?NodeParam(TEXT("stormReflux"),TEXT("cooldownRefundRank2"),2.5f)
                :NodeParam(TEXT("stormReflux"),TEXT("cooldownRefundRank1"),1.5f);
            C.RefluxManaRefund=RefluxRank>=2
                ?NodeParam(TEXT("stormReflux"),TEXT("manaRefundRank2"),16.f)
                :NodeParam(TEXT("stormReflux"),TEXT("manaRefundRank1"),10.f);
            C.RefluxMaxTriggers=FMath::Clamp(FMath::RoundToInt(NodeParam(TEXT("stormReflux"),TEXT("maxTriggersPerCast"),6.f)),0,16);
        }

        // 4) 核心：永劫磁核 (eternalCore)
        if(SpecRank(TEXT("thunderJudgment"),TEXT("eternalCore"))>0)
        {
            C.bEternalCore=true;
            C.CoreDuration=FMath::Clamp(NodeParam(TEXT("eternalCore"),TEXT("durationSeconds"),3.f),1.f,8.f);
            C.CoreTickSeconds=FMath::Clamp(NodeParam(TEXT("eternalCore"),TEXT("tickSeconds"),.6f),.25f,2.f);
            C.CorePullCM=FMath::Clamp(NodeParam(TEXT("eternalCore"),TEXT("pullCM"),45.f),0.f,200.f);
            C.CoreMaxArcTargets=FMath::Clamp(FMath::RoundToInt(NodeParam(TEXT("eternalCore"),TEXT("maxArcTargets"),3.f)),1,8);
            C.CoreArcBarrageRatio=FMath::Clamp(NodeParam(TEXT("eternalCore"),TEXT("arcBarragePercent"),35.f)/100.f,.05f,2.f);
            C.CoreArcElectrifyStacks=FMath::Clamp(FMath::RoundToInt(NodeParam(TEXT("eternalCore"),TEXT("arcElectrifyStacks"),1.f)),0,5);
            C.CoreCollapseVerdictRatio=FMath::Clamp(NodeParam(TEXT("eternalCore"),TEXT("collapseVerdictPercent"),65.f)/100.f,.1f,2.f);
            C.CoreCollapseToughness=FMath::Max(0.f,NodeParam(TEXT("eternalCore"),TEXT("collapseToughness"),200.f));
        }
    }

    C.InnerRadius=FThunderJudgmentCast::ComputeScaledInnerRadius(C.Radius,T.InnerRadiusCM,T.RadiusBaseCM);
    C.WarningSeconds=FMath::Max(.22f,C.WarningSeconds);
    ColdSteelSpellCrafting::ApplyCooldownMultipliers(C.Cooldown,CooldownReduction,SetEffect(TEXT("cooldown")),
        Rune.SkillCooldown*Rune.MagicCooldown);
    ApplySpellCastSpeed(C.CastSpeed);
    return C;
}

bool UColdSteelStatusModel::BeginThunderJudgmentCast(const FThunderJudgmentCast& Spell)
{
    if(Current.bThunderJudgmentReserved||ThunderJudgmentCooldown()>0.f||!CanSpendMana(Spell.ManaCost)||!HasThunderJudgmentWeapon())return false;
    SyncRuntime();
    auto P=Snapshot();
    const float Before=P.Mana;
    if(!HasInfiniteMana())P.Mana-=Spell.ManaCost;
    const float Paid=Before-P.Mana;
    P.bThunderJudgmentReserved=true;
    P.ThunderJudgmentReservedMana=Paid;
    P.ThunderJudgmentCooldown=P.ThunderJudgmentCooldownDuration=HasNoAbilityCooldown()?0.f:Spell.Cooldown;
    const bool bOk=CommitState(MoveTemp(P));
    if(bOk)ArmStaffCrownManaRefund(Paid);
    return bOk;
}

bool UColdSteelStatusModel::CommitThunderJudgmentRelease()
{
    if(!Current.bThunderJudgmentReserved)return false;
    SyncRuntime();
    auto P=Snapshot();
    P.bThunderJudgmentReserved=false;
    P.ThunderJudgmentReservedMana=0.f;
    const bool Released=CommitState(MoveTemp(P));
    if(Released)NotifyMagicReleased();
    return Released;
}

bool UColdSteelStatusModel::ApplyThunderJudgmentHit(APawn* Shooter,AActor* Target,const FVector& Origin,const FThunderJudgmentCast& Spell,
    float RawDamage,float ToughnessDamage,float CritChance,float MagicPen,FThunderJudgmentRewards& Batch,bool bTrain,bool* bOutKill)
{
    if(bOutKill)*bOutKill=false;
    auto* Combat=IsValid(Target)?Target->FindComponentByClass<UMonsterCombatComponent>():nullptr;
    if(!Shooter||!Shooter->IsPlayerControlled()||!Shooter->HasAuthority()||Target==Shooter||!Combat||Combat->IsDead()||
        HolyLightTargets::IsFriendly(Target)||RangedAttackQuery::IsFriendlyUnit(Shooter,Target))return false;
    if(RawDamage<=0.f)return false;

    TGuardValue<FTrainingHit*> TrainingScope(ActiveTrainingHit,nullptr);
    FFireballRewards KillCatch;
    KillCatch.Victim=Target;
    TGuardValue<FFireballRewards*> RewardScope(ActiveFireballRewards,&KillCatch);
    bool Critical=false;
    float EffectiveCrit=CritChance;
    if(const auto* Electric=Shooter->FindComponentByClass<UFPSElectricMagicComponent>())
        EffectiveCrit=FMath::Clamp(EffectiveCrit+Electric->StormResonanceCritChanceBonus(),0.f,100.f);
    const CombatFormulaRuntime::MagicHit Context{EffectiveCrit,Spell.CriticalDamageBonus,MagicPen,Spell.MagicDamageBonus,&Critical,false};
    TGuardValue<const CombatFormulaRuntime::MagicHit*> MagicScope(CombatFormulaRuntime::ActiveMagicHit,&Context);

    StarMarrow::FHitRecovery CrystalRecovery(Shooter,Target,Spell.StarMarrow);
    auto Deal=[&](){return UGameplayStatics::ApplyDamage(Target,RawDamage,Shooter->GetController(),Shooter,UThunderJudgmentDamage::StaticClass());};
    const float Applied=ToughnessDamage>0.f?Combat->ApplyHitWithToughnessScale(1.f,Deal,-1.f,ToughnessDamage):Deal();
    CrystalRecovery.Finish(Applied);
    Batch.KillRewards.Append(KillCatch.Kills);
    if(Applied<=0.f)return false;

    if(bOutKill)*bOutKill=Combat->IsDead();
    if(Spell.bLeiXiPommel)
    {
        FLightningCast PommelCarrier;
        PommelCarrier.bLeiXiPommel=true;
        ThunderHammerPommel::ConfirmElectricDamage(Shooter,PommelCarrier,Applied);
    }
    ColdSteelSpellFeedback::NotifyHit(Shooter,Target,Applied,*Combat,Critical,true,EStaffSpellElement::Electric);
    if(bTrain&&!Target->ActorHasTag(TEXT("Summoned"))&&!Target->ActorHasTag(TEXT("NoSkillTraining")))
        ColdSteelSpellRewards::RecordTrainingHit(Batch,*Combat,Critical);
    return true;
}

void UColdSteelStatusModel::ApplyThunderJudgmentReflux(float CooldownSeconds,float ManaAmount)
{
    if(CooldownSeconds<=0.f&&ManaAmount<=0.f)return;
    if(CooldownSeconds>0.f&&!HasNoAbilityCooldown())
    {
        SyncRuntime();
        auto P=Snapshot();
        const float BeforeCd=P.ThunderJudgmentCooldown;
        if(!P.bThunderJudgmentReserved&&BeforeCd>0.f)
        {
            const float FloorCd=FMath::Min(BeforeCd,5.f);
            P.ThunderJudgmentCooldown=FMath::Max(FloorCd,BeforeCd-CooldownSeconds);
            if(P.ThunderJudgmentCooldown<BeforeCd)
            {
                ++CooldownReductionRevisions.FindOrAdd(TEXT("thunderJudgment"));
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

void UColdSteelStatusModel::FinishThunderJudgmentCast(const FThunderJudgmentRewards& Batch)
{
    if(Batch.Hits<=0&&Batch.DetonationTriggers<=0&&Batch.KillRewards.IsEmpty())return;
    SyncRuntime();
    auto P=Snapshot();
    const auto& T=ThunderJudgmentSkill.ThunderJudgment;
    ColdSteelSpellRewards::AccumulateHitKillTraining(P,ThunderJudgmentSkill,T,Batch.Hits,Batch.Kills,Batch.bMultiHit);
    if(Batch.DetonationTriggers>0&&T.DetonationExperience>0)
        ColdSteelSkills::AddExperience(P,ThunderJudgmentSkill,T.DetonationExperience);
    ColdSteelSpellRewards::AccumulateCriticalTraining(P,CriticalStrikeSkill,Batch.CriticalHits,Batch.CriticalKills);
    ColdSteelSpellRewards::AccumulateKillExperience(P,Batch.KillRewards,*this);
    if(StageTraining(MoveTemp(P)))for(const auto& K:Batch.KillRewards)RewardedVictims.Add(K.Key);
}
