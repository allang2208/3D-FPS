#include "ColdSteelSpellRewards.h"
#include "../Weapons/Bow/EclipseBowMark.h"
#include "ColdSteelSpellCrafting.h"
#include "ColdSteelSpellFeedback.h"
#include "../Monsters/UnknownSpellCombat.h"
#include "../Combat/RangedAttackQuery.h"
#include "FPSIceWall.h"
#include "../UI/ColdSteelStatusModel.h"
#include "../UI/ColdSteelEnhancementSystem.h"
#include "../Combat/CombatFormulaRuntime.h"
#include "../Weapons/MeleeWeaponStats.h"
#include "../Combat/CombatStatusFormula.h"
#include "../Monsters/MonsterCombatComponent.h"
#include "../FPSGAMECharacter.h"
#include "ColdSteelSkillRules.h"
#include "ColdSteelSkillTree.h"
#include "FireMagicArea.h"
#include "IceSpikeDamage.h"
#include "FPSMagicPreview.h"
#include "Engine/GameInstance.h"
#include "Engine/OverlapResult.h"
#include "Engine/World.h"
#include "Kismet/GameplayStatics.h"
#include "Particles/ParticleSystem.h"

FColdSteelSkillProgress UColdSteelStatusModel::IceSpikeProgress() const
{return Current.Skills.FindRef(IceSpikeSkill.Id);}

FIceSpikeCast UColdSteelStatusModel::IceSpikeStats(int32 AtLevel,bool bApplySpecs) const
{
    const int32 L=FMath::Clamp(AtLevel<0?IceSpikeProgress().Level:AtLevel,1,IceSpikeSkill.MaxLevel);
    const auto& T=IceSpikeSkill.IceSpike;FIceSpikeCast C;
    C.DamageBase=T.DamageBase+L*T.DamagePerLevel;
    C.MagicMultiplier=T.MagicBase+L*T.MagicPerLevel;
    C.MagicContribution=Derived(TEXT("matk"))*C.MagicMultiplier;
    C.Count=T.CountBase+(L-1)/T.CountLevelStep;
    // The base cooldown shortens with level on the fireball's curve.
    const float Growth=float(L-1)/FMath::Max(1,IceSpikeSkill.MaxLevel-1);
    C.Cooldown=FMath::Max(T.MinimumCooldown,FMath::Lerp(T.Cooldown,T.MinimumCooldown,Growth));
    C.HoverDuration=T.HoverDuration;
    C.Speed=T.Speed*T.UnitsToCM;C.Range=T.Range*T.UnitsToCM;
    C.Gravity=T.Gravity*FPSMagicPreview::GravityScale();
    C.CriticalChance=Derived(TEXT("crit"));C.CriticalDamageBonus=CriticalStrikeEffect().CriticalDamageBonus;
    const auto Rune=ColdSteelMelee::EquippedModifiers(this);
    C.MagicDamageBonus=(1+SetEffect(TEXT("magicDamage")))*Rune.MagicDamage-1;
    double DamageFactor=1,CooldownReduction=0;
    float ChillDurationBonus=0.f;
    const int32 Chain=ColdSteelSpellCrafting::ChainSpellStacks(RuntimePawn());
    // Only the active staff contributes spell crafting. The immutable cast survives weapon swaps.
    if(const auto* Item=Equipped();Item&&ColdSteelInventory::Text(*Item,TEXT("weaponType"))==TEXT("staff"))
        if(auto* E=GetGameInstance()->GetSubsystem<UColdSteelEnhancementSystem>())
        {
            auto Craft=[&](const TCHAR* Key){return E->CraftEffect(*Item,Key);};
            C.ToughnessScale=1.f+float(FMath::Max(0.,Craft(TEXT("iceToughnessPercent"))));
            ChillDurationBonus=float(FMath::Max(0.,Craft(TEXT("iceChillDurationBonusSec"))));
            ColdSteelSpellCrafting::ApplyCriticalStats(C,*E,*Item,Chain);
            CooldownReduction=Craft(TEXT("magicCooldownPercent"));
            C.Range*=1+Craft(TEXT("magicRangePercent"));C.CastSpeed=FMath::Max(.1f,float(1+Craft(TEXT("castSpeedPercent"))));
            DamageFactor+=Craft(TEXT("magicDamagePercent"));
            ColdSteelSpellCrafting::ApplyChainAndCastHaste(C,*E,*Item);
            C.ChillSlow=Craft(TEXT("iceChillSlowPercent"))>0?CombatChill::SlowPerStack:0.f;C.ChillDuration=E->CraftEffect(*Item,TEXT("iceChillDuration"),3000)/1000;
            DamageFactor+=Craft(TEXT("iceDamagePercent"));
            DamageFactor*=1+Chain*Craft(TEXT("chainSpellDamagePercent"));
        }
    C.Range*=float(MagicRangeMultiplier());
    if(bApplySpecs)
    {
        const auto* Spec=ColdSteelSkillTree::FindSpec(TEXT("iceSpike"));
        auto NodeParam=[Spec](FName NodeId,const TCHAR* Key,float Default)
        {
            const auto* N=Spec?Spec->Find(NodeId):nullptr;
            return N?N->Param(Key,Default):Default;
        };

        // 1. Frost line: 寒芒刺骨 (chill stacks/duration/refresh) & 脆冰碎裂 (per-chill bonus + frozen pen & splash)
        const int32 FrostRank=SpecRank(TEXT("iceSpike"),TEXT("frostbite"));
        if(FrostRank>0)
        {
            const int32 Stacks=FrostRank>=3?FMath::RoundToInt(NodeParam(TEXT("frostbite"),TEXT("stacksRank3"),2.f))
                :FrostRank==2?FMath::RoundToInt(NodeParam(TEXT("frostbite"),TEXT("stacksRank2"),1.f))
                :FMath::RoundToInt(NodeParam(TEXT("frostbite"),TEXT("stacksRank1"),1.f));
            const float Dur=FrostRank>=3?NodeParam(TEXT("frostbite"),TEXT("durationRank3"),5.f)
                :FrostRank==2?NodeParam(TEXT("frostbite"),TEXT("durationRank2"),4.5f)
                :NodeParam(TEXT("frostbite"),TEXT("durationRank1"),3.5f);
            C.ChillStacks=FMath::Max(C.ChillStacks,Stacks);
            C.ChillSlow=CombatChill::SlowPerStack;
            C.ChillDuration=FMath::Max(C.ChillDuration,Dur);
            if(FrostRank>=FMath::RoundToInt(NodeParam(TEXT("frostbite"),TEXT("refreshMinRank"),2.f)))
                C.bRefreshChillDuration=true;
        }
        const int32 BrittleRank=SpecRank(TEXT("iceSpike"),TEXT("brittleShatter"));
        if(BrittleRank>0)
        {
            const float PerStackPct=BrittleRank>=3?NodeParam(TEXT("brittleShatter"),TEXT("bonusPerStackRank3"),3.5f)
                :BrittleRank==2?NodeParam(TEXT("brittleShatter"),TEXT("bonusPerStackRank2"),2.5f)
                :NodeParam(TEXT("brittleShatter"),TEXT("bonusPerStackRank1"),1.5f);
            C.BrittleBonusPerStack=FMath::Clamp(PerStackPct/100.f,0.f,.2f);
            C.BrittleChillCap=FMath::Clamp(FMath::RoundToInt(NodeParam(TEXT("brittleShatter"),TEXT("chillCap"),15.f)),1,40);
            const float PenPct=BrittleRank>=3?NodeParam(TEXT("brittleShatter"),TEXT("frozenPenRank3"),45.f)
                :BrittleRank==2?NodeParam(TEXT("brittleShatter"),TEXT("frozenPenRank2"),35.f)
                :NodeParam(TEXT("brittleShatter"),TEXT("frozenPenRank1"),25.f);
            C.FrozenMagicPen=FMath::Clamp(PenPct/100.f,0.f,.90f);
            C.FrozenSplashRadiusCM=FMath::Max(50.f,NodeParam(TEXT("brittleShatter"),TEXT("splashRadiusMeters"),2.5f)*100.f);
            const float SplashPct=BrittleRank>=3?NodeParam(TEXT("brittleShatter"),TEXT("splashRank3"),60.f)
                :BrittleRank==2?NodeParam(TEXT("brittleShatter"),TEXT("splashRank2"),45.f)
                :NodeParam(TEXT("brittleShatter"),TEXT("splashRank1"),30.f);
            C.FrozenSplashRatio=FMath::Clamp(SplashPct/100.f,0.f,1.5f);
        }

        // 2. Volley line: 倍凝冰棱 (+count & +castSpeed) & 贯体穿刺 (living target pierce)
        const int32 ExtraRank=SpecRank(TEXT("iceSpike"),TEXT("extraShards"));
        if(ExtraRank>0)
        {
            C.Count+=FMath::RoundToInt(SpecStat(TEXT("iceSpike"),TEXT("extraCount")));
            const float SpeedAdd=ExtraRank*NodeParam(TEXT("extraShards"),TEXT("castSpeedPercentPerRank"),10.f)/100.f;
            C.CastSpeed*=1.f+SpeedAdd;
        }
        const int32 PierceRank=SpecRank(TEXT("iceSpike"),TEXT("piercingVolley"));
        if(PierceRank>0)
        {
            C.PierceCount=FMath::Clamp(FMath::RoundToInt(SpecStat(TEXT("iceSpike"),TEXT("pierceCount"))),1,6);
            const float KeepPct=PierceRank>=2?NodeParam(TEXT("piercingVolley"),TEXT("damageKeepRank2"),85.f)
                :NodeParam(TEXT("piercingVolley"),TEXT("damageKeepRank1"),75.f);
            C.PierceDamageRatio=FMath::Clamp(KeepPct/100.f,.1f,1.f);
        }

        // 3. Sniper line: 极速平射 (+speed, +range, -gravity) & 凛心点穴 (headshot crit dmg + toughness + refund)
        const int32 RailRank=SpecRank(TEXT("iceSpike"),TEXT("glacialRail"));
        if(RailRank>0)
        {
            C.Speed*=1.f+SpecStat(TEXT("iceSpike"),TEXT("speedPercent"))/100.f;
            C.Range+=RailRank*NodeParam(TEXT("glacialRail"),TEXT("rangeMetersPerRank"),6.f)*100.f;
            const float GravCut=FMath::Clamp(RailRank*NodeParam(TEXT("glacialRail"),TEXT("gravityReductionPercentPerRank"),25.f)/100.f,0.f,1.f);
            C.Gravity*=1.f-GravCut;
        }
        const int32 DeadeyeRank=SpecRank(TEXT("iceSpike"),TEXT("deadeyeFrost"));
        if(DeadeyeRank>0)
        {
            const float CritDmgPct=DeadeyeRank>=2?NodeParam(TEXT("deadeyeFrost"),TEXT("critDamageRank2"),45.f)
                :NodeParam(TEXT("deadeyeFrost"),TEXT("critDamageRank1"),25.f);
            C.HeadshotCritDamageBonus=FMath::Max(0.f,CritDmgPct/100.f);
            C.HeadshotToughness=DeadeyeRank>=2?NodeParam(TEXT("deadeyeFrost"),TEXT("toughnessRank2"),120.f)
                :NodeParam(TEXT("deadeyeFrost"),TEXT("toughnessRank1"),70.f);
            C.HeadshotCooldownRefund=DeadeyeRank>=2?NodeParam(TEXT("deadeyeFrost"),TEXT("cooldownRefundRank2"),2.5f)
                :NodeParam(TEXT("deadeyeFrost"),TEXT("cooldownRefundRank1"),1.5f);
            C.HeadshotManaRefund=DeadeyeRank>=2?NodeParam(TEXT("deadeyeFrost"),TEXT("manaRefundRank2"),20.f)
                :NodeParam(TEXT("deadeyeFrost"),TEXT("manaRefundRank1"),12.f);
        }

        // 4. Capstone core: 极冰贯星 (hold aim preview 1.2s -> fuse all spikes into piercing colossal Glacial Lance)
        if(SpecRank(TEXT("iceSpike"),TEXT("glacialLanceCore"))>0)
        {
            C.bGlacialLanceCore=true;
            C.GlacialLanceChargeSeconds=FMath::Clamp(NodeParam(TEXT("glacialLanceCore"),TEXT("chargeSeconds"),1.2f),.4f,4.f);
            C.GlacialLanceDamageMultiplier=FMath::Clamp(NodeParam(TEXT("glacialLanceCore"),TEXT("damagePercent"),125.f)/100.f,.5f,3.f);
            C.GlacialLanceSpeed=FMath::Max(C.Speed,NodeParam(TEXT("glacialLanceCore"),TEXT("speedMeters"),45.f)*100.f);
            C.GlacialLanceMinRange=FMath::Max(C.Range,NodeParam(TEXT("glacialLanceCore"),TEXT("minRangeMeters"),36.f)*100.f);
            C.GlacialLanceToughness=FMath::Max(0.f,NodeParam(TEXT("glacialLanceCore"),TEXT("toughness"),320.f));
            C.GlacialLanceChillStacks=FMath::Clamp(FMath::RoundToInt(NodeParam(TEXT("glacialLanceCore"),TEXT("chillStacks"),8.f)),1,20);
            C.GlacialLanceHeadshotFreezeSeconds=FMath::Max(0.f,NodeParam(TEXT("glacialLanceCore"),TEXT("headshotFreezeSeconds"),1.8f));
        }
    }
    C.ChillDuration+=ChillDurationBonus;
    C.Count=FMath::Clamp(C.Count,1,32);
    // The wand hook multiplies every magic spell, so the two spells stay on one damage factor.
    C.Damage=FMath::FloorToFloat(FMath::FloorToDouble(C.DamageBase+C.MagicContribution)*DamageFactor*MagicImplementMultiplier());
    C.ManaCost=SpellManaCost(TEXT("iceSpike"),L);
    ColdSteelSpellCrafting::ApplyCooldownMultipliers(C.Cooldown,CooldownReduction,SetEffect(TEXT("cooldown")),
        Rune.SkillCooldown*Rune.MagicCooldown);
    ApplySpellCastSpeed(C.CastSpeed);
    return C;
}

bool UColdSteelStatusModel::BeginIceSpikeCast(const FIceSpikeCast& Cast)
{
    if(Current.bIceSpikeReserved||IceSpikeCooldown()>0){Message=TEXT("冰锥尚未就绪");return false;}
    if(!CanSpendMana(Cast.ManaCost)){Message=TEXT("魔法不足");return false;}
    SyncRuntime();auto P=Snapshot();const float Paid=HasInfiniteMana()?0.f:Cast.ManaCost;if(Paid>0.f)P.Mana-=Paid;
    P.bIceSpikeReserved=true;P.IceSpikeCooldown=HasNoAbilityCooldown()?0.f:Cast.Cooldown;
    P.IceSpikeCooldownDuration=P.IceSpikeCooldown;
    const bool bOk=CommitState(P);
    if(bOk)ArmStaffCrownManaRefund(Paid);
    return bOk;
}

void UColdSteelStatusModel::ApplyIceSpikeHit(APawn* Shooter,const FHitResult& Hit,const FIceSpikeCast& Cast,FIceSpikeRewards& Batch,FEclipseBowShot* EclipseShot,float DamageMultiplier,bool bGlacialLance)
{
    const bool bHeadshot=ColdSteelSkills::IsCriticalHit(Hit);
    if(UnknownSpell::IsCaster(Shooter))
    {
        const float ScaledDamage=FMath::FloorToFloat(Cast.Damage*FMath::Max(.05f,DamageMultiplier));
        const bool Applied=UnknownSpell::Hit(Shooter,Hit.GetActor(),ScaledDamage,Cast.CriticalChance,Cast.CriticalDamageBonus,
            Cast.MagicDamageBonus,Cast.MagicPenetration,UIceSpikeDamage::StaticClass(),bHeadshot);
        const int32 ChillAdd=Cast.ChillStacks>0?Cast.ChillStacks:(Cast.ChillSlow>0?1:0);
        if(Applied&&ChillAdd>0)UCombatStatusFormula::GetOrAdd(Hit.GetActor())->AddChill(ChillAdd,Cast.ChillDuration,Cast.bRefreshChillDuration);
        if(Applied)++Batch.Hits;
        return;
    }
    AActor* Target=Hit.GetActor();
    if(auto* Wall=::Cast<AFPSIceWall>(Target);Wall&&Shooter&&Shooter->IsPlayerControlled()&&Shooter->HasAuthority())
    {
        const float WallDmg=FMath::FloorToFloat(Cast.Damage*FMath::Max(.05f,DamageMultiplier));
        UGameplayStatics::ApplyPointDamage(Wall,WallDmg,(Hit.TraceEnd-Hit.TraceStart).GetSafeNormal(),Hit,Shooter->GetController(),Shooter,UIceSpikeDamage::StaticClass());
        return;
    }
    auto* Combat=IsValid(Target)?Target->FindComponentByClass<UMonsterCombatComponent>():nullptr;
    if(!Shooter||!Shooter->IsPlayerControlled()||!Shooter->HasAuthority()||Target==Shooter||!Combat||Combat->IsDead()||RangedAttackQuery::IsFriendlyUnit(Shooter,Target))return;
    const auto* PreStatus=Target->FindComponentByClass<UCombatStatusFormula>();
    const int32 TargetChill=PreStatus?PreStatus->ChillCount():0;
    const bool bTargetFrozen=PreStatus&&PreStatus->IsFrozen();

    float HitDamage=Cast.Damage*FMath::Max(.05f,DamageMultiplier);
    if(Cast.BrittleBonusPerStack>0.f&&TargetChill>0)
        HitDamage*=1.f+FMath::Min(TargetChill,Cast.BrittleChillCap)*Cast.BrittleBonusPerStack;
    HitDamage=FMath::FloorToFloat(HitDamage);

    const float CritDamageBonus=Cast.CriticalDamageBonus+(bHeadshot?Cast.HeadshotCritDamageBonus:0.f);
    const float MagicPen=FMath::Clamp(Cast.MagicPenetration+(bTargetFrozen?Cast.FrozenMagicPen:0.f),0.f,.95f);
    const float BonusToughness=(bGlacialLance?Cast.GlacialLanceToughness:0.f)+(bHeadshot?Cast.HeadshotToughness:0.f);

    FFireballRewards Rewards;Rewards.Victim=Target;TGuardValue<FFireballRewards*> Scope(ActiveFireballRewards,&Rewards);
    bool Critical=false;
    const CombatFormulaRuntime::MagicHit Context{Cast.CriticalChance,CritDamageBonus,MagicPen,Cast.MagicDamageBonus,&Critical,bHeadshot};
    TGuardValue<const CombatFormulaRuntime::MagicHit*> MagicScope(CombatFormulaRuntime::ActiveMagicHit,&Context);
    StarMarrow::FHitRecovery CrystalRecovery(Shooter,Target,Cast.StarMarrow);
    FEclipseBowImpact EclipseImpact(EclipseShot, Target);
    auto Deal=[&](){return UGameplayStatics::ApplyPointDamage(Target,HitDamage,(Hit.TraceEnd-Hit.TraceStart).GetSafeNormal(),Hit,Shooter->GetController(),Shooter,UIceSpikeDamage::StaticClass());};
    const float Applied=(BonusToughness>0.f||Cast.ToughnessScale>1.001f)?Combat->ApplyHitWithToughnessScale(Cast.ToughnessScale,Deal,-1.f,BonusToughness):Deal();
    EclipseImpact.Confirm(Applied);
    CrystalRecovery.Finish(Applied);
    Batch.KillRewards.Append(Rewards.Kills);
    if(Applied<=0)return;
    if(bHeadshot)
    {
        Batch.bAnyHeadshot=true;
        Batch.HeadshotCooldownRefund=FMath::Max(Batch.HeadshotCooldownRefund,Cast.HeadshotCooldownRefund);
        Batch.HeadshotManaRefund=FMath::Max(Batch.HeadshotManaRefund,Cast.HeadshotManaRefund);
    }
    if(!Combat->IsDead())
    {
        auto* Status=UCombatStatusFormula::GetOrAdd(Target);
        const int32 TotalChill=bGlacialLance?FMath::Max(Cast.GlacialLanceChillStacks,Cast.ChillStacks)
            :(Cast.ChillStacks>0?Cast.ChillStacks:(Cast.ChillSlow>0.f?1:0));
        if(TotalChill>0)
            Status->AddChill(TotalChill,bGlacialLance?FMath::Max(5.f,Cast.ChillDuration):Cast.ChillDuration,bGlacialLance||Cast.bRefreshChillDuration);
        if(bGlacialLance&&bHeadshot&&Cast.GlacialLanceHeadshotFreezeSeconds>0.f)
            Status->AddFreeze(Cast.GlacialLanceHeadshotFreezeSeconds);
    }
    // 脆冰碎裂：命中已冻结目标触发 2.5m 霜屑溅射 + 1 层寒冷
    if(bTargetFrozen&&Cast.FrozenSplashRatio>0.f&&Cast.FrozenSplashRadiusCM>0.f&&Shooter->GetWorld())
    {
        const FVector Center=Hit.ImpactPoint.IsNearlyZero()?Target->GetActorLocation():FVector(Hit.ImpactPoint);
        const float SplashDamage=FMath::FloorToFloat(HitDamage*Cast.FrozenSplashRatio);
        if(SplashDamage>0.f)
        {
            FCollisionObjectQueryParams Objects;
            Objects.AddObjectTypesToQuery(ECC_Pawn);Objects.AddObjectTypesToQuery(ECC_WorldDynamic);Objects.AddObjectTypesToQuery(ECC_PhysicsBody);
            FCollisionQueryParams Query(SCENE_QUERY_STAT(IceSpikeBrittleSplash),false,Shooter);
            TArray<FOverlapResult> Overlaps;
            Shooter->GetWorld()->OverlapMultiByObjectType(Overlaps,Center,FQuat::Identity,Objects,FCollisionShape::MakeSphere(Cast.FrozenSplashRadiusCM),Query);
            TSet<AActor*> Seen;Seen.Add(Target);Seen.Add(Shooter);
            for(const auto& O:Overlaps)
            {
                AActor* Other=O.GetActor();if(!IsValid(Other)||Seen.Contains(Other))continue;Seen.Add(Other);
                auto* OtherCombat=Other->FindComponentByClass<UMonsterCombatComponent>();
                if(!OtherCombat||OtherCombat->IsDead()||RangedAttackQuery::IsFriendlyUnit(Shooter,Other))continue;
                FHitResult WallBlock;
                if(FireMagic::TraceSurface(Shooter,Center+FVector(0,0,20.f),Other->GetActorLocation()+FVector(0,0,40.f),WallBlock,true))continue;
                FFireballRewards SplashRewards;SplashRewards.Victim=Other;TGuardValue<FFireballRewards*> SplashScope(ActiveFireballRewards,&SplashRewards);
                bool SplashCrit=false;
                const CombatFormulaRuntime::MagicHit SplashContext{Cast.CriticalChance,Cast.CriticalDamageBonus,Cast.MagicPenetration,Cast.MagicDamageBonus,&SplashCrit,false};
                TGuardValue<const CombatFormulaRuntime::MagicHit*> SplashMagic(CombatFormulaRuntime::ActiveMagicHit,&SplashContext);
                const float SplashApplied=UGameplayStatics::ApplyDamage(Other,SplashDamage,Shooter->GetController(),Shooter,UIceSpikeDamage::StaticClass());
                Batch.KillRewards.Append(SplashRewards.Kills);
                if(SplashApplied>0.f)
                {
                    if(!OtherCombat->IsDead())UCombatStatusFormula::GetOrAdd(Other)->AddChill(1,3.5f,false);
                    ColdSteelSpellFeedback::NotifyHit(Shooter,Other,SplashApplied,*OtherCombat,SplashCrit,true,EStaffSpellElement::Ice);
                }
            }
        }
        if(Shooter->GetNetMode()!=NM_DedicatedServer)
            if(auto* FX=LoadObject<UParticleSystem>(nullptr,TEXT("/Game/Skills/IceSpike/P_IceSpikeImpact.P_IceSpikeImpact")))
                UGameplayStatics::SpawnEmitterAtLocation(Shooter->GetWorld(),FX,Center,FRotator::ZeroRotator,FVector(1.05f),true,EPSCPoolMethod::AutoRelease);
    }
    ColdSteelSpellFeedback::NotifyHit(Shooter,Target,Applied,*Combat,Critical,true,EStaffSpellElement::Ice);
    if(Target->ActorHasTag(TEXT("Summoned"))||Target->ActorHasTag(TEXT("NoSkillTraining")))return;
    ColdSteelSpellRewards::RecordTrainingHit(Batch,*Combat,Critical);
}

void UColdSteelStatusModel::FinishIceSpikeCast(const FIceSpikeRewards& Batch,bool bElementalArrow)
{
    if(!bElementalArrow&&!Current.bIceSpikeReserved)return;
    SyncRuntime();auto P=Snapshot();if(!bElementalArrow)P.bIceSpikeReserved=false;
    if(!bElementalArrow&&Batch.bAnyHeadshot&&Batch.HeadshotCooldownRefund>0.f&&!HasNoAbilityCooldown())
    {
        const float BeforeCd=P.IceSpikeCooldown;
        P.IceSpikeCooldown=FMath::Max(0.f,P.IceSpikeCooldown-Batch.HeadshotCooldownRefund);
        if(P.IceSpikeCooldown<BeforeCd)++CooldownReductionRevisions.FindOrAdd(TEXT("iceSpike"));
    }
    if(bElementalArrow)StageElementalArrowTraining(P,Batch.Hits,Batch.Kills);
    const auto& T=IceSpikeSkill.IceSpike;
    ColdSteelSpellRewards::AccumulateHitKillTraining(P,IceSpikeSkill,T,Batch.Hits,Batch.Kills,Batch.Hits>=2);
    ColdSteelSpellRewards::AccumulateCriticalTraining(P,CriticalStrikeSkill,Batch.CriticalHits,Batch.CriticalKills);
    ColdSteelSpellRewards::AccumulateKillExperience(P,Batch.KillRewards,*this);
    if(StageTraining(MoveTemp(P)))for(const auto& K:Batch.KillRewards)RewardedVictims.Add(K.Key);
    if(!bElementalArrow&&Batch.bAnyHeadshot&&Batch.HeadshotManaRefund>0.f&&!HasInfiniteMana())
        if(auto* Pawn=RuntimePawn();Pawn&&Pawn->HasAuthority())
            RestoreMagicCrystalResources(Pawn,0.f,Batch.HeadshotManaRefund);
}
