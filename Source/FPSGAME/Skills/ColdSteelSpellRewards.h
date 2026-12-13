#pragma once

#include "ColdSteelSkillRules.h"
#include "../Combat/PlayerExperienceFormula.h"
#include "../Dungeon/DungeonLayout.h"
#include "../Monsters/MonsterCombatComponent.h"
#include "../Monsters/MonsterCoreStats.h"
#include "../UI/ColdSteelCurrency.h"
#include "../UI/ColdSteelStatusModel.h"
#include "GameFramework/Actor.h"

namespace ColdSteelSpellRewards
{
// Helpers update only caller-owned snapshots and hit batches. Eligibility, skill
// definitions, commit and rewarded-victim bookkeeping stay with the cast owner.
// Keep death queries in their original position relative to each counter update.
template <typename TRewards>
inline void RecordTrainingHit(TRewards& Batch,const UMonsterCombatComponent& Combat,bool bCritical)
{
    ++Batch.Hits;
    if(Combat.IsDead())++Batch.Kills;
    if(bCritical)
    {
        ++Batch.CriticalHits;
        if(Combat.IsDead())++Batch.CriticalKills;
    }
}

// Hit, kill and multi-hit terms only; the full settlement adds its own multi-kill term.
template <typename TTraining>
inline int32 HitTrainingExperience(const TTraining& Training,int32 Hits,int32 Kills,bool bMultiHit)
{
    return Hits*Training.HitExperience+Kills*Training.KillExperience
        +(bMultiHit?Training.MultiHitExperience:0);
}

// Martial training retains its hit, multi-hit, then kill addition order.
inline int32 MartialHitTrainingExperience(const FColdSteelSkillDefinition& Skill,int32 Hits,int32 Kills)
{
    return Hits*Skill.HitExperience+(Hits>=2?Skill.MultiHitExperience:0)+Kills*Skill.KillExperience;
}

// Use, kill and multi-kill rewards retain their order and the caller's bonus.
inline int32 MartialKillTrainingExperience(const FColdSteelSkillDefinition& Skill,int32 Kills,int32 MultiKillExperience)
{
    return Skill.UseExperience+FMath::Max(0,Kills)*Skill.KillExperience+(Kills>=2?MultiKillExperience:0);
}

// The caller keeps its existing multi-hit rule (count threshold or batch flag).
template <typename TTraining>
inline void AccumulateHitKillTraining(FColdSteelProfile& Profile,
    const FColdSteelSkillDefinition& Skill,const TTraining& Training,
    int32 Hits,int32 Kills,bool bMultiHit)
{
    ColdSteelSkills::AddExperience(Profile,Skill,
        HitTrainingExperience(Training,Hits,Kills,bMultiHit)
        +(Kills>=2?Training.MultiKillExperience:0));
}

inline void AccumulateCriticalTraining(FColdSteelProfile& Profile,
    const FColdSteelSkillDefinition& CriticalStrikeSkill,int32 CriticalHits,int32 CriticalKills)
{
    ColdSteelSkills::AddExperience(Profile,CriticalStrikeSkill,
        CriticalHits*CriticalStrikeSkill.CriticalHitExperience+CriticalKills*CriticalStrikeSkill.CriticalKillExperience);
}

// Apply the shared level/point progression after each caller finishes awarding experience.
inline void ApplyExperienceLevels(FColdSteelProfile& Profile)
{
    while(Profile.Level<PlayerExperienceFormula::MaxPlayerLevel)
    {
        const int64 Need=PlayerExperienceFormula::ExperienceForNextLevel(Profile.Level);
        if(Profile.Experience<Need)break;
        Profile.Experience-=Need;
        ++Profile.Level;
        Profile.Points=FMath::Min(Profile.Points+3,1000000);
    }
    if(Profile.Level==PlayerExperienceFormula::MaxPlayerLevel)
        Profile.Experience=FMath::Min(Profile.Experience,
            PlayerExperienceFormula::ExperienceForNextLevel(Profile.Level)-1);
}

inline void AccumulateKillExperience(FColdSteelProfile& Profile,
    const TMap<TWeakObjectPtr<AActor>,int64>& KillRewards,const UColdSteelStatusModel& Model)
{
    const double ExpMult=Model.TributeEffect(TEXT("expPercent"));
    const bool bShadow=Model.IsNetShadowProfile();
    for(const auto& Reward:KillRewards)
    {
        AActor* Victim=Reward.Key.Get();
        if(!DungeonLayout::RecordKill(Profile.DungeonRun,Victim))continue;
        Profile.Kills=FMath::Min(Profile.Kills+1,MAX_int32-1);
        const int64 Granted=FMath::FloorToInt64(
            MonsterCoreStats::ScaleKillExperience(Victim,Profile.Level,Reward.Value)*ExpMult);
        Profile.Experience+=Granted;
        const int64 Souls=MonsterCoreStats::KillSoulsFromExperience(Granted);
        if(Souls>0 && (!bShadow || Souls<=ColdSteelCurrency::MaxSouls-Profile.ServerSoulCredits))
        {
            if(ColdSteelCurrency::Credit(Profile,Souls) && bShadow)Profile.ServerSoulCredits+=Souls;
        }
    }
    ApplyExperienceLevels(Profile);
}
}
