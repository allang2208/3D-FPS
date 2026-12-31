#include "MonsterCoreStats.h"
#include "DarkHighPriestBoss.h"
#include "UnknownHumanoid.h"
#include "HeQueMonster.h"
#include "RootCrownRigPreview.h"
#include "M66IncineratorMonster.h"
#include "BoundCongregate.h"
#include "VortexCofferM25.h"
#include "M10Mawcrawler.h"
#include "SpiralPillarM14.h"
#include "HangingBellM09.h"
#include "LurkerM08Monster.h"
#include "HandBrainMonster.h"
#include "FleshHandMonster.h"
#include "PoisonMaggotMonster.h"
#include "HundredEyedSlagMonster.h"
#include "WolfMonster.h"
#include "ForestWolfMonster.h"
#include "WildlifeAnimal.h"
#include "InfectedDogMonster.h"
#include "../Combat/ProgressiveInfectionComponent.h"
#include "FatZombie.h"
#include "Mutant3.h"
#include "WitchMonster.h"
#include "CandleHuskMonster.h"
#include "BriarHoodMonster.h"
#include "BriarHoodShotgunMonster.h"
#include "DrownedNunLord.h"
#include "SteleCantorLord.h"
#include "BelltailSerpentLord.h"
#include "CrimsonAntlerMoth.h"
#include "GrizzlyBearMonster.h"
#include "../Dungeons/HedgeWhisperStele.h"
#include "ChainWatcherMonster.h"
#include "LanternHuskMonster.h"
#include "NurseZombie.h"
#include "BlindSupplicantMonster.h"
#include "MantisM27Monster.h"
#include "HammerMinerZombie.h"
#include "LanternMinerZombie.h"
#include "DemolisherMinerZombie.h"
#include "ForemanZombie.h"
#include "SupportBeamBrute.h"
#include "BlueCrystalOreSpider.h"
#include "ChestSerpentElite.h"
#include "ShadowWidowLord.h"
#include "BlueCrystalResearcher.h"
#include "FreshlyCorruptedResearcher.h"
#include "BlueCrystalKnight.h"
#include "ScorchedFireMage.h"
#include "AbyssalChoirMatriarch.h"
#include "CrystalCorruptedMiner.h"
#include "MagicCrystalConstructBoss.h"
#include "MagicCrystalObelisk.h"
#include "SymbioticHeartBoss.h"
#include "GantryWinchJuggernautBoss.h"
#include "RootseerLordMonster.h"
#include "AshenHornbearerLord.h"
#include "PriestessGuardLord.h"
#include "LoadbearerLord.h"
#include "RootseerSummonedEye.h"
#include "BlueCrystalSeveredHand.h"
#include "MonsterCombatComponent.h"
#include "MonsterToughnessProfiles.h"
#include "Components/ActorComponent.h"

namespace MonsterCoreStats
{
double RankExperienceMultiplier(EMonsterRank R)
{ switch(R){case EMonsterRank::Elite:return 2.;case EMonsterRank::Lord:return 4.;case EMonsterRank::Boss:return 20.;default:return 1.;} }
double RankGoldMultiplier(EMonsterRank R)
{ switch(R){case EMonsterRank::Elite:return 2.;case EMonsterRank::Lord:case EMonsterRank::Boss:return 3.;default:return 1.;} }
double RankCombatBonus(EMonsterRank R)
{ switch(R){case EMonsterRank::Minor:return 1.;case EMonsterRank::Elite:return 3.;case EMonsterRank::Lord:return 5.;case EMonsterRank::Boss:return 7.;default:return 0.;} }
double HealthMultiplier()
{
    // 2026-09-28 用户要求移除翻倍，恢复 1.0（2026-09-23 曾拍板翻倍）。
    // 调参只改这一个数（对应原版 monsterGrowth 的全局成长层语义；六维/防具/奖励不受影响）。
    return 1.;
}

// 防御常量表（2026-09-28 用户拍板剔除怪物端六维）：Def/Mdef/CritRes 为原六维公式
// （def=⌊1.5体+.3力⌋/mdef=⌊1.2精+.3智⌋/critRes=⌊体⌋）的逐位烤入值，并已并入此前的
// 运行时字段覆盖：大手 mdef30、小手 mdef55、手脑 mdef65、巫婆 mdef55（狼系字段 12/8/5
// 与公式一致）。AttrWeight=战斗等级属性权重和（.08力+.08敏+.10体+.08智+.08精+.04运）。
// 行尾注释为烤入时的原六维 {力,敏,智,体,精,运}，仅供追溯，运行时不再参与任何计算。
// 感染减益改为对四值整体乘系数：与狼系字段语义一致，floor 位置差异 <1 点（原为缩放
// 六维后再 floor）。
bool Get(const AActor* Target,FMonsterCoreStats& Out)
{
    if(!Target)return false;
    FMonsterCoreStats S;bool bKnown=false;
    auto Fill=[&](int32 Def,int32 Mdef,int32 CritRes,double Weight,int32 Level,EMonsterRank Rank,EMonsterToughnessClass TClass)
    {S.Def=Def;S.Mdef=Mdef;S.CritRes=CritRes;S.AttrWeight=Weight;S.Level=Level;S.Rank=Rank;S.ToughnessClass=TClass;bKnown=true;};
    if(const auto* SFM=Cast<AScorchedFireMage>(Target))
    {
        if(SFM->HasAnyFlags(RF_ClassDefaultObject))
        {
            Fill(50,72,30,16.50,SFM->BossLevel>0?SFM->BossLevel:9,SFM->BossRank,EMonsterToughnessClass::Caster);
        }
        else
        {
            SFM->CoreStats(S);bKnown=true;
        }
    }
    else if(const auto* Unknown=Cast<AUnknownHumanoid>(Target))
    {
        if(Unknown->HasAnyFlags(RF_ClassDefaultObject))return false;
        Unknown->CoreStats(S);bKnown=true;
    }
    else if(const auto* HeQue=Cast<AHeQueMonster>(Target))Fill(66,52,30,10.,HeQue->Level,HeQue->Rank,EMonsterToughnessClass::Colossal);
    else if(const auto* M66=Cast<AM66IncineratorMonster>(Target))Fill(68,46,30,10.,M66->Level,M66->Rank,EMonsterToughnessClass::Colossal);
    else if(const auto* Crown=Cast<ARootCrownRigPreview>(Target))Fill(64,48,28,10.,Crown->Level,Crown->Rank,EMonsterToughnessClass::Colossal);
    else if(const auto* BC=Cast<ABoundCongregate>(Target))Fill(BC->PhysicalDefense,BC->MagicDefense,28,10.,BC->Level,BC->Rank,EMonsterToughnessClass::Colossal);
    else if(const auto* M25=Cast<AVortexCofferM25>(Target))Fill(M25->PhysicalDefense,M25->MagicalDefense,24,9.0,M25->Level,M25->Rank,EMonsterToughnessClass::Caster);
    else if(const auto* M14=Cast<ASpiralPillarM14>(Target))Fill(FMath::RoundToInt(M14->PhysicalDefense),FMath::RoundToInt(M14->MagicDefense),26,10.0,M14->Level,M14->Rank,EMonsterToughnessClass::Colossal);
    else if(const auto* M09=Cast<AHangingBellM09>(Target))Fill(M09->PhysicalDefense,M09->MagicalDefense,22,9.0,M09->Level,M09->Rank,EMonsterToughnessClass::Caster);
    else if(const auto* M10=Cast<AM10Mawcrawler>(Target))Fill(FMath::RoundToInt(M10->PhysicalDefense),FMath::RoundToInt(M10->MagicDefense),28,10.0,M10->Level,M10->Rank,EMonsterToughnessClass::Colossal);
    else if(const auto* Slag=Cast<AHundredEyedSlagMonster>(Target))Fill(46,38,24,10.5,Slag->Level,Slag->Rank,EMonsterToughnessClass::Heavy);
    else if(const auto* Hand=Cast<AFleshHandMonster>(Target))
    {
        if(Hand->bMinion)Fill(20,30,10,6.6,Hand->Level,Hand->Rank,EMonsterToughnessClass::Light);
        else Fill(70,42,30,13.3,Hand->Level,Hand->Rank,EMonsterToughnessClass::Colossal);
    }
    else if(const auto* H=Cast<AHandBrainMonster>(Target)){Fill(82,78,34,14.4,H->Level>0?H->Level:13,H->Rank,EMonsterToughnessClass::Colossal);}
    else if(const auto* Mg=Cast<APoisonMaggotMonster>(Target)){Fill(36,42,20,8.16,Mg->Level>0?Mg->Level:6,Mg->Rank,EMonsterToughnessClass::Caster);}
    else if(const auto* D=Cast<AInfectedDogMonster>(Target)){Fill(26,12,14,7.64,D->Level,D->Rank,EMonsterToughnessClass::Canine);}
    // Must precede the AWolfMonster catch-all: M08 & ForestWolf inherit it, and their authored
    // defenses were previously shadowed by the legacy wolf row.
    else if(const auto* M08=Cast<ALurkerM08Monster>(Target)){Fill(FMath::RoundToInt(M08->PhysicalDefense),FMath::RoundToInt(M08->MagicDefense),FMath::RoundToInt(M08->CriticalResistance),6.5,M08->Level,M08->Rank,EMonsterToughnessClass::Canine);}
    else if(const auto* FW=Cast<AForestWolfMonster>(Target)){Fill(FMath::RoundToInt(FW->PhysicalDefense),FMath::RoundToInt(FW->MagicDefense),FMath::RoundToInt(FW->CriticalResistance),6.2,FW->Level,FW->Rank,EMonsterToughnessClass::Canine);}
    else if(const auto* W=Cast<AWolfMonster>(Target)){Fill(16,8,10,5.06,W->Level>0?W->Level:5,W->Rank,EMonsterToughnessClass::Canine);}
    // Wildlife reads its own row so defence, level and experience stay in one data file.
    else if(const auto* WL=Cast<AColdSteelAnimal>(Target))
    {
        const FWildlifeSpecies* Row=WL->Species();
        if(Row)Fill(FMath::RoundToInt(Row->PhysicalDefense),FMath::RoundToInt(Row->MagicDefense),5,6.0,Row->Level,EMonsterRank::Normal,EMonsterToughnessClass::Light);
    }
    else if(const auto* F=Cast<AFatZombie>(Target)){Fill(48,18,22,4.6,F->Level>0?F->Level:8,F->Rank,EMonsterToughnessClass::Heavy);}
    else if(const auto* U=Cast<AMutant3>(Target)){Fill(54,24,26,11.84,U->Level>0?U->Level:9,U->Rank,EMonsterToughnessClass::Heavy);}
    else if(const auto* C=Cast<AWitchMonster>(Target)){Fill(48,66,26,11.02,C->Level>0?C->Level:8,C->Rank,EMonsterToughnessClass::Caster);}
    else if(const auto* Hood=Cast<ABriarHoodMonster>(Target)){Fill(54,44,26,12.80,Hood->Level,Hood->Rank,EMonsterToughnessClass::Light);}
    else if(const auto* HoodSG=Cast<ABriarHoodShotgunMonster>(Target)){Fill(54,44,26,12.80,HoodSG->Level,HoodSG->Rank,EMonsterToughnessClass::Light);}
    else if(const auto* Nun=Cast<ADrownedNunLord>(Target)){Fill(62,88,30,16.50,Nun->Level,Nun->Rank,EMonsterToughnessClass::Caster);}
    else if(const auto* Bear=Cast<AGrizzlyBearMonster>(Target)){Fill(Bear->PhysicalDefense,Bear->MagicDefense,Bear->CriticalResistance,11.75,Bear->Level,Bear->Rank,EMonsterToughnessClass::Heavy);}
    else if(const auto* Moth=Cast<ACrimsonAntlerMoth>(Target)){Fill(Moth->PhysicalDefense,Moth->MagicDefense,Moth->CriticalResistance,11.40,Moth->Level>0?Moth->Level:6,Moth->Rank,EMonsterToughnessClass::Caster);}
    else if(const auto* SC=Cast<ASteleCantorLord>(Target)){Fill(SC->PhysicalDefense,SC->MagicDefense,SC->CriticalResistance,19.0,SC->Level>0?SC->Level:9,SC->Rank,EMonsterToughnessClass::Colossal);}
    else if(const auto* Snake=Cast<ABelltailSerpentLord>(Target)){Fill(Snake->PhysicalDefense,Snake->MagicDefense,Snake->CriticalResistance,19.0,Snake->Level>0?Snake->Level:9,Snake->Rank,EMonsterToughnessClass::Colossal);}
    else if(const auto* WS=Cast<AHedgeWhisperStele>(Target)){Fill(WS->PhysicalDefense,WS->MagicDefense,100,12.0,WS->Level>0?WS->Level:9,EMonsterRank::Normal,EMonsterToughnessClass::Colossal);}
    else if(const auto* CH=Cast<ACandleHuskMonster>(Target)){Fill(CH->PhysicalDefense,CH->MagicDefense,CH->CriticalResistance,8.10,CH->Level>0?CH->Level:5,CH->Rank,EMonsterToughnessClass::Caster);}
    else if(const auto* CW=Cast<AChainWatcherMonster>(Target)){Fill(CW->PhysicalDefense,CW->MagicDefense,CW->CriticalResistance,13.80,CW->Level>0?CW->Level:8,CW->Rank,EMonsterToughnessClass::Colossal);}
    else if(const auto* LH=Cast<ALanternHuskMonster>(Target)){Fill(LH->PhysicalDefense,LH->MagicDefense,LH->CriticalResistance,7.80,LH->Level>0?LH->Level:5,LH->Rank,EMonsterToughnessClass::Caster);}
    else if(Target->IsA<ALoadbearerLord>()){Fill(ALoadbearerLord::PhysicalDefense,ALoadbearerLord::MagicDefense,ALoadbearerLord::CriticalResistance,19.50,ALoadbearerLord::Level,ALoadbearerLord::Rank,EMonsterToughnessClass::Colossal);}
    else if(const auto* M07=Cast<ABlindSupplicantMonster>(Target))
    {Fill(M07->PhysicalDefense,M07->MagicalDefense,M07->CriticalResistance,M07->CombatAttributeWeight,M07->Level,M07->Rank,EMonsterToughnessClass::Light);}
    {Fill(MS->PhysicalDefense,MS->MagicalDefense,MS->CriticalResistance,MS->CombatAttributeWeight,MS->Level,MS->Rank,EMonsterToughnessClass::Heavy);}
    else if(const auto* M27=Cast<AMantisM27Monster>(Target))
    {Fill(M27->PhysicalDefense,M27->MagicalDefense,M27->CriticalResistance,M27->CombatAttributeWeight,M27->Level,M27->Rank,EMonsterToughnessClass::Light);}
    else if(const auto* CCM=Cast<ACrystalCorruptedMiner>(Target)){Fill(48,42,24,15.50,CCM->Level>0?CCM->Level:7,CCM->Rank,EMonsterToughnessClass::Heavy);}
    else if(const auto* FM=Cast<AForemanZombie>(Target)){Fill(74,24,36,15.02,FM->Level>0?FM->Level:7,FM->Rank,EMonsterToughnessClass::Colossal);}
    else if(const auto* SB=Cast<ASupportBeamBrute>(Target)){Fill(70,16,36,10.96,SB->Level>0?SB->Level:7,SB->Rank,EMonsterToughnessClass::Heavy);} // V2 Lord 模板
    else if(const auto* OS=Cast<ABlueCrystalOreSpider>(Target)){Fill(46,22,20,12.40,OS->Level>0?OS->Level:6,OS->Rank,EMonsterToughnessClass::Heavy);} // {55,35,15,20,15,20}
    // HedgeMaze 2026-12-29 (+50%~100% over MineCavern) stats:
    else if(const auto* Priest=Cast<ADarkHighPriestBoss>(Target)){Fill(72,84,36,22.00,Priest->Level,Priest->Rank,EMonsterToughnessClass::Caster);}
    else if(const auto* Widow=Cast<AShadowWidowLord>(Target)){Fill(54,76,28,15.20,Widow->Level>0?Widow->Level:11,Widow->Rank,EMonsterToughnessClass::Light);}
    else if(const auto* CS=Cast<AChestSerpentElite>(Target)){Fill(68,54,28,15.50,CS->Level>0?CS->Level:11,CS->Rank,EMonsterToughnessClass::Heavy);}
    else if(const auto* FCR=Cast<AFreshlyCorruptedResearcher>(Target)){Fill(32,54,18,11.40,FCR->Level>0?FCR->Level:6,FCR->Rank,EMonsterToughnessClass::Caster);}
    else if(const auto* CR=Cast<ABlueCrystalResearcher>(Target)){Fill(34,58,18,11.40,CR->Level>0?CR->Level:6,CR->Rank,EMonsterToughnessClass::Caster);}
    else if(const auto* BCK=Cast<ABlueCrystalKnight>(Target)){Fill(68,58,32,16.50,BCK->Level>0?BCK->Level:9,BCK->Rank,EMonsterToughnessClass::Heavy);}
    else if(const auto* ObeliskBoss=Cast<AMagicCrystalObelisk>(Target)){Fill(66,60,26,22.00,ObeliskBoss->Level>0?ObeliskBoss->Level:8,ObeliskBoss->Rank,EMonsterToughnessClass::Heavy);}
    else if(const auto* MCC=Cast<AMagicCrystalConstructBoss>(Target)){Fill(72,64,32,22.00,MCC->Level>0?MCC->Level:10,MCC->Rank,EMonsterToughnessClass::Heavy);}
    else if(const auto* SHB=Cast<ASymbioticHeartBoss>(Target)){Fill(62,60,28,21.00,SHB->Level>0?SHB->Level:8,SHB->Rank,EMonsterToughnessClass::Heavy);}
    else if(const auto* Bat=Cast<AAbyssalChoirMatriarch>(Target)){Fill(66,56,28,21.00,Bat->Level,Bat->Rank,EMonsterToughnessClass::Colossal);}
    else if(const auto* RS=Cast<ARootseerLordMonster>(Target)){Fill(RS->PhysicalDefense,RS->MagicDefense,RS->CriticalResistance,19.50,RS->Level>0?RS->Level:9,RS->Rank,EMonsterToughnessClass::Caster);}
    else if(const auto* PG=Cast<APriestessGuardLord>(Target)){Fill(PG->PhysicalDefense,PG->MagicDefense,PG->CriticalResistance,19.50,PG->Level,PG->Rank,EMonsterToughnessClass::Heavy);}
    else if(const auto* AH=Cast<AAshenHornbearerLord>(Target)){Fill(AH->PhysicalDefense,AH->MagicDefense,AH->CriticalResistance,19.50,AH->Level>0?AH->Level:9,AH->Rank,EMonsterToughnessClass::Colossal);}
    else if(const auto* RSEye=Cast<ARootseerSummonedEye>(Target)){Fill(RSEye->PhysicalDefense,RSEye->MagicDefense,RSEye->CriticalResistance,19.50,RSEye->Level>0?RSEye->Level:9,RSEye->Rank,EMonsterToughnessClass::Caster);}
    else if(const auto* GWJ=Cast<AGantryWinchJuggernautBoss>(Target)){Fill(72,48,30,22.00,GWJ->Level>0?GWJ->Level:8,GWJ->Rank,EMonsterToughnessClass::Colossal);}
    else if(const auto* BSH=Cast<ABlueCrystalSeveredHand>(Target)){Fill(42,50,20,10.50,BSH->Level>0?BSH->Level:8,BSH->Rank,EMonsterToughnessClass::Light);}
    else if(const auto* DM=Cast<ADemolisherMinerZombie>(Target)){Fill(48,20,24,11.32,DM->Level>0?DM->Level:6,DM->Rank,EMonsterToughnessClass::Heavy);} // V2 Elite 模板
    else if(const auto* LM=Cast<ALanternMinerZombie>(Target)){Fill(40,32,18,11.4,LM->Level>0?LM->Level:6,LM->Rank,EMonsterToughnessClass::Heavy);} // {46,23,20,18,22,18}
    else if(const auto* HM=Cast<AHammerMinerZombie>(Target)){Fill(33,5,19,5.38,HM->Level>0?HM->Level:4,HM->Rank,EMonsterToughnessClass::Light);} // {18,16,3,19,4,5}
    else if(const auto* MZ=Cast<AMinerZombie>(Target)){Fill(31,5,18,4.88,MZ->Level>0?MZ->Level:4,MZ->Rank,EMonsterToughnessClass::Light);} // {16,13,3,18,4,5}
    else if(const auto* N=Cast<ANurseZombie>(Target)){Fill(14,6,8,2.76,N->Level>0?N->Level:3,N->Rank,EMonsterToughnessClass::Light);}
    else if(Target->ActorHasTag(TEXT("FatZombie")))Fill(48,18,22,4.6,8,EMonsterRank::Normal,EMonsterToughnessClass::Heavy);
    else if(Target->ActorHasTag(TEXT("Mutant3")))Fill(54,24,26,11.84,9,EMonsterRank::Elite,EMonsterToughnessClass::Heavy);
    else if(Target->ActorHasTag(TEXT("Witch")))Fill(48,66,26,11.02,8,EMonsterRank::Lord,EMonsterToughnessClass::Caster);
    if(!bKnown)return false;
    const double Infection=UProgressiveInfectionComponent::AttributeMultiplier(Target);
    S.Def=(int32)(S.Def*Infection);S.Mdef=(int32)(S.Mdef*Infection);
    S.CritRes=(int32)(S.CritRes*Infection);S.AttrWeight*=Infection;
    Out=S;
    return true;
}

int32 CombatLevel(const FMonsterCoreStats& S,double MaxHp,double SpeedPx)
{
    // 原版 deriveEnemyCombatLevel（enemy-base-stats.js）：属性权重和为主体（已常量化进
    // AttrWeight），HP 与移速提供封顶的非线性补充（HP≤+8、移速≤+4），rank 加成后
    // 四舍五入，下限 1。
    double Raw=1.+S.AttrWeight;
    Raw+=FMath::Clamp(std::sqrt(FMath::Max(0.,MaxHp)/100.)*1.5,0.,8.);
    Raw+=FMath::Clamp((FMath::Max(0.,SpeedPx)-80.)/40.,0.,4.);
    return FMath::Max(1,(int32)CoreCombatFormula::Round(Raw+RankCombatBonus(S.Rank)));
}

double LevelDifferenceMultiplier(const AActor* Victim,int32 PlayerLevel)
{
    // 2026-12-13 用户拍板：怪物击杀经验不再随玩家等级变更而动态调整，
    // 彻底移除旧版压级/越级倍率（±5 级衰减/增幅），本接口保留签名恒返回 1.0。
    (void)Victim;
    (void)PlayerLevel;
    return 1.;
}

int64 ScaleKillExperience(const AActor* Victim,int32 PlayerLevel,int64 BaseReward)
{
    (void)PlayerLevel;
    if(BaseReward<=0)return 0;
    if(Victim && (Victim->ActorHasTag(TEXT("DungeonSummonMinion")) || Victim->ActorHasTag(TEXT("ObeliskSummon"))))return 0;
    FMonsterCoreStats S;
    // 2026-12-13：全怪物击杀经验统一按原口径 1/5 结算，且不随玩家等级动态浮动；
    // 已注册目标按 基础经验 × 阶级经验乘区（elite×2/lord×4/boss×20）/ 5，未注册目标按原值 / 5（正奖励保底 1）。
    if(!Get(Victim,S))return FMath::Max<int64>(1,BaseReward/KillExperienceDivisor);
    const int64 Scaled=FMath::FloorToInt64((double)BaseReward*RankExperienceMultiplier(S.Rank));
    return FMath::Max<int64>(1,Scaled/KillExperienceDivisor);
}

int64 KillSoulsFromExperience(int64 GrantedExperience)
{
    return GrantedExperience>0?(GrantedExperience/2ll):0;
}

int64 RollKillGold(const AActor* Victim,double GoldTribute)
{
    FMonsterCoreStats S;if(!Get(Victim,S))return 0;
    // 原版 damageable-entity.js rollEnemyGoldReward：(base 0 + L×4 + rand[1,10]) 先乘
    // 全局 .5 取整，再乘 rank 金币倍率（elite2/lord3，其余 1）与祭品系数取整。
    // UE 暂无地牢金币系数与怪物金币祭品键，两项按 1 保留在公式形状里。
    const double Raw=S.Level*4.+FMath::RandRange(1,10);
    const int64 BaseAmount=FMath::FloorToInt64(Raw*.5);
    return FMath::Max<int64>(0,FMath::FloorToInt64((double)BaseAmount*RankGoldMultiplier(S.Rank)*GoldTribute));
}

// ── 韧性基准（2026-09-29 用户拍板：按类别×阶级）──────────────────────────
// 类别基线（normal 档）：阈值 / 破韧秒 / 锐·钝·冲三抗 / 脱战恢复秒。
// 数值承接 2026-09-20 各怪手调值的类别化归并（护士=轻装 60、胖子=重装 110、
// 巫婆=施法 80、狼=犬科 50（45/55 取整）、大手·手脑=巨物 150 原值保留）。
struct FToughnessBaseline
{
    float Threshold; float BreakSeconds;
    float Blade, Blunt, Impact; float RecoverySeconds;
};
static const FToughnessBaseline& ToughnessBaselineOf(EMonsterToughnessClass Class)
{
    static const TMap<EMonsterToughnessClass,FToughnessBaseline> Table =
    {
        {EMonsterToughnessClass::Light,    {60.f, 1.2f, .15f, 0.f,  .10f, 2.f}},
        {EMonsterToughnessClass::Heavy,    {110.f,1.4f, 0.f,  .20f, .25f, 2.5f}},
        {EMonsterToughnessClass::Caster,   {80.f, 1.2f, .10f, 0.f,  .25f, 2.f}},
        {EMonsterToughnessClass::Canine,   {50.f, 1.1f, 0.f,  .10f, .05f, 1.5f}},
        {EMonsterToughnessClass::Colossal, {150.f,0.9f, .10f, .05f, .20f, 2.f}},
    };
    const FToughnessBaseline* Found = Table.Find(Class);
    if(!Found) Found = Table.Find(EMonsterToughnessClass::Light);
    return *Found;
}
float ToughnessRankThresholdScale(EMonsterRank Rank)
{
    // 阶级只缩放"破韧难度"与"破韧收益窗口"；杂鱼更脆、领主近乎不可打断。
    switch(Rank)
    {
    case EMonsterRank::Minor: return .7f;
    case EMonsterRank::Elite: return 1.3f;
    case EMonsterRank::Lord:  return 1.6f;
    case EMonsterRank::Boss:  return 2.f;
    default: return 1.f;
    }
}
float ToughnessRankBreakScale(EMonsterRank Rank)
{
    switch(Rank)
    {
    case EMonsterRank::Minor: return .85f;
    case EMonsterRank::Elite: return 1.15f;
    case EMonsterRank::Lord:  return 1.3f;
    case EMonsterRank::Boss:  return 1.5f;
    default: return 1.f;
    }
}
void ApplyToughnessProfile(AActor* Monster)
{
    FMonsterCoreStats S;
    if(!Monster || !Get(Monster,S)) return;
    auto* Combat = Monster->FindComponentByClass<UMonsterCombatComponent>();
    if(!Combat) return;
    const FToughnessBaseline& Base = ToughnessBaselineOf(S.ToughnessClass);
    // Maxima now come from the five-tier species table; ordinary defaults are zero.
    Combat->ToughnessThreshold = 0.f;
    Combat->ToughnessBreakSeconds = Base.BreakSeconds * ToughnessRankBreakScale(S.Rank);
    Combat->BladeResistance = Base.Blade;
    Combat->BluntResistance = Base.Blunt;
    Combat->ImpactResistance = Base.Impact;
    Combat->ToughnessRecoverySeconds = Base.RecoverySeconds;
    MonsterToughnessProfiles::Apply(Monster,S.Rank);
}
}
