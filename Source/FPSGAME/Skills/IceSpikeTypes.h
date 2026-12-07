#pragma once
#include "CoreMinimal.h"
#include "../Weapons/StarMarrowSpell.h"
#include "IceSpikeTypes.generated.h"

struct FIceSpikeTuning
{
    // Magic attack only, like the fireball: no independent intelligence multiplier.
    // Roughly 30% below the original magic+intelligence formula: fixed terms *0.7 and the
    // magic coefficient *0.7/0.6, because the old expression also scaled with intelligence.
    double DamageBase=21, DamagePerLevel=3.5, MagicBase=1.4, MagicPerLevel=.2917;
    int32 CountBase=2, CountLevelStep=5, HitExperience=4, KillExperience=12, MultiHitExperience=10, MultiKillExperience=10;
    float Cooldown=12, MinimumCooldown=8, ManaCost=30, ManaCostPerLevel=2, HoverDuration=30, Speed=1600, Range=800, UnitsToCM=1.5f;
    /** Downward acceleration of the flying shards, cm/s². 0 keeps the old straight shot. */
    float Gravity=400;
};
USTRUCT()
struct FIceSpikeCast
{
    GENERATED_BODY()
    FStarMarrowSpell StarMarrow;
    UPROPERTY() bool bRefreshChillDuration=false;
    UPROPERTY() double DamageBase=0; UPROPERTY() double MagicMultiplier=0; UPROPERTY() double MagicContribution=0;
    UPROPERTY() float Damage=0; UPROPERTY() float CriticalChance=0; UPROPERTY() float CriticalDamageBonus=0; UPROPERTY() float MagicPenetration=0; UPROPERTY() float MagicDamageBonus=0;
    UPROPERTY() float ManaCost=30; UPROPERTY() float Cooldown=12; UPROPERTY() float HoverDuration=30; UPROPERTY() float Speed=2400; UPROPERTY() float Range=1200; UPROPERTY() float CastSpeed=1;
    UPROPERTY() float Gravity=400;
    UPROPERTY() int32 Count=2;
    UPROPERTY() int32 CastHasteStacks=0;
    UPROPERTY() float CastHasteDuration=5; UPROPERTY() float ChillDuration=3; UPROPERTY() float ChillSlow=0;
    UPROPERTY() float ToughnessScale=1.f;
    UPROPERTY() bool bGrantChain=false;
    // Ice Spike specialization snapshot fields (skill-tree.json:specializations.iceSpike, 2026-11-28)
    UPROPERTY() int32 ChillStacks=0;
    UPROPERTY() float BrittleBonusPerStack=0.f;
    UPROPERTY() int32 BrittleChillCap=15;
    UPROPERTY() float FrozenMagicPen=0.f;
    UPROPERTY() float FrozenSplashRadiusCM=250.f;
    UPROPERTY() float FrozenSplashRatio=0.f;
    UPROPERTY() int32 PierceCount=0;
    UPROPERTY() float PierceDamageRatio=.75f;
    UPROPERTY() float HeadshotCritDamageBonus=0.f;
    UPROPERTY() float HeadshotToughness=0.f;
    UPROPERTY() float HeadshotCooldownRefund=0.f;
    UPROPERTY() float HeadshotManaRefund=0.f;
    UPROPERTY() bool bGlacialLanceCore=false;
    UPROPERTY() float GlacialLanceChargeSeconds=1.2f;
    UPROPERTY() float GlacialLanceDamageMultiplier=1.25f;
    UPROPERTY() float GlacialLanceSpeed=4500.f;
    UPROPERTY() float GlacialLanceMinRange=3600.f;
    UPROPERTY() float GlacialLanceToughness=320.f;
    UPROPERTY() int32 GlacialLanceChillStacks=8;
    UPROPERTY() float GlacialLanceHeadshotFreezeSeconds=1.8f;
};
struct FIceSpikeRewards
{
    int32 Hits=0, Kills=0, CriticalHits=0, CriticalKills=0;
    bool bAnyHeadshot=false;
    float HeadshotCooldownRefund=0.f, HeadshotManaRefund=0.f;
    TMap<TWeakObjectPtr<AActor>,int64> KillRewards;
};
