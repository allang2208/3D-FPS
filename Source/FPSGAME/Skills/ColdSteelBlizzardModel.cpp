#include "../UI/ColdSteelStatusModel.h"
#include "../Monsters/UnknownSpellCombat.h"
#include "../UI/ColdSteelEnhancementSystem.h"
#include "../Combat/CombatFormulaRuntime.h"
#include "../Combat/CombatStatusFormula.h"
#include "../Combat/RangedAttackQuery.h"
#include "../Weapons/MeleeWeaponStats.h"
#include "../Monsters/MonsterCombatComponent.h"
#include "../FPSGAMECharacter.h"
#include "ColdSteelSkillTree.h"
#include "ColdSteelSpellRewards.h"
#include "ColdSteelSpellCrafting.h"
#include "ColdSteelSpellFeedback.h"
#include "BlizzardDamage.h"
#include "HolyLightTargets.h"
#include "Engine/GameInstance.h"
#include "Engine/OverlapResult.h"
#include "Engine/World.h"
#include "Kismet/GameplayStatics.h"

FColdSteelSkillProgress UColdSteelStatusModel::BlizzardProgress() const
{return Current.Skills.FindRef(TEXT("blizzard"));}
float UColdSteelStatusModel::BlizzardCooldown() const{return HasNoAbilityCooldown()?0.f:Current.BlizzardCooldown;}
float UColdSteelStatusModel::BlizzardCooldownDuration() const{return Current.BlizzardCooldownDuration;}
FBlizzardCast UColdSteelStatusModel::BlizzardStats(int32 AtLevel,bool bApplySpecs) const
{
    const auto& D=BlizzardSkill;const auto& T=D.Blizzard;
    const int32 L=FMath::Clamp(AtLevel<0?BlizzardProgress().Level:AtLevel,1,D.MaxLevel);
    const float Growth=float(L-1)/FMath::Max(1,D.MaxLevel-1);
    const int32 DamageLevel=L-1;
    FBlizzardCast C;
    C.Damage=FMath::FloorToFloat(T.DamageBase+DamageLevel*T.DamagePerLevel+Derived(TEXT("matk"))*(T.MagicBase+DamageLevel*T.MagicPerLevel)+Attribute(TEXT("int"))*(T.IntelligenceBase+DamageLevel*T.IntelligencePerLevel));
    C.RadiusX=(T.RadiusXBase+L*T.RadiusXPerLevel)*T.UnitsToCM;
    C.RadiusY=(T.RadiusYBase+L*T.RadiusYPerLevel)*T.UnitsToCM;
    C.Range=T.Range*T.UnitsToCM;
    C.Cooldown=T.Cooldown-FMath::FloorToFloat(Growth*T.CooldownReduction);
    C.Duration=T.Duration+FMath::FloorToFloat(Growth*T.DurationGrowth);
    C.TickSeconds=T.TickSeconds;C.ChillSeconds=T.ChillSeconds;C.ChillSlow=T.ChillSlow;C.ChillStacks=T.ChillStacks;C.bRequiresStaff=T.bRequiresStaff;
    C.CriticalChance=Derived(TEXT("crit"));C.CriticalDamageBonus=CriticalStrikeEffect().CriticalDamageBonus;
    const auto Rune=ColdSteelMelee::EquippedModifiers(this);
    C.MagicDamageBonus=(1+SetEffect(TEXT("magicDamage")))*Rune.MagicDamage-1;
    const int32 Chain=ColdSteelSpellCrafting::ChainSpellStacks(RuntimePawn());
    float DamageFactor=MagicImplementMultiplier(),CooldownReduction=0;
    float ChillDurationBonus=0.f;
    if(const auto* Item=Equipped();Item&&ColdSteelInventory::Text(*Item,TEXT("weaponType"))==TEXT("staff"))
        if(auto* E=GetGameInstance()->GetSubsystem<UColdSteelEnhancementSystem>())
        {
            auto Craft=[&](const TCHAR* Key){return E->CraftEffect(*Item,Key);};
            C.ToughnessScale=1.f+float(FMath::Max(0.,Craft(TEXT("iceToughnessPercent"))));
            ChillDurationBonus=float(FMath::Max(0.,Craft(TEXT("iceChillDurationBonusSec"))));
            ColdSteelSpellCrafting::ApplyCriticalStats(C,*E,*Item,Chain);
            CooldownReduction=Craft(TEXT("magicCooldownPercent"));C.Range*=1+Craft(TEXT("magicRangePercent"));
            C.CastSpeed=FMath::Max(.1f,float(1+Craft(TEXT("castSpeedPercent"))));
            DamageFactor*=(1+Craft(TEXT("magicDamagePercent"))+Craft(TEXT("iceDamagePercent")))*(1+Chain*Craft(TEXT("chainSpellDamagePercent")));
            ColdSteelSpellCrafting::ApplyChainAndCastHaste(C,*E,*Item);
            C.PendantChillSlow=Craft(TEXT("iceChillSlowPercent"))>0?CombatChill::SlowPerStack:0.f;
            C.PendantChillSeconds=E->CraftEffect(*Item,TEXT("iceChillDuration"),3000)/1000;
        }
    C.Range*=float(MagicRangeMultiplier());
    C.Damage=FMath::FloorToFloat(C.Damage*DamageFactor);
    C.ManaCost=SpellManaCost(TEXT("blizzard"),L);

    // Specializations (skill-tree.json:specializations.blizzard, BlizzardSpec20261128)
    if(bApplySpecs)
    {
        const auto* Spec=ColdSteelSkillTree::FindSpec(TEXT("blizzard"));
        auto NodeParam=[Spec](FName NodeId,const TCHAR* Key,float Default)
        {
            const auto* N=Spec?Spec->Find(NodeId):nullptr;
            return N?N->Param(Key,Default):Default;
        };

        // 1. Chill line: 刺骨寒潮 (deepFreeze) + 失温衰弱 (hypothermia)
        const int32 DeepRank=SpecRank(TEXT("blizzard"),TEXT("deepFreeze"));
        if(DeepRank>0)
        {
            C.ChillSeconds+=SpecStat(TEXT("blizzard"),TEXT("chillSeconds"));
            if(DeepRank>=FMath::RoundToInt(NodeParam(TEXT("deepFreeze"),TEXT("refreshMinRank"),2.f)))
                C.bRefreshChillDuration=true;
            if(DeepRank>=FMath::RoundToInt(NodeParam(TEXT("deepFreeze"),TEXT("extraChillMinRank"),3.f)))
                C.ChillStacks+=FMath::Max(1,FMath::RoundToInt(NodeParam(TEXT("deepFreeze"),TEXT("extraChillStacks"),1.f)));
        }
        const int32 HypoRank=SpecRank(TEXT("blizzard"),TEXT("hypothermia"));
        if(HypoRank>0)
        {
            C.HypothermiaMinChill=FMath::Max(1,FMath::RoundToInt(NodeParam(TEXT("hypothermia"),TEXT("minChillStacks"),6.f)));
            C.HypothermiaToughness=HypoRank>=3?NodeParam(TEXT("hypothermia"),TEXT("toughnessRank3"),65.f)
                :HypoRank==2?NodeParam(TEXT("hypothermia"),TEXT("toughnessRank2"),45.f)
                :NodeParam(TEXT("hypothermia"),TEXT("toughnessRank1"),25.f);
            C.HypothermiaWeaknessStacks=FMath::Clamp(FMath::RoundToInt(NodeParam(TEXT("hypothermia"),TEXT("weaknessStacks"),1.f)),1,5);
            const float BonusPct=HypoRank>=3?NodeParam(TEXT("hypothermia"),TEXT("damageBonusRank3"),26.f)
                :HypoRank==2?NodeParam(TEXT("hypothermia"),TEXT("damageBonusRank2"),18.f)
                :NodeParam(TEXT("hypothermia"),TEXT("damageBonusRank1"),10.f);
            C.HypothermiaDamageBonus=FMath::Clamp(BonusPct/100.f,0.f,2.f);
            C.HypothermiaFrozenMultiplier=FMath::Clamp(NodeParam(TEXT("hypothermia"),TEXT("frozenBonusMultiplier"),2.f),1.f,4.f);
        }

        // 2. Storm line: 广域雪幕 (expansiveFront) + 重雹砸落 (heavyHail)
        const int32 FrontRank=SpecRank(TEXT("blizzard"),TEXT("expansiveFront"));
        if(FrontRank>0)
        {
            const float RadiusScale=1.f+SpecStat(TEXT("blizzard"),TEXT("radiusPercent"))/100.f;
            C.RadiusX*=RadiusScale;
            C.RadiusY*=RadiusScale;
            C.Range+=FrontRank*NodeParam(TEXT("expansiveFront"),TEXT("rangeMetersPerRank"),3.5f)*100.f;
        }
        const int32 HailRank=SpecRank(TEXT("blizzard"),TEXT("heavyHail"));
        if(HailRank>0)
        {
            const float DmgBonus=SpecStat(TEXT("blizzard"),TEXT("damagePercent"))/100.f;
            C.Damage=FMath::FloorToFloat(C.Damage*(1.f+DmgBonus));
            C.CriticalChance+=HailRank*NodeParam(TEXT("heavyHail"),TEXT("critChancePerRank"),8.f);
            C.HailBurstRadiusCM=FMath::Max(50.f,NodeParam(TEXT("heavyHail"),TEXT("hailBurstRadiusMeters"),2.4f)*100.f);
            C.HailBurstDamageRatio=HailRank>=2
                ?NodeParam(TEXT("heavyHail"),TEXT("hailBurstRatioRank2"),.85f)
                :NodeParam(TEXT("heavyHail"),TEXT("hailBurstRatioRank1"),.50f);
            C.HailBurstChillStacks=FMath::Clamp(FMath::RoundToInt(NodeParam(TEXT("heavyHail"),TEXT("hailBurstChillStacks"),1.f)),0,5);
        }

        // 3. Tempo line: 漫长寒冬 (endlessWinter) + 寒潮回涌 (frostReflux)
        const int32 WinterRank=SpecRank(TEXT("blizzard"),TEXT("endlessWinter"));
        if(WinterRank>0)
        {
            C.Duration+=SpecStat(TEXT("blizzard"),TEXT("durationSeconds"));
            const float Discount=FMath::Clamp(WinterRank*NodeParam(TEXT("endlessWinter"),TEXT("manaDiscountPercentPerRank"),8.f)/100.f,0.f,.75f);
            ColdSteelSpellCrafting::ApplySpecManaDiscount(C.ManaCost,T.ManaCost,Discount);
        }
        const int32 RefluxRank=SpecRank(TEXT("blizzard"),TEXT("frostReflux"));
        if(RefluxRank>0)
        {
            C.RefluxCooldownSeconds=RefluxRank>=2
                ?NodeParam(TEXT("frostReflux"),TEXT("cooldownRefundRank2"),2.f)
                :NodeParam(TEXT("frostReflux"),TEXT("cooldownRefundRank1"),1.2f);
            C.RefluxManaAmount=RefluxRank>=2
                ?NodeParam(TEXT("frostReflux"),TEXT("manaRefundRank2"),14.f)
                :NodeParam(TEXT("frostReflux"),TEXT("manaRefundRank1"),8.f);
            C.RefluxMaxTriggers=FMath::Clamp(FMath::RoundToInt(NodeParam(TEXT("frostReflux"),TEXT("maxTriggersPerCast"),6.f)),1,20);
        }

        // 4. Capstone core: 风眼冰陨 (eyeOfStormCore)
        if(SpecRank(TEXT("blizzard"),TEXT("eyeOfStormCore"))>0)
        {
            C.bEyeOfStormCore=true;
            C.EyePullCM=FMath::Clamp(NodeParam(TEXT("eyeOfStormCore"),TEXT("pullCMPerTick"),35.f),0.f,200.f);
            C.SpireIntervalSeconds=FMath::Clamp(NodeParam(TEXT("eyeOfStormCore"),TEXT("spireIntervalSeconds"),1.5f),.5f,5.f);
            C.SpireRadiusCM=FMath::Max(60.f,NodeParam(TEXT("eyeOfStormCore"),TEXT("spireRadiusMeters"),2.6f)*100.f);
            C.SpireDamageRatio=FMath::Clamp(NodeParam(TEXT("eyeOfStormCore"),TEXT("spireDamagePercent"),240.f)/100.f,.5f,8.f);
            C.SpireFrozenDamageRatio=FMath::Clamp(NodeParam(TEXT("eyeOfStormCore"),TEXT("spireFrozenDamagePercent"),320.f)/100.f,C.SpireDamageRatio,10.f);
            C.SpireToughness=FMath::Max(0.f,NodeParam(TEXT("eyeOfStormCore"),TEXT("spireToughness"),160.f));
            C.SpireChillStacks=FMath::Clamp(FMath::RoundToInt(NodeParam(TEXT("eyeOfStormCore"),TEXT("spireChillStacks"),4.f)),0,15);
        }
    }

    C.ChillSeconds+=ChillDurationBonus;
    C.PendantChillSeconds+=ChillDurationBonus;
    ColdSteelSpellCrafting::ApplyCooldownMultipliers(C.Cooldown,CooldownReduction,SetEffect(TEXT("cooldown")),
        Rune.SkillCooldown*Rune.MagicCooldown);
    ApplySpellCastSpeed(C.CastSpeed);
    return C;
}
bool UColdSteelStatusModel::BeginBlizzardCast(const FBlizzardCast& Spell)
{
    if(Current.bBlizzardReserved||BlizzardCooldown()>0||!CanSpendMana(Spell.ManaCost)||(Spell.bRequiresStaff&&!HasEquippedStaff()))return false;
    SyncRuntime();auto P=Snapshot();const float Before=P.Mana;
    if(!HasInfiniteMana())P.Mana-=Spell.ManaCost;
    const float Paid=Before-P.Mana;
    P.bBlizzardReserved=true;P.BlizzardReservedMana=Paid;
    P.BlizzardCooldown=P.BlizzardCooldownDuration=HasNoAbilityCooldown()?0.f:Spell.Cooldown;
    const bool bOk=CommitState(MoveTemp(P));
    if(bOk)ArmStaffCrownManaRefund(Paid);
    return bOk;
}
bool UColdSteelStatusModel::CommitBlizzardRelease()
{
    if(!Current.bBlizzardReserved)return false;
    SyncRuntime();auto P=Snapshot();P.bBlizzardReserved=false;P.BlizzardReservedMana=0;
    const bool Released=CommitState(MoveTemp(P));
    if(Released)NotifyMagicReleased();return Released;
}
bool UColdSteelStatusModel::ApplyBlizzardHit(APawn* Shooter,AActor* Target,const FBlizzardCast& Spell,FBlizzardRewards& Batch,bool* bOutCritical,bool* bOutFreezeOrKill)
{
    if(bOutCritical)*bOutCritical=false;
    if(bOutFreezeOrKill)*bOutFreezeOrKill=false;
    if(UnknownSpell::IsCaster(Shooter))
    {
        const bool Applied=UnknownSpell::Hit(Shooter,Target,Spell.Damage,Spell.CriticalChance,Spell.CriticalDamageBonus,
            Spell.MagicDamageBonus,Spell.MagicPenetration,UBlizzardDamage::StaticClass());
        if(Applied)UCombatStatusFormula::GetOrAdd(Target)->AddChill(Spell.ChillStacks,Spell.ChillSeconds,Spell.bRefreshChillDuration);
        if(Applied)++Batch.Hits;
        return Applied;
    }
    auto* Combat=IsValid(Target)?Target->FindComponentByClass<UMonsterCombatComponent>():nullptr;
    if(!Shooter||!Shooter->IsPlayerControlled()||!Shooter->HasAuthority()||Target==Shooter||!Combat||Combat->IsDead()||HolyLightTargets::IsFriendly(Target))return false;
    const auto* PreStatus=Target->FindComponentByClass<UCombatStatusFormula>();
    const bool bWasFrozen=PreStatus&&PreStatus->IsFrozen();
    const int32 PreChill=PreStatus?PreStatus->ChillCount():0;
    const bool bHypothermia=Spell.HypothermiaMinChill>0&&(bWasFrozen||PreChill>=Spell.HypothermiaMinChill);
    float HitDamage=Spell.Damage;
    if(bHypothermia&&Spell.HypothermiaDamageBonus>0.f)
    {
        const float Mul=1.f+Spell.HypothermiaDamageBonus*(bWasFrozen?Spell.HypothermiaFrozenMultiplier:1.f);
        HitDamage=FMath::FloorToFloat(HitDamage*Mul);
    }
    const float BonusToughness=bHypothermia?Spell.HypothermiaToughness:0.f;

    TGuardValue<FTrainingHit*> TrainingScope(ActiveTrainingHit,nullptr);
    TGuardValue<FFireballRewards*> RewardScope(ActiveFireballRewards,nullptr);
    bool Critical=false;
    const CombatFormulaRuntime::MagicHit Context{Spell.CriticalChance,Spell.CriticalDamageBonus,Spell.MagicPenetration,Spell.MagicDamageBonus,&Critical,false};
    TGuardValue<const CombatFormulaRuntime::MagicHit*> MagicScope(CombatFormulaRuntime::ActiveMagicHit,&Context);
    auto Deal=[&](){return UGameplayStatics::ApplyDamage(Target,HitDamage,Shooter->GetController(),Shooter,UBlizzardDamage::StaticClass());};
    const float Applied=(BonusToughness>0.f||Spell.ToughnessScale>1.001f)?Combat->ApplyHitWithToughnessScale(Spell.ToughnessScale,Deal,-1.f,BonusToughness):Deal();
    if(Applied<=0)return false;
    if(bOutCritical)*bOutCritical=Critical;

    bool bNewlyFrozen=false;
    if(!Combat->IsDead())if(auto* Status=UCombatStatusFormula::GetOrAdd(Target))
    {
        Status->AddChill(Spell.ChillStacks,Spell.ChillSeconds,Spell.bRefreshChillDuration);
        if(Spell.PendantChillSlow>0)Status->AddChill(1,Spell.PendantChillSeconds,Spell.bRefreshChillDuration);
        if(bHypothermia&&Spell.HypothermiaWeaknessStacks>0)Status->AddWeakness(Spell.HypothermiaWeaknessStacks);
        bNewlyFrozen=!bWasFrozen&&Status->IsFrozen();
    }
    if(bOutFreezeOrKill)*bOutFreezeOrKill=(Combat->IsDead()||bNewlyFrozen);

    ColdSteelSpellFeedback::NotifyHit(Shooter,Target,Applied,*Combat,Critical,true,EStaffSpellElement::Ice);
    if(!Target->ActorHasTag(TEXT("Summoned"))&&!Target->ActorHasTag(TEXT("NoSkillTraining")))
    {
        ColdSteelSpellRewards::RecordTrainingHit(Batch,*Combat,Critical);
    }
    return true;
}
bool UColdSteelStatusModel::ApplyBlizzardHailBurst(APawn* Shooter,AActor* PrimaryTarget,const FVector& Origin,const FBlizzardCast& Spell,FBlizzardRewards& Batch,int32& OutFreezeOrKillCount)
{
    OutFreezeOrKillCount=0;
    if(!Shooter||!Shooter->IsPlayerControlled()||!Shooter->HasAuthority()||Spell.HailBurstDamageRatio<=0.f||Spell.HailBurstRadiusCM<=0.f)return false;
    UWorld* World=Shooter->GetWorld();if(!World)return false;
    const float BurstDamage=FMath::FloorToFloat(Spell.Damage*Spell.HailBurstDamageRatio);
    if(BurstDamage<=0.f)return false;
    FCollisionObjectQueryParams Objects;Objects.AddObjectTypesToQuery(ECC_Pawn);Objects.AddObjectTypesToQuery(ECC_WorldDynamic);Objects.AddObjectTypesToQuery(ECC_PhysicsBody);
    FCollisionQueryParams Query(SCENE_QUERY_STAT(BlizzardHailBurst),false,Shooter);
    TArray<FOverlapResult> Overlaps;
    World->OverlapMultiByObjectType(Overlaps,Origin,FQuat::Identity,Objects,FCollisionShape::MakeSphere(Spell.HailBurstRadiusCM),Query);
    TSet<AActor*> Seen;bool bHitAny=false;
    for(const auto& O:Overlaps)
    {
        AActor* Target=O.GetActor();
        if(!IsValid(Target)||Target==Shooter||Target==PrimaryTarget||Seen.Contains(Target))continue;
        Seen.Add(Target);
        auto* Combat=Target->FindComponentByClass<UMonsterCombatComponent>();
        if(!Combat||Combat->IsDead()||RangedAttackQuery::IsFriendlyUnit(Shooter,Target))continue;
        const auto* PreStatus=Target->FindComponentByClass<UCombatStatusFormula>();
        const bool bWasFrozen=PreStatus&&PreStatus->IsFrozen();
        TGuardValue<FTrainingHit*> TrainingScope(ActiveTrainingHit,nullptr);
        TGuardValue<FFireballRewards*> RewardScope(ActiveFireballRewards,nullptr);
        bool Critical=false;
        const CombatFormulaRuntime::MagicHit Context{0.f,Spell.CriticalDamageBonus,Spell.MagicPenetration,Spell.MagicDamageBonus,&Critical,false};
        TGuardValue<const CombatFormulaRuntime::MagicHit*> MagicScope(CombatFormulaRuntime::ActiveMagicHit,&Context);
        const float Applied=UGameplayStatics::ApplyDamage(Target,BurstDamage,Shooter->GetController(),Shooter,UBlizzardDamage::StaticClass());
        if(Applied<=0.f)continue;
        bHitAny=true;
        bool bNewlyFrozen=false;
        if(!Combat->IsDead()&&Spell.HailBurstChillStacks>0)
            if(auto* Status=UCombatStatusFormula::GetOrAdd(Target))
            {
                Status->AddChill(Spell.HailBurstChillStacks,Spell.ChillSeconds,Spell.bRefreshChillDuration);
                bNewlyFrozen=!bWasFrozen&&Status->IsFrozen();
            }
        if(Combat->IsDead()||bNewlyFrozen)++OutFreezeOrKillCount;
        ColdSteelSpellFeedback::NotifyHit(Shooter,Target,Applied,*Combat,false,true,EStaffSpellElement::Ice);
        if(!Target->ActorHasTag(TEXT("Summoned"))&&!Target->ActorHasTag(TEXT("NoSkillTraining")))
            ColdSteelSpellRewards::RecordTrainingHit(Batch,*Combat,false);
    }
    return bHitAny;
}
int32 UColdSteelStatusModel::ApplyBlizzardSpireStrike(APawn* Shooter,const FVector& ImpactPoint,const FBlizzardCast& Spell,FBlizzardRewards& Batch,int32& OutFreezeOrKillCount)
{
    OutFreezeOrKillCount=0;
    if(!Shooter||!Shooter->IsPlayerControlled()||!Shooter->HasAuthority()||!Spell.bEyeOfStormCore||Spell.SpireRadiusCM<=0.f)return 0;
    UWorld* World=Shooter->GetWorld();if(!World)return 0;
    FCollisionObjectQueryParams Objects;Objects.AddObjectTypesToQuery(ECC_Pawn);Objects.AddObjectTypesToQuery(ECC_WorldDynamic);Objects.AddObjectTypesToQuery(ECC_PhysicsBody);
    FCollisionQueryParams Query(SCENE_QUERY_STAT(BlizzardSpireStrike),false,Shooter);
    TArray<FOverlapResult> Overlaps;
    World->OverlapMultiByObjectType(Overlaps,ImpactPoint+FVector(0,0,90.f),FQuat::Identity,Objects,FCollisionShape::MakeSphere(Spell.SpireRadiusCM),Query);
    TSet<AActor*> Seen;int32 HitCount=0;
    for(const auto& O:Overlaps)
    {
        AActor* Target=O.GetActor();
        if(!IsValid(Target)||Target==Shooter||Seen.Contains(Target))continue;
        Seen.Add(Target);
        auto* Combat=Target->FindComponentByClass<UMonsterCombatComponent>();
        if(!Combat||Combat->IsDead()||RangedAttackQuery::IsFriendlyUnit(Shooter,Target))continue;
        const auto* PreStatus=Target->FindComponentByClass<UCombatStatusFormula>();
        const bool bWasFrozen=PreStatus&&PreStatus->IsFrozen();
        const float Ratio=bWasFrozen?Spell.SpireFrozenDamageRatio:Spell.SpireDamageRatio;
        const float SpireDamage=FMath::FloorToFloat(Spell.Damage*Ratio);
        if(SpireDamage<=0.f)continue;
        TGuardValue<FTrainingHit*> TrainingScope(ActiveTrainingHit,nullptr);
        TGuardValue<FFireballRewards*> RewardScope(ActiveFireballRewards,nullptr);
        bool Critical=false;
        const CombatFormulaRuntime::MagicHit Context{Spell.CriticalChance,Spell.CriticalDamageBonus,Spell.MagicPenetration,Spell.MagicDamageBonus,&Critical,false};
        TGuardValue<const CombatFormulaRuntime::MagicHit*> MagicScope(CombatFormulaRuntime::ActiveMagicHit,&Context);
        auto Deal=[&](){return UGameplayStatics::ApplyDamage(Target,SpireDamage,Shooter->GetController(),Shooter,UBlizzardDamage::StaticClass());};
        const float Applied=(Spell.SpireToughness>0.f||Spell.ToughnessScale>1.001f)?Combat->ApplyHitWithToughnessScale(Spell.ToughnessScale,Deal,-1.f,Spell.SpireToughness):Deal();
        if(Applied<=0.f)continue;
        ++HitCount;
        bool bNewlyFrozen=false;
        if(!Combat->IsDead())
            if(auto* Status=UCombatStatusFormula::GetOrAdd(Target))
            {
                if(Spell.SpireChillStacks>0)Status->AddChill(Spell.SpireChillStacks,Spell.ChillSeconds,Spell.bRefreshChillDuration);
                if(Spell.HypothermiaWeaknessStacks>0&&(bWasFrozen||Status->ChillCount()>=Spell.HypothermiaMinChill))
                    Status->AddWeakness(Spell.HypothermiaWeaknessStacks);
                bNewlyFrozen=!bWasFrozen&&Status->IsFrozen();
            }
        if(Combat->IsDead()||bNewlyFrozen)++OutFreezeOrKillCount;
        ColdSteelSpellFeedback::NotifyHit(Shooter,Target,Applied,*Combat,Critical,true,EStaffSpellElement::Ice);
        if(!Target->ActorHasTag(TEXT("Summoned"))&&!Target->ActorHasTag(TEXT("NoSkillTraining")))
            ColdSteelSpellRewards::RecordTrainingHit(Batch,*Combat,Critical);
    }
    return HitCount;
}
void UColdSteelStatusModel::ApplyBlizzardReflux(float CooldownSeconds,float ManaAmount)
{
    if(CooldownSeconds<=0.f&&ManaAmount<=0.f)return;
    if(CooldownSeconds>0.f&&!HasNoAbilityCooldown())
    {
        SyncRuntime();auto P=Snapshot();
        const float BeforeCd=P.BlizzardCooldown;
        if(!P.bBlizzardReserved&&BeforeCd>0.f)
        {
            const float FloorCd=FMath::Min(BeforeCd,4.f);
            P.BlizzardCooldown=FMath::Max(FloorCd,BeforeCd-CooldownSeconds);
            if(P.BlizzardCooldown<BeforeCd)
            {
                ++CooldownReductionRevisions.FindOrAdd(TEXT("blizzard"));
                StageTraining(MoveTemp(P));
            }
        }
    }
    if(ManaAmount>0.f&&!HasInfiniteMana())
        if(auto* Pawn=RuntimePawn();Pawn&&Pawn->HasAuthority())
            RestoreMagicCrystalResources(Pawn,0.f,ManaAmount);
}
void UColdSteelStatusModel::FinishBlizzardCast(const FBlizzardRewards& Batch)
{
    if(Batch.Hits<=0)return;
    SyncRuntime();auto P=Snapshot();const auto& T=BlizzardSkill.Blizzard;
    ColdSteelSpellRewards::AccumulateHitKillTraining(P,BlizzardSkill,T,Batch.Hits,Batch.Kills,Batch.bMultiHit);
    ColdSteelSpellRewards::AccumulateCriticalTraining(P,CriticalStrikeSkill,Batch.CriticalHits,Batch.CriticalKills);
    StageTraining(MoveTemp(P));
}
