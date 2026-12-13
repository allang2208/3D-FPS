#include "../Weapons/MagicCrystalMana.h"
#include "../Skills/ColdSteelSkillTree.h"
#include "../Dungeon/DungeonLayout.h"
#include "../Weapons/JingangRuneComponent.h"
#include "../Production/ProductionToolComponent.h"
#include "ColdSteelStatusModel.h"
#include "ColdSteelIncineratorStorage.h"
#include "../Skills/FPSMagicArrowRainComponent.h"
#include "../Skills/FPSElementalArrowComponent.h"
#include "ColdSteelContainerSearchSubsystem.h"
#include "GameFramework/PlayerController.h"
#include "ColdSteelProfileRecovery.h"
#include "../Items/FoodSpoilage.h"
#include "../Items/CampfireFoodCatalog.h"
#include "ColdSteelCurrency.h"
#include "ColdSteelItemRarity.h"
#include "../Items/FPSPotionUseComponent.h"
#include "../Weapons/WeaponReloadStages.h"
#include "../Weapons/PistolDualWieldComponent.h"
#include "../Weapons/RuneOrbBladesComponent.h"
#include "../Skills/ColdSteelSkillRules.h"
#include "../Multiplayer/ColdSteelPlayerState.h"
#include "../Multiplayer/ColdSteelSharedInventorySubsystem.h"
#include "ColdSteelPickup.h"
#include "../FPSGAMECharacter.h"
#include "../Monsters/FPSCombatHealthComponent.h"
#include "../Survival/FPSSurvivalComponent.h"
#include "../Combat/CombatStatusFormula.h"
#include "../Monsters/MonsterCoreStats.h"
#include "Dom/JsonObject.h"
#include "Dom/JsonValue.h"
#include "Serialization/JsonSerializer.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "Engine/GameInstance.h"
#include "Engine/Engine.h"
#include "Engine/World.h"
#include "HAL/IConsoleManager.h"
#include "EngineUtils.h"
#include "../Weapons/GunsmithSystem.h"
#include "../Weapons/FrostSwordRunes.h"
#include "Misc/SecureHash.h"

using namespace ColdSteelInventory;
#include "../Skills/ColdSteelSpellRewards.h"
#include "../Tasks/NewPlayerTutorialTypes.h"

int64 UColdSteelStatusModel::MaxExperience()const{return PlayerExperienceFormula::ExperienceForNextLevel(Level);}
bool UColdSteelStatusModel::GainExperience(int64 Amount)
{
    if(Amount<=0||Amount>1000000000000ll)return false;SyncRuntime();auto P=Snapshot();const int64 Granted=FMath::FloorToInt64(Amount*TributeEffect(TEXT("expPercent")));P.Experience+=Granted;
    ColdSteelSpellRewards::ApplyExperienceLevels(P);
    const int64 Gained=GainedCharacterExperience(P);
    const FGuid LeveledHorse=CreditPresentMountExperience(P,Gained);
    const bool bCommitted=CommitState(P);
    if(bCommitted)
    {
        ApplyCommittedMountLevel(LeveledHorse);
        QueueExperienceNotice(Gained);
    }
    return bCommitted;
}
bool UColdSteelStatusModel::AwardKill(AActor* Victim,int64 Reward)
{
    ApplyKillStaminaRecovery(Victim);
    if(!Victim||RewardedVictims.Contains(Victim)||Victim->ActorHasTag(NewPlayerTutorial::TagMinerZombie)||Reward<=0||Reward>1000000000)return false;
    if(ActiveFireballRewards && ActiveFireballRewards->Victim==Victim){ActiveFireballRewards->Kills.FindOrAdd(Victim)=Reward;return true;}
    SyncRuntime();auto P=Snapshot();if(!DungeonLayout::RecordKill(P.DungeonRun,Victim))return false;P.Kills=FMath::Min(P.Kills+1,MAX_int32-1);
    // 2026-12-13：全怪物击杀经验统一为原口径 1/5（不随玩家等级动态浮动），
    // 灵魂固定为最终实得击杀经验的一半（floor(Granted / 2)）；召唤物返回 0。
    const int64 Granted=FMath::FloorToInt64(MonsterCoreStats::ScaleKillExperience(Victim,Level,Reward)*TributeEffect(TEXT("expPercent")));
    const int64 Souls=MonsterCoreStats::KillSoulsFromExperience(Granted);
    // 诊断（2026-09-29"杀怪零经验"排查）：逐杀打印基础/到账/灵魂/当前进度。
    UE_LOG(LogTemp,Display,TEXT("EXP_KILL victim=%s base=%lld granted=%lld souls=%lld playerLv=%d tribute=%.2f exp=%lld/need=%lld"),*Victim->GetName(),Reward,Granted,Souls,Level,TributeEffect(TEXT("expPercent")),P.Experience,MaxExperience());
    P.Experience+=Granted;
    if(Souls>0 && !CreditCombatSouls(P,Souls))return false;
    if(ActiveTrainingHit && ActiveTrainingHit->Victim==Victim && ActiveTrainingHit->bEligible)
    {
        ActiveTrainingHit->bKillAttempted=true;
        if(!ActiveTrainingHit->SkillId.IsNone())
        {
            const auto& Skill=MasteryDefinition(ActiveTrainingHit->SkillId);
            const int32 MasteryXP=Skill.KillExperience+Skill.HitExperience+ActiveTrainingHit->ExtraExperience+(ActiveTrainingHit->bCritical?Skill.CriticalExperience:0);
            ColdSteelSkills::AddExperience(P,Skill,MasteryXP);
            if(ColdSteelSkills::IsTwoHandedSubMastery(ActiveTrainingHit->SkillId))
                ColdSteelSkills::AddExperience(P,MasteryDefinition(TEXT("twoHandedMastery")),MasteryXP);
        }
        if(ActiveTrainingHit->bCritical)ColdSteelSkills::AddExperience(P,CriticalStrikeSkill,CriticalStrikeSkill.CriticalHitExperience+CriticalStrikeSkill.CriticalKillExperience);
        if(ActiveTrainingHit->bMelee)ColdSteelSkills::AddExperience(P,DexterousHandsSkill,DexterousHandsSkill.MeleeKillExperience+DexterousHandsSkill.MeleeHitExperience);
        if(ActiveTrainingHit->bPerfectBowHit)ColdSteelSkills::AddExperience(P,DexterousHandsSkill,DexterousHandsSkill.PerfectBowHitExperience+DexterousHandsSkill.PerfectBowKillExperience);
        if(ActiveTrainingHit->bHeartPiercingArrow)
        {
            const auto& Piercing=MasteryDefinition(TEXT("heartPiercingArrow"));
            ColdSteelSkills::AddExperience(P,Piercing,Piercing.HitExperience+Piercing.KillExperience);
        }
    }
    ColdSteelSpellRewards::ApplyExperienceLevels(P);
    // 击杀奖励先落在实时档案里，写盘交给定时自动存档；升级仍走即时带校验事务。
    if(!StageTraining(MoveTemp(P)))return false;RewardedVictims.Add(Victim);
    // 白玉/人参献祭：击杀后 1 秒内回复 maxHp×(killHpHealPercent-1) 与 maxMp×(killMpHealPercent-1)。
    if(const double HpRatio=TributeEffect(TEXT("killHpHealPercent"))-1;HpRatio>0)
        if(auto* H=CurrentPawn.Get()?CurrentPawn->FindComponentByClass<UFPSCombatHealthComponent>():nullptr)if(!H->IsDead())
        {KillProcHp+=H->MaxHealth*HpRatio;KillProcTime=1;if(auto* S=UCombatStatusFormula::GetOrAdd(CurrentPawn.Get()))S->ShowProcTile(TEXT("marbleHeal"),1);}
    if(const double MpRatio=TributeEffect(TEXT("killMpHealPercent"))-1;MpRatio>0)
        if(CurrentPawn.IsValid()){KillProcMp+=Derived(TEXT("maxMp"))*MpRatio;KillProcTime=1;if(auto* S=UCombatStatusFormula::GetOrAdd(CurrentPawn.Get()))S->ShowProcTile(TEXT("ginsengHeal"),1);}
    return true;
}
bool UColdSteelStatusModel::AwardSharedDungeonKill(AActor* Victim,int64 Reward)
{
    if(!Victim||RewardedVictims.Contains(Victim)||Victim->ActorHasTag(NewPlayerTutorial::TagMinerZombie)||Reward<=0||Reward>1000000000)return false;
    SyncRuntime();
    auto P=Snapshot();
    if(!DungeonLayout::RecordKill(P.DungeonRun,Victim))return false;
    const int64 Granted=FMath::FloorToInt64(MonsterCoreStats::ScaleKillExperience(Victim,Level,Reward)*TributeEffect(TEXT("expPercent")));
    const int64 Souls=MonsterCoreStats::KillSoulsFromExperience(Granted);
    if(Granted<=0&&Souls<=0)
    {
        RewardedVictims.Add(Victim);
        return false;
    }
    UE_LOG(LogTemp,Display,TEXT("EXP_SHARED_DUNGEON_KILL victim=%s base=%lld granted=%lld souls=%lld playerLv=%d tribute=%.2f exp=%lld/need=%lld"),
        *Victim->GetName(),Reward,Granted,Souls,Level,TributeEffect(TEXT("expPercent")),P.Experience,MaxExperience());
    P.Experience+=Granted;
    if(Souls>0&&!CreditCombatSouls(P,Souls))return false;
    ColdSteelSpellRewards::ApplyExperienceLevels(P);
    if(!StageTraining(MoveTemp(P)))return false;
    RewardedVictims.Add(Victim);
    return true;
}
