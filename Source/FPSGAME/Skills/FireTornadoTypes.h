#pragma once
#include "CoreMinimal.h"
#include "../Weapons/StarMarrowSpell.h"
#include "FireTornadoTypes.generated.h"

/** Mid-tier Fire Tornado ("火龙卷") tuning loaded from Content/ColdSteelData/skills.json. */
struct FFireTornadoTuning
{
    float DamageBase = 18.f, DamagePerLevel = 2.5f;
    float MagicBase = 3.2f, MagicPerLevel = .16f;
    float RadiusBaseCM = 160.f, RadiusMaxCM = 320.f;
    float HeightBaseCM = 420.f, HeightMaxCM = 780.f;
    float DistanceBaseCM = 1200.f, DistanceMaxCM = 2400.f;
    float MoveSpeedCM = 400.f, TickSeconds = .4f;
    float ManaBase = 75.f, ManaGrowth = 45.f;
    float Cooldown = 20.f, CooldownReduction = 4.f;
    float HoverDuration = 30.f;
    int32 BurnStacks = 0;
    float BurnSeconds = 2.5f, BurnMultiplier = .3f;
    float PullStrengthCM = 0.f;
    int32 MaxActive = 3;
    int32 HitExperience = 2, KillExperience = 10, MultiHitExperience = 8, MultiKillExperience = 10;
    bool bRequiresStaff = true;
};

/** Immutable snapshot captured when Fire Tornado begins gathering. */
USTRUCT()
struct FFireTornadoCast
{
    GENERATED_BODY()
    FStarMarrowSpell StarMarrow;
    UPROPERTY() float Damage = 0.f;
    UPROPERTY() float MagicAttack = 0.f;
    UPROPERTY() float Radius = 160.f;
    UPROPERTY() float Height = 420.f;
    UPROPERTY() float Distance = 1200.f;
    UPROPERTY() float MoveSpeed = 400.f;
    UPROPERTY() float Duration = 3.f;
    UPROPERTY() float TickSeconds = .4f;
    UPROPERTY() float ManaCost = 75.f;
    UPROPERTY() float Cooldown = 20.f;
    UPROPERTY() float HoverDuration = 30.f;
    UPROPERTY() float CastSpeed = 1.f;
    UPROPERTY() int32 BurnStacks = 0;
    UPROPERTY() float BurnSeconds = 2.5f;
    UPROPERTY() float BurnMultiplier = .3f;
    UPROPERTY() float SlowPercent = 0.f;
    UPROPERTY() float SlowSeconds = 1.2f;
    UPROPERTY() float PullStrengthCM = 0.f;
    UPROPERTY() float EndBlastDamage = 0.f;
    UPROPERTY() float EndBlastRadius = 0.f;
    UPROPERTY() float EndBlastStunSeconds = 0.f;
    UPROPERTY() float EndBlastToughness = 0.f;
    UPROPERTY() float BurnDetonateMagic = 0.f;
    UPROPERTY() int32 BurnDetonateCap = 12;
    UPROPERTY() bool bInfernoCore = false;
    UPROPERTY() int32 MaxActive = 3;
    UPROPERTY() float CriticalChance = 0.f;
    UPROPERTY() float CriticalDamageBonus = 0.f;
    UPROPERTY() float MagicPenetration = 0.f;
    UPROPERTY() float MagicDamageBonus = 0.f;
    UPROPERTY() float PendantBurnMultiplier = 0.f;
    UPROPERTY() float PendantBurnSeconds = 3.f;
    UPROPERTY() float PendantBurnTick = .5f;
    UPROPERTY() int32 CastHasteStacks = 0;
    UPROPERTY() float CastHasteDuration = 5.f;
    UPROPERTY() bool bGrantChain = false;
    UPROPERTY() bool bRequiresStaff = true;
};

/** Aggregated until the moving fire tornado ends; character kills remain immediate. */
struct FFireTornadoRewards
{
    int32 Hits = 0, Kills = 0, CriticalHits = 0, CriticalKills = 0;
    bool bMultiHit = false;
};
