#include "../UI/ColdSteelStatusModel.h"
#include "../Monsters/UnknownSpellCombat.h"
#include "../UI/ColdSteelEnhancementSystem.h"
#include "../Combat/CombatFormulaRuntime.h"
#include "../Combat/CombatStatusFormula.h"
#include "../Combat/RangedAttackQuery.h"
#include "../Weapons/MeleeWeaponStats.h"
#include "../Monsters/MonsterCombatComponent.h"
#include "../FPSGAMECharacter.h"
#include "ColdSteelSpellRewards.h"
#include "ColdSteelSpellCrafting.h"
#include "ColdSteelSpellFeedback.h"
#include "ColdSteelSkillTree.h"
#include "AbsoluteZeroDamage.h"
#include "FPSIceArmorComponent.h"
#include "HolyLightTargets.h"
#include "MagicOcclusion.h"
#include "Engine/GameInstance.h"
#include "Engine/OverlapResult.h"
#include "Engine/World.h"
#include "Kismet/GameplayStatics.h"

FColdSteelSkillProgress UColdSteelStatusModel::AbsoluteZeroProgress() const
{return Current.Skills.FindRef(TEXT("absoluteZero"));}
float UColdSteelStatusModel::AbsoluteZeroCooldown() const
{return HasNoAbilityCooldown()?0.f:Current.AbsoluteZeroCooldown;}
float UColdSteelStatusModel::AbsoluteZeroCooldownDuration() const
{return Current.AbsoluteZeroCooldownDuration;}

FAbsoluteZeroCast UColdSteelStatusModel::AbsoluteZeroStats(int32 AtLevel,bool bApplySpecs) const
{
    const auto& D=AbsoluteZeroSkill;const auto& T=D.AbsoluteZero;
    const int32 L=FMath::Clamp(AtLevel<0?AbsoluteZeroProgress().Level:AtLevel,1,D.MaxLevel);
    const float Growth=float(L-1)/FMath::Max(1,D.MaxLevel-1);
    const int32 K=L-1;
    const float MAtk=Derived(TEXT("matk"));
    FAbsoluteZeroCast C;
    C.Damage=FMath::FloorToFloat(T.DamageBase+K*T.DamagePerLevel+MAtk*(T.MagicBase+K*T.MagicPerLevel));
    C.ShatterDamage=FMath::FloorToFloat(T.ShatterDamageBase+K*T.ShatterDamagePerLevel+MAtk*(T.ShatterMagicBase+K*T.ShatterMagicPerLevel));
    C.WallShardDamage=FMath::FloorToFloat(T.WallShardDamageBase+K*T.WallShardDamagePerLevel+MAtk*(T.WallShardMagicBase+K*T.WallShardMagicPerLevel));
    C.Radius=T.RadiusBaseCM+K*T.RadiusPerLevelCM;
    C.InnerRadius=FMath::Min(T.InnerRadiusCM,C.Radius);
    C.Cooldown=T.Cooldown-FMath::FloorToFloat(Growth*T.CooldownReduction);
    C.ChannelSeconds=T.ChannelSeconds;
    C.ArmorChannelSeconds=T.ArmorChannelSeconds;
    C.ChannelDamageReduction=T.ChannelDamageReduction;
    C.ArmorChannelDamageReduction=T.ArmorChannelDamageReduction;
    C.ExpandSeconds=T.ExpandSeconds;
    C.KnockbackBase=T.KnockbackBaseCM;
    C.KnockbackMax=T.KnockbackMaxCM;
    C.ToughnessDamage=T.ToughnessDamage;
    C.InnerChillStacks=T.InnerChillStacks;
    C.OuterChillStacks=T.OuterChillStacks;
    C.ChillSeconds=T.ChillSeconds;
    C.ChillBonusPerStack=T.ChillBonusPerStack;
    C.ChillBonusCap=T.ChillBonusCap;
    C.ShatterChillThreshold=T.ShatterChillThreshold;
    C.MaxDetonatedWalls=T.MaxDetonatedWalls;
    C.MaxShardsPerWall=T.MaxShardsPerWall;
    C.MaxFullShardsPerTarget=T.MaxFullShardsPerTarget;
    C.OverflowShardScale=T.OverflowShardScale;
    C.WallShardRange=T.WallShardRangeCM;
    C.WallShardSpeed=T.WallShardSpeedCM;
    C.WallShardConeDegrees=T.WallShardConeDegrees;
    C.bRequiresStaff=T.bRequiresStaff;
    C.CriticalChance=Derived(TEXT("crit"));
    C.CriticalDamageBonus=CriticalStrikeEffect().CriticalDamageBonus;
    const auto Rune=ColdSteelMelee::EquippedModifiers(this);
    C.MagicDamageBonus=(1.f+SetEffect(TEXT("magicDamage")))*Rune.MagicDamage-1.f;
    const int32 Chain=ColdSteelSpellCrafting::ChainSpellStacks(RuntimePawn());
    float DamageFactor=MagicImplementMultiplier(),CooldownReduction=0.f;
    if(const auto* Item=Equipped();Item&&ColdSteelInventory::Text(*Item,TEXT("weaponType"))==TEXT("staff"))
        if(auto* E=GetGameInstance()->GetSubsystem<UColdSteelEnhancementSystem>())
        {
            auto Craft=[&](const TCHAR* Key){return E->CraftEffect(*Item,Key);};
            C.ToughnessScale=1.f+float(FMath::Max(0.,Craft(TEXT("iceToughnessPercent"))));
            const float ChillDurBonus=float(FMath::Max(0.,Craft(TEXT("iceChillDurationBonusSec"))));
            C.ChillSeconds+=ChillDurBonus;
            ColdSteelSpellCrafting::ApplyCriticalStats(C,*E,*Item,Chain);
            CooldownReduction=Craft(TEXT("magicCooldownPercent"));
            C.CastSpeed=FMath::Max(.1f,float(1+Craft(TEXT("castSpeedPercent"))));
            DamageFactor*=(1+Craft(TEXT("magicDamagePercent"))+Craft(TEXT("iceDamagePercent")))*(1+Chain*Craft(TEXT("chainSpellDamagePercent")));
            ColdSteelSpellCrafting::ApplyChainAndCastHaste(C,*E,*Item);
            C.PendantChillSlow=Craft(TEXT("iceChillSlowPercent"))>0?CombatChill::SlowPerStack:0.f;
            C.PendantChillSeconds=E->CraftEffect(*Item,TEXT("iceChillDuration"),3000)/1000+ChillDurBonus;
        }
    C.Damage=FMath::FloorToFloat(C.Damage*DamageFactor);
    C.ShatterDamage=FMath::FloorToFloat(C.ShatterDamage*DamageFactor);
    C.WallShardDamage=FMath::FloorToFloat(C.WallShardDamage*DamageFactor);
    C.ManaCost=SpellManaCost(TEXT("absoluteZero"),L);
    ColdSteelSpellCrafting::ApplyCooldownMultipliers(C.Cooldown,CooldownReduction,SetEffect(TEXT("cooldown")),
        Rune.SkillCooldown*Rune.MagicCooldown);
    ApplySpellCastSpeed(C.CastSpeed);
    if(const auto* Pawn=RuntimePawn())
        if(const auto* Armor=Pawn->FindComponentByClass<UFPSIceArmorComponent>();Armor&&Armor->Remaining()>0.f)
            C.bIceArmorSynergy=true;

    // ── 绝对零度 7 节点专精（skill-tree.json:specializations.absoluteZero，AbsoluteZeroSpec20261129）──
    if(bApplySpecs)
    {
        const auto* Spec=ColdSteelSkillTree::FindSpec(TEXT("absoluteZero"));
        auto NodeParam=[Spec](FName NodeId,const TCHAR* Key,float Default)
        {
            const auto* N=Spec?Spec->Find(NodeId):nullptr;
            return N?N->Param(Key,Default):Default;
        };

        // 1) 极寒路：寒噬倍增 + 碎冰处决
        const int32 ChillAmpRank=SpecRank(TEXT("absoluteZero"),TEXT("chillAmplify"));
        if(ChillAmpRank>0)
        {
            C.ChillBonusPerStack+=(NodeParam(TEXT("chillAmplify"),TEXT("bonusPerStackPerRank"),.8f)/100.f)*float(ChillAmpRank);
            C.ChillBonusCap+=(NodeParam(TEXT("chillAmplify"),TEXT("capBonusPerRank"),15.f)/100.f)*float(ChillAmpRank);
            const int32 ExtraChill=FMath::RoundToInt(NodeParam(TEXT("chillAmplify"),TEXT("extraChillStacksPerRank"),2.f))*ChillAmpRank;
            C.InnerChillStacks+=ExtraChill;
            C.OuterChillStacks+=ExtraChill;
        }
        const int32 ShatterRank=SpecRank(TEXT("absoluteZero"),TEXT("shatterExecution"));
        if(ShatterRank>0)
        {
            const int32 Thresh=ShatterRank>=3?FMath::RoundToInt(NodeParam(TEXT("shatterExecution"),TEXT("thresholdRank3"),5.f))
                :ShatterRank==2?FMath::RoundToInt(NodeParam(TEXT("shatterExecution"),TEXT("thresholdRank2"),6.f))
                :FMath::RoundToInt(NodeParam(TEXT("shatterExecution"),TEXT("thresholdRank1"),8.f));
            const float DmgPct=ShatterRank>=3?NodeParam(TEXT("shatterExecution"),TEXT("damageBonusRank3"),80.f)
                :ShatterRank==2?NodeParam(TEXT("shatterExecution"),TEXT("damageBonusRank2"),50.f)
                :NodeParam(TEXT("shatterExecution"),TEXT("damageBonusRank1"),25.f);
            const float PenPct=ShatterRank>=3?NodeParam(TEXT("shatterExecution"),TEXT("armorPenRank3"),50.f)
                :ShatterRank==2?NodeParam(TEXT("shatterExecution"),TEXT("armorPenRank2"),35.f)
                :NodeParam(TEXT("shatterExecution"),TEXT("armorPenRank1"),20.f);
            const float VulnPct=ShatterRank>=3?NodeParam(TEXT("shatterExecution"),TEXT("physVulnRank3"),35.f)
                :ShatterRank==2?NodeParam(TEXT("shatterExecution"),TEXT("physVulnRank2"),25.f)
                :NodeParam(TEXT("shatterExecution"),TEXT("physVulnRank1"),15.f);
            C.ShatterChillThreshold=FMath::Max(1,Thresh);
            C.ShatterDamage=FMath::FloorToFloat(C.ShatterDamage*(1.f+DmgPct/100.f));
            C.ShatterArmorPenetration=FMath::Clamp(PenPct/100.f,0.f,.90f);
            C.ShatterPhysVulnBonus=FMath::Clamp(VulnPct/100.f,0.f,1.5f);
            C.ShatterPhysVulnSeconds=FMath::Max(.5f,NodeParam(TEXT("shatterExecution"),TEXT("physVulnSeconds"),4.5f));
            C.bShatterHalfConsume=NodeParam(TEXT("shatterExecution"),TEXT("chillConsumeRatio"),.5f)<.99f;
            C.ShatterFreezeRetainChill=FMath::Max(0,FMath::RoundToInt(NodeParam(TEXT("shatterExecution"),TEXT("freezeRetainChill"),6.f)));
        }
        // 2) 霜疆路：霜原扩张 + 破壁冰雨
        const int32 ExpanseRank=SpecRank(TEXT("absoluteZero"),TEXT("glacialExpanse"));
        if(ExpanseRank>0)
        {
            C.Radius+=SpecStat(TEXT("absoluteZero"),TEXT("radiusMeters"))*100.f;
            C.InnerRadius=FMath::Min(C.Radius,C.InnerRadius+NodeParam(TEXT("glacialExpanse"),TEXT("innerRadiusPerRank"),1.f)*100.f*float(ExpanseRank));
            C.ToughnessDamage+=NodeParam(TEXT("glacialExpanse"),TEXT("toughnessPerRank"),70.f)*float(ExpanseRank);
        }
        const int32 WallRank=SpecRank(TEXT("absoluteZero"),TEXT("wallBarrage"));
        if(WallRank>0)
        {
            const int32 ExtraWalls=WallRank>=2?FMath::RoundToInt(NodeParam(TEXT("wallBarrage"),TEXT("extraWallsRank2"),2.f))
                :FMath::RoundToInt(NodeParam(TEXT("wallBarrage"),TEXT("extraWallsRank1"),1.f));
            const float ShardPct=WallRank>=2?NodeParam(TEXT("wallBarrage"),TEXT("shardDamageRank2"),55.f)
                :NodeParam(TEXT("wallBarrage"),TEXT("shardDamageRank1"),25.f);
            const float ExtraRangeM=WallRank>=2?NodeParam(TEXT("wallBarrage"),TEXT("extraRangeRank2"),8.f)
                :NodeParam(TEXT("wallBarrage"),TEXT("extraRangeRank1"),4.f);
            const int32 ExtraFull=WallRank>=2?FMath::RoundToInt(NodeParam(TEXT("wallBarrage"),TEXT("extraFullShardsRank2"),4.f))
                :FMath::RoundToInt(NodeParam(TEXT("wallBarrage"),TEXT("extraFullShardsRank1"),2.f));
            const float BlastPct=WallRank>=2?NodeParam(TEXT("wallBarrage"),TEXT("wallBlastRatioRank2"),100.f)
                :NodeParam(TEXT("wallBarrage"),TEXT("wallBlastRatioRank1"),65.f);
            C.MaxDetonatedWalls+=ExtraWalls;
            C.WallShardDamage=FMath::FloorToFloat(C.WallShardDamage*(1.f+ShardPct/100.f));
            C.WallShardRange+=ExtraRangeM*100.f;
            C.MaxFullShardsPerTarget+=ExtraFull;
            C.WallDetonateBlastRadiusCM=FMath::Max(50.f,NodeParam(TEXT("wallBarrage"),TEXT("wallBlastRadiusMeters"),3.2f)*100.f);
            C.WallDetonateBlastDamageRatio=FMath::Max(0.f,BlastPct/100.f);
        }
        // 3) 坚壁路：凝寒迅咏 + 霜甲反哺
        const int32 CondenseRank=SpecRank(TEXT("absoluteZero"),TEXT("rapidCondense"));
        if(CondenseRank>0)
        {
            const float DurMul=FMath::Max(.40f,1.f-(NodeParam(TEXT("rapidCondense"),TEXT("channelSpeedPercentPerRank"),12.f)/100.f)*float(CondenseRank));
            C.ChannelSeconds*=DurMul;
            C.ArmorChannelSeconds*=DurMul;
            const float ManaCut=FMath::Clamp((NodeParam(TEXT("rapidCondense"),TEXT("manaDiscountPercentPerRank"),8.f)/100.f)*float(CondenseRank),0.f,.75f);
            ColdSteelSpellCrafting::ApplySpecManaDiscount(C.ManaCost,T.ManaBase+float(K)*T.ManaPerLevel,ManaCut);
            const float ExtraDr=(NodeParam(TEXT("rapidCondense"),TEXT("channelDrPercentPerRank"),6.f)/100.f)*float(CondenseRank);
            C.ChannelDamageReduction=FMath::Min(.80f,C.ChannelDamageReduction+ExtraDr);
            C.ArmorChannelDamageReduction=FMath::Min(.80f,C.ArmorChannelDamageReduction+ExtraDr);
        }
        const int32 BastionRank=SpecRank(TEXT("absoluteZero"),TEXT("glacialBastion"));
        if(BastionRank>0)
        {
            C.BastionArmorSeconds=BastionRank>=2?NodeParam(TEXT("glacialBastion"),TEXT("wardSecondsRank2"),8.f)
                :NodeParam(TEXT("glacialBastion"),TEXT("wardSecondsRank1"),5.f);
            C.BastionWardReduction=(BastionRank>=2?NodeParam(TEXT("glacialBastion"),TEXT("wardReductionRank2"),32.f)
                :NodeParam(TEXT("glacialBastion"),TEXT("wardReductionRank1"),20.f))/100.f;
            C.BastionCooldownRefund=BastionRank>=2?NodeParam(TEXT("glacialBastion"),TEXT("cooldownRefundRank2"),2.5f)
                :NodeParam(TEXT("glacialBastion"),TEXT("cooldownRefundRank1"),1.5f);
            C.BastionManaRefund=BastionRank>=2?NodeParam(TEXT("glacialBastion"),TEXT("manaRefundRank2"),16.f)
                :NodeParam(TEXT("glacialBastion"),TEXT("manaRefundRank1"),10.f);
            C.BastionMaxTriggers=FMath::Max(1,FMath::RoundToInt(NodeParam(TEXT("glacialBastion"),TEXT("maxTriggersPerCast"),6.f)));
        }
        // 4) 核心：冰崩双震（二段坍缩冰崩）
        if(SpecRank(TEXT("absoluteZero"),TEXT("dualCollapseCore"))>0)
        {
            C.bDualCollapseCore=true;
            C.CollapseDelaySeconds=FMath::Max(.6f,NodeParam(TEXT("dualCollapseCore"),TEXT("delaySeconds"),1.5f));
            C.CollapsePullCM=FMath::Max(0.f,NodeParam(TEXT("dualCollapseCore"),TEXT("pullCM"),180.f));
            C.CollapseDamageRatio=FMath::Max(.1f,NodeParam(TEXT("dualCollapseCore"),TEXT("damagePercent"),75.f)/100.f);
            C.CollapseToughness=FMath::Max(0.f,NodeParam(TEXT("dualCollapseCore"),TEXT("toughnessDamage"),220.f));
        }
    }
    return C;
}

bool UColdSteelStatusModel::BeginAbsoluteZeroCast(const FAbsoluteZeroCast& Spell)
{
    if(Current.bAbsoluteZeroReserved||AbsoluteZeroCooldown()>0||!CanSpendMana(Spell.ManaCost)||(Spell.bRequiresStaff&&!HasEquippedStaff()))return false;
    SyncRuntime();auto P=Snapshot();const float Before=P.Mana;
    if(!HasInfiniteMana())P.Mana-=Spell.ManaCost;
    const float Paid=Before-P.Mana;
    P.bAbsoluteZeroReserved=true;P.AbsoluteZeroReservedMana=Paid;
    P.AbsoluteZeroCooldown=P.AbsoluteZeroCooldownDuration=HasNoAbilityCooldown()?0.f:Spell.Cooldown;
    const bool bOk=CommitState(MoveTemp(P));
    if(bOk)ArmStaffCrownManaRefund(Paid);
    return bOk;
}

bool UColdSteelStatusModel::CommitAbsoluteZeroRelease()
{
    if(!Current.bAbsoluteZeroReserved)return false;
    SyncRuntime();auto P=Snapshot();P.bAbsoluteZeroReserved=false;P.AbsoluteZeroReservedMana=0.f;
    const bool Released=CommitState(MoveTemp(P));
    if(Released)NotifyMagicReleased();
    return Released;
}

bool UColdSteelStatusModel::ApplyAbsoluteZeroNovaHit(APawn* Shooter,AActor* Target,const FAbsoluteZeroCast& Spell,float Distance,FAbsoluteZeroRewards& Batch,bool bSecondWave,bool* bOutShatterOrKill)
{
    if(bOutShatterOrKill)*bOutShatterOrKill=false;
    auto* Combat=IsValid(Target)?Target->FindComponentByClass<UMonsterCombatComponent>():nullptr;
    if(!Shooter||!Shooter->IsPlayerControlled()||!Shooter->HasAuthority()||Target==Shooter||!Combat||Combat->IsDead()||HolyLightTargets::IsFriendly(Target))return false;
    auto* Status=UCombatStatusFormula::GetOrAdd(Target);
    const bool bWasFrozen=Status&&Status->IsFrozen();
    const int32 PriorChill=Status?Status->ChillCount():0;
    const float ChillMul=1.f+FMath::Min(Spell.ChillBonusCap,PriorChill*Spell.ChillBonusPerStack);
    const float WaveRatio=bSecondWave?Spell.CollapseDamageRatio:1.f;
    const float PrimaryRaw=FMath::FloorToFloat(Spell.Damage*WaveRatio*ChillMul);
    const float WaveToughness=bSecondWave?Spell.CollapseToughness:Spell.ToughnessDamage;

    TGuardValue<FTrainingHit*> TrainingScope(ActiveTrainingHit,nullptr);
    TGuardValue<FFireballRewards*> RewardScope(ActiveFireballRewards,nullptr);
    bool Critical=false;
    const CombatFormulaRuntime::MagicHit Context{Spell.CriticalChance,Spell.CriticalDamageBonus,Spell.MagicPenetration,Spell.MagicDamageBonus,&Critical,false};
    TGuardValue<const CombatFormulaRuntime::MagicHit*> MagicScope(CombatFormulaRuntime::ActiveMagicHit,&Context);

    const float Applied=Combat->ApplyHitWithToughnessScale(Spell.ToughnessScale,[&]()
    {
        return UGameplayStatics::ApplyDamage(Target,PrimaryRaw,Shooter->GetController(),Shooter,UAbsoluteZeroDamage::StaticClass());
    },-1.f,WaveToughness);
    if(Applied<=0.f)return false;

    ColdSteelSpellFeedback::NotifyHit(Shooter,Target,Applied,*Combat,Critical,true,EStaffSpellElement::Ice);
    const bool bTraining=!Target->ActorHasTag(TEXT("Summoned"))&&!Target->ActorHasTag(TEXT("NoSkillTraining"));
    bool bCountedKill=Combat->IsDead();
    if(bTraining)ColdSteelSpellRewards::RecordTrainingHit(Batch,*Combat,Critical);
    bool bTriggeredShatter=false;

    if(!Combat->IsDead())
    {
        if(!bWasFrozen&&!bSecondWave)
        {
            const float Alpha=FMath::Clamp(Distance/FMath::Max(1.f,Spell.Radius),0.f,1.f);
            const float Push=FMath::Lerp(Spell.KnockbackMax,Spell.KnockbackBase,Alpha);
            if(Push>1.f)Combat->ReceiveMeleeKnockback(Shooter,Push);
        }
        const bool bTriggerShatter=bWasFrozen||PriorChill>=Spell.ShatterChillThreshold;
        if(bTriggerShatter&&Spell.ShatterDamage>0.f)
        {
            bTriggeredShatter=true;
            // Physical shatter damage consumes the existing Frozen x1.5 multiplier and optional shatter armor penetration.
            TGuardValue<const CombatFormulaRuntime::MagicHit*> ClearMagic(CombatFormulaRuntime::ActiveMagicHit,nullptr);
            const double PhysPen=double(Spell.ShatterArmorPenetration);
            TGuardValue<const double*> PenScope(CombatFormulaRuntime::ActivePhysicalPenetration,PhysPen>0.?&PhysPen:nullptr);
            const float ShatterApplied=UGameplayStatics::ApplyDamage(Target,Spell.ShatterDamage,Shooter->GetController(),Shooter,UAbsoluteZeroShatterDamage::StaticClass());
            if(ShatterApplied>0.f)
            {
                ColdSteelSpellFeedback::NotifyHit(Shooter,Target,ShatterApplied,*Combat,false,false,EStaffSpellElement::Ice);
                if(bTraining&&!bCountedKill&&Combat->IsDead()){++Batch.Kills;bCountedKill=true;}
            }
            if(!Combat->IsDead()&&Status)
            {
                if(Spell.ShatterPhysVulnBonus>0.f&&Spell.ShatterPhysVulnSeconds>0.f)
                    Status->AddPhysicalVulnerability(Spell.ShatterPhysVulnBonus,Spell.ShatterPhysVulnSeconds);
                const int32 ConsumeCost=Spell.bShatterHalfConsume?FMath::Max(1,PriorChill/2):Spell.ShatterChillThreshold;
                Status->ConsumeFrostForShatter(ConsumeCost);
                if(bWasFrozen&&Spell.ShatterFreezeRetainChill>0)
                    Status->AddChill(Spell.ShatterFreezeRetainChill,Spell.ChillSeconds,true);
            }
        }
        else if(Status)
        {
            const int32 AddStacks=Distance<=Spell.InnerRadius?Spell.InnerChillStacks:Spell.OuterChillStacks;
            Status->AddChill(AddStacks,Spell.ChillSeconds,true);
            if(Spell.PendantChillSlow>0.f)Status->AddChill(1,Spell.PendantChillSeconds,true);
        }
    }
    if(bOutShatterOrKill)*bOutShatterOrKill=bTriggeredShatter||Combat->IsDead();
    return true;
}

bool UColdSteelStatusModel::ApplyAbsoluteZeroWallShardHit(APawn* Shooter,AActor* Target,const FAbsoluteZeroCast& Spell,float HealthRatio,int32 TargetShardIndex,FAbsoluteZeroRewards& Batch,bool* bOutKill)
{
    if(bOutKill)*bOutKill=false;
    auto* Combat=IsValid(Target)?Target->FindComponentByClass<UMonsterCombatComponent>():nullptr;
    if(!Shooter||!Shooter->IsPlayerControlled()||!Shooter->HasAuthority()||Target==Shooter||!Combat||Combat->IsDead()||HolyLightTargets::IsFriendly(Target))return false;
    const float Scale=TargetShardIndex<Spell.MaxFullShardsPerTarget?1.f:Spell.OverflowShardScale;
    const float DurabilityFactor=.65f+.35f*FMath::Clamp(HealthRatio,0.f,1.f);
    const float Raw=FMath::FloorToFloat(Spell.WallShardDamage*DurabilityFactor*Scale);
    if(Raw<=0.f)return false;

    TGuardValue<FTrainingHit*> TrainingScope(ActiveTrainingHit,nullptr);
    TGuardValue<FFireballRewards*> RewardScope(ActiveFireballRewards,nullptr);
    const double PhysPen=double(Spell.ShatterArmorPenetration);
    TGuardValue<const double*> PenScope(CombatFormulaRuntime::ActivePhysicalPenetration,PhysPen>0.?&PhysPen:nullptr);
    const float Applied=UGameplayStatics::ApplyDamage(Target,Raw,Shooter->GetController(),Shooter,UAbsoluteZeroShatterDamage::StaticClass());
    if(Applied<=0.f)return false;
    ColdSteelSpellFeedback::NotifyHit(Shooter,Target,Applied,*Combat,false,false,EStaffSpellElement::Ice);
    if(!Combat->IsDead())
        if(auto* Status=UCombatStatusFormula::GetOrAdd(Target))Status->AddChill(1,Spell.ChillSeconds,true);
    if(bOutKill)*bOutKill=Combat->IsDead();
    const bool bTraining=!Target->ActorHasTag(TEXT("Summoned"))&&!Target->ActorHasTag(TEXT("NoSkillTraining"));
    if(bTraining)
    {
        ++Batch.WallComboHits;
        ColdSteelSpellRewards::RecordTrainingHit(Batch,*Combat,false);
    }
    return true;
}

int32 UColdSteelStatusModel::ApplyAbsoluteZeroWallDetonationBlast(APawn* Shooter,const FVector& WallCenter,const FAbsoluteZeroCast& Spell,FAbsoluteZeroRewards& Batch,int32& OutShatterOrKillCount)
{
    OutShatterOrKillCount=0;
    if(!Shooter||!Shooter->IsPlayerControlled()||!Shooter->HasAuthority()||Spell.WallDetonateBlastRadiusCM<=0.f||Spell.WallDetonateBlastDamageRatio<=0.f)return 0;
    const float Raw=FMath::FloorToFloat(Spell.ShatterDamage*Spell.WallDetonateBlastDamageRatio);
    if(Raw<=0.f)return 0;
    UWorld* World=Shooter->GetWorld();if(!World)return 0;

    FCollisionObjectQueryParams Objects;
    Objects.AddObjectTypesToQuery(ECC_Pawn);
    Objects.AddObjectTypesToQuery(ECC_WorldDynamic);
    Objects.AddObjectTypesToQuery(ECC_PhysicsBody);
    FCollisionQueryParams Query(SCENE_QUERY_STAT(AbsoluteZeroWallBlast),false,Shooter);
    TArray<FOverlapResult> Overlaps;
    World->OverlapMultiByObjectType(Overlaps,WallCenter,FQuat::Identity,Objects,FCollisionShape::MakeSphere(Spell.WallDetonateBlastRadiusCM),Query);

    TSet<AActor*> Seen;
    int32 Hits=0;
    const double PhysPen=double(Spell.ShatterArmorPenetration);
    for(const auto& Ov:Overlaps)
    {
        AActor* Target=Ov.GetActor();
        if(!IsValid(Target)||Target==Shooter||Seen.Contains(Target))continue;
        Seen.Add(Target);
        auto* Combat=Target->FindComponentByClass<UMonsterCombatComponent>();
        if(!Combat||Combat->IsDead()||RangedAttackQuery::IsFriendlyUnit(Shooter,Target))continue;
        float BlastDist=0.f;
        if(!MagicOcclusion::BlastExposure(World,Shooter,Target,WallCenter,Spell.WallDetonateBlastRadiusCM,Query,BlastDist))continue;
        TGuardValue<FTrainingHit*> TrainingScope(ActiveTrainingHit,nullptr);
        TGuardValue<FFireballRewards*> RewardScope(ActiveFireballRewards,nullptr);
        TGuardValue<const double*> PenScope(CombatFormulaRuntime::ActivePhysicalPenetration,PhysPen>0.?&PhysPen:nullptr);
        const float Applied=UGameplayStatics::ApplyDamage(Target,Raw,Shooter->GetController(),Shooter,UAbsoluteZeroShatterDamage::StaticClass());
        if(Applied<=0.f)continue;
        ++Hits;
        ColdSteelSpellFeedback::NotifyHit(Shooter,Target,Applied,*Combat,false,false,EStaffSpellElement::Ice);
        if(!Combat->IsDead())
            if(auto* Status=UCombatStatusFormula::GetOrAdd(Target))
            {
                Status->AddChill(2,Spell.ChillSeconds,true);
                if(Spell.ShatterPhysVulnBonus>0.f&&Spell.ShatterPhysVulnSeconds>0.f)
                    Status->AddPhysicalVulnerability(Spell.ShatterPhysVulnBonus,Spell.ShatterPhysVulnSeconds);
            }
        if(Combat->IsDead())++OutShatterOrKillCount;
        const bool bTraining=!Target->ActorHasTag(TEXT("Summoned"))&&!Target->ActorHasTag(TEXT("NoSkillTraining"));
        if(bTraining)
        {
            ++Batch.WallComboHits;
            ColdSteelSpellRewards::RecordTrainingHit(Batch,*Combat,false);
        }
    }
    return Hits;
}

void UColdSteelStatusModel::ApplyAbsoluteZeroReflux(float CooldownSeconds,float ManaAmount)
{
    if(CooldownSeconds<=0.f&&ManaAmount<=0.f)return;
    if(CooldownSeconds>0.f&&!HasNoAbilityCooldown())
    {
        SyncRuntime();auto P=Snapshot();
        const float BeforeCd=P.AbsoluteZeroCooldown;
        if(!P.bAbsoluteZeroReserved&&BeforeCd>0.f)
        {
            const float FloorCd=FMath::Min(BeforeCd,5.f);
            P.AbsoluteZeroCooldown=FMath::Max(FloorCd,BeforeCd-CooldownSeconds);
            if(P.AbsoluteZeroCooldown<BeforeCd)
            {
                ++CooldownReductionRevisions.FindOrAdd(TEXT("absoluteZero"));
                StageTraining(MoveTemp(P));
            }
        }
    }
    if(ManaAmount>0.f&&!HasInfiniteMana())
        if(auto* Pawn=RuntimePawn();Pawn&&Pawn->HasAuthority())
            RestoreMagicCrystalResources(Pawn,0.f,ManaAmount);
}

void UColdSteelStatusModel::FinishAbsoluteZeroCast(const FAbsoluteZeroRewards& Batch)
{
    if(Batch.Hits<=0&&Batch.WallComboHits<=0)return;
    SyncRuntime();auto P=Snapshot();const auto& T=AbsoluteZeroSkill.AbsoluteZero;
    ColdSteelSpellRewards::AccumulateHitKillTraining(P,AbsoluteZeroSkill,T,Batch.Hits,Batch.Kills,Batch.bMultiHit);
    if(Batch.WallComboHits>0&&T.WallComboExperience>0)ColdSteelSkills::AddExperience(P,AbsoluteZeroSkill,T.WallComboExperience);
    ColdSteelSpellRewards::AccumulateCriticalTraining(P,CriticalStrikeSkill,Batch.CriticalHits,Batch.CriticalKills);
    StageTraining(MoveTemp(P));
}
