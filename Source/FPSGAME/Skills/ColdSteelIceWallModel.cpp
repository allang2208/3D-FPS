#include "../UI/ColdSteelStatusModel.h"
#include "IceSpikeDamage.h"
#include "../Monsters/UnknownSpellCombat.h"
#include "../UI/ColdSteelEnhancementSystem.h"
#include "ColdSteelSpellRewards.h"
#include "ColdSteelSpellFeedback.h"
#include "ColdSteelSpellCrafting.h"
#include "../Combat/CombatStatusFormula.h"
#include "../Monsters/MonsterCombatComponent.h"
#include "../Weapons/MeleeWeaponStats.h"
#include "../Weapons/StarMarrowComponent.h"
#include "../FPSGAMECharacter.h"
#include "ColdSteelSkillRules.h"
#include "ColdSteelSkillTree.h"
#include "FireMagicArea.h"
#include "IceWallPlacement.h"
#include "Components/PrimitiveComponent.h"
#include "Components/CapsuleComponent.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"
#include "Engine/OverlapResult.h"
#include "GameFramework/Character.h"
#include "Kismet/GameplayStatics.h"

FColdSteelSkillProgress UColdSteelStatusModel::IceWallProgress() const
{return Current.Skills.FindRef(IceWallSkill.Id);}

FIceWallCast UColdSteelStatusModel::IceWallStats(int32 AtLevel,bool bApplySpecs) const
{
    const int32 L=FMath::Clamp(AtLevel<0?IceWallProgress().Level:AtLevel,1,IceWallSkill.MaxLevel);
    const auto& T=IceWallSkill.IceWall;FIceWallCast C;
    const int32 DamageLevel=L-1;
    C.FixedDamage=T.DamageBase+T.DamagePerLevel*DamageLevel;
    C.IntelligenceContribution=Attribute(TEXT("int"))*(T.IntelligenceBase+DamageLevel*T.IntelligencePerLevel);
    C.WisdomContribution=Attribute(TEXT("wis"))*(T.WisdomBase+DamageLevel*T.WisdomPerLevel);
    C.Count=T.CountBase+(L-1)*T.CountPerLevel;C.SegmentSpacing=T.SegmentSpacing*T.UnitsToCM;
    C.Duration=T.Duration+(L-1)*T.DurationPerLevel;C.Range=T.Range*T.UnitsToCM;
    C.HighHeight=T.HighHeight;C.LowHeight=T.LowHeight;C.Thickness=T.Thickness;
    C.HoverDuration=T.HoverDuration;C.RiseSeconds=T.RiseSeconds;C.RiseHeight=T.RiseHeight;
    C.DropSeconds=T.DropSeconds;C.DropHeight=T.DropHeight;
    C.MaxHealth=T.MaxHealth+(L-1)*T.MaxHealthPerLevel;
    C.Cooldown=T.Cooldown;
    C.Knockback=T.Knockback*T.UnitsToCM;C.PushDistanceMultiplier=T.PushDistanceMultiplier;
    C.ChillRadius=T.ChillRadius*T.UnitsToCM;C.ChillInterval=T.ChillInterval;
    C.ChillDuration=T.ChillDuration;C.ChillSlow=T.ChillSlow;C.ChillStacks=T.ChillStacks;
    double CooldownReduction=0,DamageFactor=1;
    float ChillDurationBonus=0.f;
    const int32 Chain=ColdSteelSpellCrafting::ChainSpellStacks(RuntimePawn());
    if(const auto* Item=Equipped();Item&&ColdSteelInventory::Text(*Item,TEXT("weaponType"))==TEXT("staff"))
        if(auto* E=GetGameInstance()->GetSubsystem<UColdSteelEnhancementSystem>())
        {
            auto Craft=[&](const TCHAR* Key){return E->CraftEffect(*Item,Key);};
            C.ToughnessScale=1.f+float(FMath::Max(0.,Craft(TEXT("iceToughnessPercent"))))+float(FMath::Max(0.,Craft(TEXT("magicToughnessPercent"))));
            ChillDurationBonus=float(FMath::Max(0.,Craft(TEXT("iceChillDurationBonusSec"))));
            CooldownReduction=Craft(TEXT("magicCooldownPercent"));C.Range*=1+Craft(TEXT("magicRangePercent"));
            C.CastSpeed=FMath::Max(.1f,float(1+Craft(TEXT("castSpeedPercent"))));
            DamageFactor=(1.+Craft(TEXT("magicDamagePercent"))+Craft(TEXT("iceDamagePercent")))*(1.+Chain*Craft(TEXT("chainSpellDamagePercent")));
            ColdSteelSpellCrafting::ApplyChainAndCastHaste(C,*E,*Item);
            C.PendantChillSlow=Craft(TEXT("iceChillSlowPercent"))>0?CombatChill::SlowPerStack:0.f;
            C.PendantChillSeconds=E->CraftEffect(*Item,TEXT("iceChillDuration"),3000)/1000;
        }
    C.Range*=float(MagicRangeMultiplier());
    const auto Rune=ColdSteelMelee::EquippedModifiers(this);
    // Add Matk scaling alongside INT+WIS so Ice Wall stays relevant at endgame staff tiers.
    const float MagicContribution=Derived(TEXT("matk"))*(.65f+.05f*float(DamageLevel));
    C.Damage=FMath::FloorToFloat(FMath::FloorToFloat(C.FixedDamage+MagicContribution+C.IntelligenceContribution+C.WisdomContribution)*DamageFactor);
    if(bApplySpecs)
    {
        const auto* Spec=ColdSteelSkillTree::FindSpec(TEXT("iceWall"));
        auto NodeParam=[Spec](FName NodeId,const TCHAR* Key,float Default)
        {
            const auto* N=Spec?Spec->Find(NodeId):nullptr;
            return N?N->Param(Key,Default):Default;
        };

        // 1. Slam line: 冰川重砸 (+damage, +range, +toughness) & 砸地寒震 (+1.5m shockwave, stun, extra chill)
        const int32 CrushRank=SpecRank(TEXT("iceWall"),TEXT("glacierCrush"));
        if(CrushRank>0)
        {
            const float DmgPct=SpecStat(TEXT("iceWall"),TEXT("slamDamagePercent"));
            C.Damage=FMath::FloorToFloat(C.Damage*(1.f+DmgPct/100.f));
            C.Range+=CrushRank*NodeParam(TEXT("glacierCrush"),TEXT("rangeMetersPerRank"),3.f)*100.f;
            C.SlamToughness=CrushRank>=3?NodeParam(TEXT("glacierCrush"),TEXT("toughnessRank3"),320.f)
                :CrushRank==2?NodeParam(TEXT("glacierCrush"),TEXT("toughnessRank2"),220.f)
                :NodeParam(TEXT("glacierCrush"),TEXT("toughnessRank1"),120.f);
        }
        const int32 ShockRank=SpecRank(TEXT("iceWall"),TEXT("frostShockwave"));
        if(ShockRank>0)
        {
            C.SlamExtraRadiusCM=FMath::Max(0.f,NodeParam(TEXT("frostShockwave"),TEXT("extraRadiusMeters"),1.5f)*100.f);
            C.SlamStunSeconds=ShockRank>=3?NodeParam(TEXT("frostShockwave"),TEXT("stunRank3"),1.8f)
                :ShockRank==2?NodeParam(TEXT("frostShockwave"),TEXT("stunRank2"),1.3f)
                :NodeParam(TEXT("frostShockwave"),TEXT("stunRank1"),.8f);
            C.SlamExtraChillStacks=ShockRank>=3?FMath::RoundToInt(NodeParam(TEXT("frostShockwave"),TEXT("chillStacksRank3"),4.f))
                :ShockRank==2?FMath::RoundToInt(NodeParam(TEXT("frostShockwave"),TEXT("chillStacksRank2"),3.f))
                :FMath::RoundToInt(NodeParam(TEXT("frostShockwave"),TEXT("chillStacksRank1"),2.f));
            C.SlamChillSeconds=FMath::Max(.5f,NodeParam(TEXT("frostShockwave"),TEXT("chillSeconds"),4.f));
        }

        // 2. Bastion line: 永冻坚垒 (+HP, +duration) & 荆棘霜壁 (melee reflect damage/chill/toughness)
        const int32 BulwarkRank=SpecRank(TEXT("iceWall"),TEXT("permafrostBulwark"));
        if(BulwarkRank>0)
        {
            const float HpPct=SpecStat(TEXT("iceWall"),TEXT("healthPercent"));
            C.MaxHealth=FMath::FloorToFloat(C.MaxHealth*(1.f+HpPct/100.f));
            C.Duration+=BulwarkRank*NodeParam(TEXT("permafrostBulwark"),TEXT("durationPerRank"),2.5f);
        }
        const int32 ThornRank=SpecRank(TEXT("iceWall"),TEXT("thornedFrost"));
        if(ThornRank>0)
        {
            const float DmgPct=ThornRank>=2?NodeParam(TEXT("thornedFrost"),TEXT("damagePercentRank2"),80.f)
                :NodeParam(TEXT("thornedFrost"),TEXT("damagePercentRank1"),45.f);
            C.ThornDamageRatio=FMath::Clamp(DmgPct/100.f,0.f,2.f);
            C.ThornChillStacks=ThornRank>=2?FMath::RoundToInt(NodeParam(TEXT("thornedFrost"),TEXT("chillStacksRank2"),3.f))
                :FMath::RoundToInt(NodeParam(TEXT("thornedFrost"),TEXT("chillStacksRank1"),2.f));
            C.ThornChillSeconds=FMath::Max(.5f,NodeParam(TEXT("thornedFrost"),TEXT("chillSeconds"),3.5f));
            C.ThornToughness=ThornRank>=2?NodeParam(TEXT("thornedFrost"),TEXT("toughnessRank2"),75.f)
                :NodeParam(TEXT("thornedFrost"),TEXT("toughnessRank1"),40.f);
        }

        // 3. Aura & Cover line: 凛冬寒域 (+chill radius, +duration, +1 stack @Lv3) & 冰堡回息 (-CD, ally cover DR + MP/s)
        const int32 FogRank=SpecRank(TEXT("iceWall"),TEXT("bitterFog"));
        if(FogRank>0)
        {
            C.ChillRadius+=SpecStat(TEXT("iceWall"),TEXT("chillRadiusMeters"))*100.f;
            C.ChillDuration+=FogRank*NodeParam(TEXT("bitterFog"),TEXT("chillDurationPerRank"),.5f);
            if(FogRank>=FMath::RoundToInt(NodeParam(TEXT("bitterFog"),TEXT("bonusStackAtRank"),3.f)))
                C.ChillStacks+=1;
        }
        const int32 CoverRank=SpecRank(TEXT("iceWall"),TEXT("tacticalCover"));
        if(CoverRank>0)
        {
            const float CdPct=FMath::Clamp((CoverRank>=2?NodeParam(TEXT("tacticalCover"),TEXT("cooldownReductionPercentRank2"),15.f)
                :NodeParam(TEXT("tacticalCover"),TEXT("cooldownReductionPercentRank1"),8.f))/100.f,0.f,.35f);
            C.Cooldown=FMath::Max(6.f,C.Cooldown*(1.f-CdPct));
            C.CoverRadiusCM=FMath::Max(80.f,NodeParam(TEXT("tacticalCover"),TEXT("coverRadiusMeters"),2.5f)*100.f);
            const float DrPct=CoverRank>=2?NodeParam(TEXT("tacticalCover"),TEXT("damageReductionRank2"),20.f)
                :NodeParam(TEXT("tacticalCover"),TEXT("damageReductionRank1"),12.f);
            C.CoverDamageReduction=FMath::Clamp(DrPct/100.f,0.f,.65f);
            C.CoverManaPerSecond=CoverRank>=2?NodeParam(TEXT("tacticalCover"),TEXT("manaPerSecondRank2"),5.f)
                :NodeParam(TEXT("tacticalCover"),TEXT("manaPerSecondRank1"),3.f);
            C.CoverLingerSeconds=FMath::Max(.5f,NodeParam(TEXT("tacticalCover"),TEXT("lingerSeconds"),1.5f));
        }

        // 4. Capstone core: 崩冰爆裂 (wall shatter shockwave + caster-detonated empowered freeze)
        if(SpecRank(TEXT("iceWall"),TEXT("shatterBastionCore"))>0)
        {
            C.bShatterBastionCore=true;
            C.ShatterRadiusCM=FMath::Max(150.f,NodeParam(TEXT("shatterBastionCore"),TEXT("radiusMeters"),4.f)*100.f);
            C.ShatterDamageRatio=FMath::Clamp(NodeParam(TEXT("shatterBastionCore"),TEXT("damagePercent"),150.f)/100.f,.2f,4.f);
            C.ShatterToughness=FMath::Max(0.f,NodeParam(TEXT("shatterBastionCore"),TEXT("toughness"),220.f));
            C.ShatterChillStacks=FMath::Clamp(FMath::RoundToInt(NodeParam(TEXT("shatterBastionCore"),TEXT("chillStacks"),6.f)),1,20);
            C.ShatterChillSeconds=FMath::Max(.5f,NodeParam(TEXT("shatterBastionCore"),TEXT("chillSeconds"),4.5f));
            C.ShatterCasterRadiusCM=FMath::Max(C.ShatterRadiusCM,NodeParam(TEXT("shatterBastionCore"),TEXT("casterRadiusMeters"),5.f)*100.f);
            C.ShatterCasterDamageRatio=FMath::Clamp(NodeParam(TEXT("shatterBastionCore"),TEXT("casterDamagePercent"),200.f)/100.f,C.ShatterDamageRatio,5.f);
            C.ShatterFreezeChillThreshold=FMath::Clamp(FMath::RoundToInt(NodeParam(TEXT("shatterBastionCore"),TEXT("freezeChillThreshold"),8.f)),1,20);
            C.ShatterFreezeSeconds=FMath::Max(0.f,NodeParam(TEXT("shatterBastionCore"),TEXT("freezeSeconds"),1.5f));
        }
    }
    if(ChillDurationBonus>0.f)
    {
        C.ChillDuration+=ChillDurationBonus;
        C.PendantChillSeconds+=ChillDurationBonus;
        C.SlamChillSeconds+=ChillDurationBonus;
        C.ThornChillSeconds+=ChillDurationBonus;
        C.ShatterChillSeconds+=ChillDurationBonus;
    }
    C.ManaCost=SpellManaCost(TEXT("iceWall"),L);
    ColdSteelSpellCrafting::ApplyCooldownMultipliers(C.Cooldown,CooldownReduction,SetEffect(TEXT("cooldown")),
        Rune.SkillCooldown*Rune.MagicCooldown);
    ApplySpellCastSpeed(C.CastSpeed);
    return C;
}

bool UColdSteelStatusModel::BeginIceWallCast(const FIceWallCast& C)
{
    if(IceWallSkill.IceWall.bRequiresStaff&&!HasEquippedStaff())return false;
    if(Current.bIceWallReserved||IceWallCooldown()>0||!CanSpendMana(C.ManaCost))return false;
    SyncRuntime();auto P=Snapshot();const float Paid=HasInfiniteMana()?0.f:C.ManaCost;P.IceWallReservedMana=Paid;P.Mana-=Paid;
    P.bIceWallReserved=true;P.IceWallCooldown=HasNoAbilityCooldown()?0.f:C.Cooldown;
    P.IceWallCooldownDuration=P.IceWallCooldown;
    const bool bOk=CommitState(MoveTemp(P));
    if(bOk)ArmStaffCrownManaRefund(Paid);
    return bOk;
}
bool UColdSteelStatusModel::CommitIceWallRelease()
{
    if(IceWallSkill.IceWall.bRequiresStaff&&!HasEquippedStaff())return false;
    if(!Current.bIceWallReserved)return false;
    SyncRuntime();auto P=Snapshot();P.bIceWallReserved=false;P.IceWallReservedMana=0;const bool Released=CommitState(MoveTemp(P));
    if(Released)NotifyMagicReleased();return Released;
}

void UColdSteelStatusModel::ApplyIceWallSpawn(APawn* Shooter,const FIceWallPlacement& Plan,const FIceWallCast& C,TSet<AActor*>* Impacted)
{
    if(UnknownSpell::IsCaster(Shooter))
    {
        for(auto* Target:IceWallPlacement::Monsters(Shooter->GetWorld(),Plan,C,C.SlamExtraRadiusCM))
        {
            if(!UnknownSpell::IsTarget(Shooter,Target))continue;
            if(Impacted)Impacted->Add(Target);
            UGameplayStatics::ApplyDamage(Target,C.Damage,Shooter->GetController(),Shooter,UIceSpikeDamage::StaticClass());
            UCombatStatusFormula::GetOrAdd(Target)->AddChill(C.ChillStacks+C.SlamExtraChillStacks,FMath::Max(C.ChillDuration,C.SlamChillSeconds));
        }
        return;
    }
    if(!Shooter||!Shooter->IsPlayerControlled()||!Shooter->HasAuthority())return;
    const auto Targets=IceWallPlacement::Monsters(GetWorld(),Plan,C,C.SlamExtraRadiusCM);
    if(Impacted)*Impacted=Targets;
    int32 Hits=0,Kills=0;FFireballRewards Rewards;
    TGuardValue<FFireballRewards*> RewardScope(ActiveFireballRewards,&Rewards);
    for(auto* Target:Targets)
    {
        auto* Combat=Target->FindComponentByClass<UMonsterCombatComponent>();if(!Combat||Combat->IsDead()||Target==Shooter||Target->ActorHasTag(TEXT("Friendly")))continue;
        Rewards.Victim=Target;
        const bool bMagicDamage=UStarMarrowComponent::ChargesDamage(Shooter);
        auto Deal=[&](){return UGameplayStatics::ApplyDamage(Target,C.Damage,Shooter->GetController(),Shooter,nullptr);};
        const float Applied=(C.SlamToughness>0.f||C.ToughnessScale>1.001f)?Combat->ApplyHitWithToughnessScale(C.ToughnessScale,Deal,-1.f,C.SlamToughness):Deal();
        const bool bTraining=!Target->ActorHasTag(TEXT("Summoned"))&&!Target->ActorHasTag(TEXT("NoSkillTraining"));
        if(Applied>0)
        {
            ColdSteelSpellFeedback::NotifyHit(Shooter,Target,Applied,*Combat,false,bMagicDamage,EStaffSpellElement::Ice);
            if(bTraining){++Hits;if(Combat->IsDead())++Kills;}
        }
        if(Combat->IsDead())continue;
        // Apply the landing chill before displacement. Even a target pushed beyond
        // the later aura keeps this impact's slow; the initial aura excludes it.
        auto* Status=UCombatStatusFormula::GetOrAdd(Target);
        const int32 TotalChill=C.ChillStacks+C.SlamExtraChillStacks;
        const float ChillDur=C.SlamExtraChillStacks>0?FMath::Max(C.ChillDuration,C.SlamChillSeconds):C.ChillDuration;
        Status->AddChill(TotalChill,ChillDur,C.SlamExtraChillStacks>0);
        if(C.SlamStunSeconds>0.f)Status->AddStun(C.SlamStunSeconds);
        if(Applied>0&&C.PendantChillSlow>0)
            Status->AddChill(1,C.PendantChillSeconds);
    }
    SyncRuntime();auto P=Snapshot();const auto& T=IceWallSkill.IceWall;
    ColdSteelSkills::AddExperience(P,IceWallSkill,ColdSteelSpellRewards::HitTrainingExperience(T,Hits,Kills,Hits>=2));
    ColdSteelSpellRewards::AccumulateKillExperience(P,Rewards.Kills,*this);
    if(StageTraining(MoveTemp(P)))for(const auto& K:Rewards.Kills)RewardedVictims.Add(K.Key);
}

void UColdSteelStatusModel::ApplyIceWallChill(APawn* Shooter,const FIceWallPlacement& Plan,const FIceWallCast& C,const TSet<AActor*>* Excluded)
{
    if(!Shooter||!Shooter->HasAuthority()||C.ChillRadius<=0)return;
    const auto Targets=IceWallPlacement::Monsters(GetWorld(),Plan,C,C.ChillRadius);
    for(auto* Target:Targets)
    {
        if((Excluded&&Excluded->Contains(Target))||Target==Shooter||(!Plan.bHostileCaster&&Target->ActorHasTag(TEXT("Friendly"))))continue;
        const auto* Combat=Target->FindComponentByClass<UMonsterCombatComponent>();
        if(UnknownSpell::IsCaster(Shooter)?!UnknownSpell::IsTarget(Shooter,Target):(!Combat||Combat->IsDead()))continue;
        const FVector At=Plan.Rotation.UnrotateVector(Target->GetActorLocation()-Plan.Location);
        if(const auto* Capsule=Target->FindComponentByClass<UCapsuleComponent>();Capsule&&FMath::Abs(Capsule->GetComponentLocation().Z-Capsule->GetScaledCapsuleHalfHeight()-Plan.Location.Z-IceWallPlacement::GroundAt(Plan,float(At.X),float(At.Y)))>45)continue;
        const float X=FMath::Max(0.f,float(FMath::Abs(At.X))-C.Thickness*.5f);
        const float Y=FMath::Max(0.f,FMath::Max(Plan.MinAlong()-float(At.Y),float(At.Y)-Plan.MaxAlong()));
        if(X*X+Y*Y<=C.ChillRadius*C.ChillRadius)UCombatStatusFormula::GetOrAdd(Target)->AddChill(C.ChillStacks,C.ChillDuration);
    }
}

void UColdSteelStatusModel::ApplyIceWallThornReflect(APawn* Caster,AActor* Attacker,const FIceWallCast& C)
{
    if(!Caster||!Caster->IsPlayerControlled()||!Caster->HasAuthority()||!IsValid(Attacker)||Attacker==Caster||C.ThornDamageRatio<=0.f)return;
    auto* Combat=Attacker->FindComponentByClass<UMonsterCombatComponent>();
    if(!Combat||Combat->IsDead()||Attacker->ActorHasTag(TEXT("Friendly")))return;
    const float ThornDmg=FMath::FloorToFloat(C.Damage*C.ThornDamageRatio);
    if(ThornDmg<=0.f)return;
    FFireballRewards Rewards;Rewards.Victim=Attacker;
    TGuardValue<FFireballRewards*> RewardScope(ActiveFireballRewards,&Rewards);
    auto Deal=[&](){return UGameplayStatics::ApplyDamage(Attacker,ThornDmg,Caster->GetController(),Caster,UIceSpikeDamage::StaticClass());};
    const float Applied=(C.ThornToughness>0.f||C.ToughnessScale>1.001f)?Combat->ApplyHitWithToughnessScale(C.ToughnessScale,Deal,-1.f,C.ThornToughness):Deal();
    if(Applied>0.f)
    {
        ColdSteelSpellFeedback::NotifyHit(Caster,Attacker,Applied,*Combat,false,true,EStaffSpellElement::Ice);
        if(!Combat->IsDead()&&C.ThornChillStacks>0)
            UCombatStatusFormula::GetOrAdd(Attacker)->AddChill(C.ThornChillStacks,C.ThornChillSeconds,true);
    }
    if(!Rewards.Kills.IsEmpty())
    {
        SyncRuntime();auto P=Snapshot();
        ColdSteelSpellRewards::AccumulateKillExperience(P,Rewards.Kills,*this);
        if(StageTraining(MoveTemp(P)))for(const auto& K:Rewards.Kills)RewardedVictims.Add(K.Key);
    }
}

void UColdSteelStatusModel::ApplyIceWallShatterBlast(APawn* Caster,const FIceWallPlacement& Plan,const FIceWallCast& C,bool bCasterDetonated)
{
    if(!Caster||!Caster->IsPlayerControlled()||!Caster->HasAuthority()||!C.bShatterBastionCore)return;
    const float BlastRadius=bCasterDetonated?C.ShatterCasterRadiusCM:C.ShatterRadiusCM;
    const float BlastDamage=FMath::FloorToFloat(C.Damage*(bCasterDetonated?C.ShatterCasterDamageRatio:C.ShatterDamageRatio));
    if(BlastRadius<=0.f||BlastDamage<=0.f)return;
    const auto Targets=IceWallPlacement::Monsters(GetWorld(),Plan,C,BlastRadius);
    FFireballRewards Rewards;
    TGuardValue<FFireballRewards*> RewardScope(ActiveFireballRewards,&Rewards);
    for(auto* Target:Targets)
    {
        if(!IsValid(Target)||Target==Caster||Target->ActorHasTag(TEXT("Friendly")))continue;
        auto* Combat=Target->FindComponentByClass<UMonsterCombatComponent>();
        if(!Combat||Combat->IsDead())continue;
        const FVector At=Plan.Rotation.UnrotateVector(Target->GetActorLocation()-Plan.Location);
        const float X=FMath::Max(0.f,float(FMath::Abs(At.X))-C.Thickness*.5f);
        const float Y=FMath::Max(0.f,FMath::Max(Plan.MinAlong()-float(At.Y),float(At.Y)-Plan.MaxAlong()));
        if(X*X+Y*Y>BlastRadius*BlastRadius)continue;
        const float NearestY=FMath::Clamp(float(At.Y),Plan.MinAlong(),Plan.MaxAlong());
        const FVector WallSample=Plan.Location+Plan.Rotation.RotateVector(FVector(0.f,NearestY,IceWallPlacement::GroundAt(Plan,0.f,NearestY)+65.f));
        FHitResult Block;
        if(FireMagic::TraceSurface(Caster,WallSample,Target->GetActorLocation()+FVector(0,0,40.f),Block,true))continue;

        Rewards.Victim=Target;
        auto Deal=[&](){return UGameplayStatics::ApplyDamage(Target,BlastDamage,Caster->GetController(),Caster,UIceSpikeDamage::StaticClass());};
        const float Applied=(C.ShatterToughness>0.f||C.ToughnessScale>1.001f)?Combat->ApplyHitWithToughnessScale(C.ToughnessScale,Deal,-1.f,C.ShatterToughness):Deal();
        if(Applied>0.f)
        {
            ColdSteelSpellFeedback::NotifyHit(Caster,Target,Applied,*Combat,false,true,EStaffSpellElement::Ice);
            if(!Combat->IsDead())
            {
                auto* Status=UCombatStatusFormula::GetOrAdd(Target);
                const int32 PreChill=Status->ChillCount();
                if(C.ShatterChillStacks>0)Status->AddChill(C.ShatterChillStacks,C.ShatterChillSeconds,true);
                if(bCasterDetonated&&C.ShatterFreezeSeconds>0.f&&(PreChill+C.ShatterChillStacks)>=C.ShatterFreezeChillThreshold)
                    Status->AddFreeze(C.ShatterFreezeSeconds);
            }
        }
    }
    if(!Rewards.Kills.IsEmpty())
    {
        SyncRuntime();auto P=Snapshot();
        ColdSteelSpellRewards::AccumulateKillExperience(P,Rewards.Kills,*this);
        if(StageTraining(MoveTemp(P)))for(const auto& K:Rewards.Kills)RewardedVictims.Add(K.Key);
    }
}

void UColdSteelStatusModel::RestoreIceWallCoverMana(float Amount)
{
    if(Amount<=0.f||HasInfiniteMana())return;
    if(auto* Pawn=RuntimePawn();Pawn&&Pawn->HasAuthority())
        RestoreMagicCrystalResources(Pawn,0.f,Amount);
}
