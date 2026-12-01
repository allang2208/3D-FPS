#pragma once
#include "CoreMinimal.h"
#include "../Weapons/StarMarrowSpell.h"
#include "Engine/NetSerialization.h"
#include "FireMagicTypes.generated.h"

namespace FireMagic
{
inline bool IsSkill(FName Id){return Id==TEXT("meteor")||Id==TEXT("flameArmor")||Id==TEXT("dragonBreath");}
}

/** Legacy meteor/armor use level K; Dragon Breath uses K-1 in damage terms. */
struct FFireMagicTuning
{
    float DamageBase=120,DamagePerLevel=12,MagicBase=2.2f,MagicPerLevel=.4f,IntelligenceBase=2.4f,IntelligencePerLevel=.45f;
    float AuraDamageBase=8,AuraDamagePerLevel=3,AuraMagicBase=.25f,AuraMagicPerLevel=.03f,AuraIntelligenceBase=.25f,AuraIntelligencePerLevel=.03f;
    float RadiusBase=140,RadiusPerLevel=5,AuraRadiusBase=120,AuraRadiusPerLevel=4,UnitsToCM=1.5f;
    float ManaBase=100,ManaGrowth=50,Cooldown=32,CooldownReduction=4,DurationBase=3,DurationGrowth=3;
    float Range=650,FallSeconds=.65f,TickSeconds=.5f,StunSeconds=2,BurnSeconds=3.5f,BurnMultiplier=.5f;
    float AuraBurnSeconds=3.5f,AuraBurnMultiplier=.4f;
    int32 BurnStacks=2,AuraBurnStacks=0,HitExperience=2,KillExperience=10,MultiHitExperience=8,MultiKillExperience=10;
    bool bRequiresStaff=false;
    float RadiusMaximum=1500.f,ArcDegrees=90.f;
};

USTRUCT()
struct FFireMagicCast
{
    GENERATED_BODY()
    FStarMarrowSpell StarMarrow;
    UPROPERTY() FName Skill=TEXT("meteor");
    UPROPERTY() float Damage=0; UPROPERTY() float AuraDamage=0; UPROPERTY() float MagicAttack=0; UPROPERTY() float Radius=0; UPROPERTY() float AuraRadius=0; UPROPERTY() float ManaCost=0; UPROPERTY() float Cooldown=0; UPROPERTY() float Duration=0; UPROPERTY() float Range=0;
    UPROPERTY() float FallSeconds=.65f; UPROPERTY() float TickSeconds=.5f; UPROPERTY() float StunSeconds=0; UPROPERTY() float BurnSeconds=0; UPROPERTY() float BurnMultiplier=0; UPROPERTY() float AuraBurnSeconds=0; UPROPERTY() float AuraBurnMultiplier=0;
    UPROPERTY() float CriticalChance=0; UPROPERTY() float CriticalDamageBonus=0; UPROPERTY() float MagicPenetration=0; UPROPERTY() float MagicDamageBonus=0; UPROPERTY() float CastSpeed=1;
    UPROPERTY() int32 BurnStacks=0; UPROPERTY() int32 AuraBurnStacks=0; UPROPERTY() int32 CastHasteStacks=0;
    UPROPERTY() float CastHasteDuration=5;
    UPROPERTY() bool bGrantChain=false; UPROPERTY() bool bRequiresStaff=false;
    UPROPERTY() float PendantBurnMultiplier=0;
    UPROPERTY() float PendantBurnSeconds=3;
    UPROPERTY() float PendantBurnTick=.5f;
    UPROPERTY() float ArcDegrees=90.f;
    // Meteor specialization snapshot fields (skill-tree.json:specializations.meteor, 2026-11-28)
    UPROPERTY() float ImpactEdgeMinRatio=.5f;
    UPROPERTY() float ImpactToughness=0.f;
    UPROPERTY() float FireVulnBonus=0.f;
    UPROPERTY() float FireVulnSeconds=0.f;
    UPROPERTY() float AuraSlowPercent=0.f;
    UPROPERTY() float AuraSlowSeconds=0.f;
    UPROPERTY() float CooldownRefundPerHit=0.f;
    UPROPERTY() float ManaRefundPerHit=0.f;
    UPROPERTY() int32 RefluxMaxHits=0;
    UPROPERTY() bool bStarfallCore=false;
    UPROPERTY() int32 StarfallCount=0;
    UPROPERTY() float StarfallInterval=.35f;
    UPROPERTY() float StarfallDamageRatio=.35f;
    UPROPERTY() float StarfallRadiusRatio=.50f;
    UPROPERTY() float StarfallStunSeconds=.8f;
    UPROPERTY() float StarfallToughness=150.f;
    UPROPERTY() float StarfallExtendDuration=1.5f;
    // Dragon Breath specialization snapshot fields (skill-tree.json:specializations.dragonBreath, 2026-11-28)
    UPROPERTY() float DragonRampPerStack=0.f;
    UPROPERTY() int32 DragonRampMaxStacks=0;
    UPROPERTY() float DragonRampDecaySeconds=1.5f;
    UPROPERTY() int32 DragonMeltTriggerHits=0;
    UPROPERTY() float DragonMeltShredRatio=0.f;
    UPROPERTY() float DragonMeltShredSeconds=4.f;
    UPROPERTY() float DragonMeltCritBonus=0.f;
    UPROPERTY() float DragonTickToughness=0.f;
    UPROPERTY() float DragonSlowPercent=0.f;
    UPROPERTY() float DragonSlowSeconds=1.2f;
    UPROPERTY() float DragonPushRangeCM=800.f;
    UPROPERTY() float DragonPushCM=0.f;
    UPROPERTY() float DragonDamageReduction=0.f;
    UPROPERTY() bool bDragonLightStaggerResist=false;
    UPROPERTY() float DragonEarlyStopMaxRefund=0.f;
    UPROPERTY() bool bDragonFocusedCore=false;
    UPROPERTY() float DragonCoreHalfAngleDeg=18.f;
    UPROPERTY() float DragonCoreTickSeconds=.35f;
    UPROPERTY() float DragonCoreDamageBonus=0.f;
    UPROPERTY() float DragonCoreMagicPen=0.f;
    UPROPERTY() int32 DragonCoreRampGain=1;
    // Flame Armor specialization snapshot fields (skill-tree.json:specializations.flameArmor, 2026-11-30; authority/local only, zero extra net bloat)
    float ArmorWeaponBurnSeconds=0.f;
    float ArmorWeaponBurnMultiplier=0.f;
    float ArmorWeaponBurnIcd=.6f;
    float ArmorSunderFireVuln=0.f;
    float ArmorSunderFireVulnSeconds=4.f;
    float ArmorSunderToughness=0.f;
    float ArmorSunderIcd=.8f;
    int32 ArmorAuraBurnEveryTicks=0;
    float ArmorAuraSlowPercent=0.f;
    float ArmorAuraSlowSeconds=1.2f;
    float ArmorCrowdBonusPerTarget=0.f;
    int32 ArmorCrowdMaxTargets=5;
    float ArmorDamageReduction=0.f;
    float ArmorRetaliateRatio=0.f;
    float ArmorRetaliateIcd=1.f;
    float ArmorKillCooldownRefund=0.f;
    float ArmorKillManaRefund=0.f;
    int32 ArmorKillRefluxMax=0;
    bool bArmorCinderDetonateCore=false;
    int32 ArmorDetonateMinStacks=3;
    int32 ArmorDetonateConsumeMax=3;
    float ArmorDetonateRadiusCM=320.f;
    float ArmorDetonateWeaponRatio=1.4f;
    float ArmorDetonateMagicPerStack=.25f;
    float ArmorDetonateToughness=180.f;
    float ArmorDetonateTargetIcd=2.5f;
    float ArmorDetonateExtendSeconds=1.f;
    float ArmorDetonateMaxExtendSeconds=6.f;
};

USTRUCT()
struct FFlameArmorNetState
{
    GENERATED_BODY()
    UPROPERTY() FFireMagicCast Cast;
    UPROPERTY() double StartedAt=0;
    UPROPERTY() uint32 Serial=0;
    UPROPERTY() uint32 CastId=0;
    UPROPERTY() bool bActive=false;
};

USTRUCT()
struct FFlameArmorBurst
{
    GENERATED_BODY()
    UPROPERTY() uint32 Serial=0;
    UPROPERTY() FVector_NetQuantize Point=FVector::ZeroVector;
    UPROPERTY() bool bDetonation=false;
};

USTRUCT()
struct FDragonBreathState
{
    GENERATED_BODY()
    UPROPERTY() FFireMagicCast Cast;
    UPROPERTY() double StartedAt=0;
    UPROPERTY() uint32 CastId=0;
    // Staff tip relative to the pawn eye, in aim space. Shared by damage and FX.
    UPROPERTY() FVector NozzleOffset=FVector(95,17,4);
    UPROPERTY() bool bActive=false;
};

/** Skill training is aggregated until the field / buff ends; character kills are immediate. */
struct FFireMagicRewards
{
    int32 Hits=0,Kills=0,CriticalHits=0,CriticalKills=0;
    bool bMultiHit=false;
};
