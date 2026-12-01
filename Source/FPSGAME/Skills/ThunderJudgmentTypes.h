#pragma once
#include "CoreMinimal.h"
#include "../Weapons/StarMarrowSpell.h"
#include "ThunderJudgmentTypes.generated.h"

/** Ultimate Storm Judgment ("天罚神雷") tuning loaded from Content/ColdSteelData/skills.json. */
struct FThunderJudgmentTuning
{
    float BarrageDamageBase=30.f, BarrageDamagePerLevel=4.f, BarrageMagicBase=3.2f, BarrageMagicPerLevel=.20f;
    float VerdictDamageBase=110.f, VerdictDamagePerLevel=14.f, VerdictMagicBase=17.5f, VerdictMagicPerLevel=1.25f;
    float RadiusBaseCM=750.f, RadiusMaxCM=1150.f, RangeCM=3000.f;
    float InnerRadiusCM=450.f, OuterDamageRatio=.70f, BarrageSplashRadiusCM=280.f;
    float ManaBase=160.f, ManaPerLevel=3.f, Cooldown=44.f, CooldownReduction=8.f, HoverDuration=30.f;
    float WarningSeconds=1.05f, WaveIntervalSeconds=.48f, HasteWaveIntervalSeconds=.36f, JiLeiWaveIntervalSeconds=.30f, CollapseSeconds=.95f;
    int32 WaveCount=5, JiLeiWaveCount=6, BoltsBase=3, BoltsMax=5;
    float WebSlowSeconds=1.35f, WebSlowPercent=.60f, WebToughness=120.f;
    int32 WebElectrifyStacks=2, BarrageElectrifyStacks=2;
    float ElectrifySeconds=5.f;
    float VerdictToughness=450.f, VerdictStunSeconds=1.6f;
    float DetonationBonusPerStack=.12f;
    int32 DetonationMaxStacks=10, DetonationOverloadThreshold=3;
    float HasteWarningReduction=.35f, HasteVerdictCritBonus=15.f;
    int32 StormDomainExtraBolts=1;
    float StormDomainRadiusBonus=.15f;
    float HammerVerdictToughnessBonus=100.f;
    float GuanLeiSnapRadiusCM=350.f, GuanLeiRadiusBonus=.20f, GuanLeiBarrageBonus=.20f;
    float GuanLeiShockwaveRadiusCM=500.f, GuanLeiShockwaveMultiplier=1.5f, GuanLeiShockwaveToughness=200.f;
    float GuanLeiEmpowerSeconds=6.f, GuanLeiRecallMultiplier=2.f, GuanLeiFreeHeavySeconds=3.f;
    int32 GuanLeiRecallElectrifyStacks=3;
    float JiLeiWarningReduction=.45f, JiLeiManaReduction=.15f;
    float JiLeiResonanceSeconds=8.f, JiLeiChargeSpeedBonus=.50f, JiLeiCallRadiusCM=450.f;
    int32 HitExperience=2, KillExperience=10, MultiHitExperience=8, MultiKillExperience=10, DetonationExperience=6;
    bool bRequiresStaff=true, bAllowsThunderHammer=true;
};

/** Immutable cast snapshot replicated inside AFPSThunderJudgmentZone. */
USTRUCT()
struct FThunderJudgmentCast
{
    GENERATED_BODY()
    FStarMarrowSpell StarMarrow;
    UPROPERTY() float BarrageDamage=0.f;
    UPROPERTY() float VerdictDamage=0.f;
    UPROPERTY() float OverloadDamage=0.f;
    UPROPERTY() float Radius=750.f;
    UPROPERTY() float InnerRadius=450.f;
    UPROPERTY() float OuterDamageRatio=.70f;
    UPROPERTY() float Range=3000.f;
    UPROPERTY() float BarrageSplashRadius=280.f;
    UPROPERTY() float ManaCost=160.f;
    UPROPERTY() float Cooldown=44.f;
    UPROPERTY() float WarningSeconds=1.05f;
    UPROPERTY() float WaveIntervalSeconds=.48f;
    UPROPERTY() float CollapseSeconds=.95f;
    UPROPERTY() int32 WaveCount=5;
    UPROPERTY() int32 BoltsPerWave=3;
    UPROPERTY() float WebSlowSeconds=1.35f;
    UPROPERTY() float WebSlowPercent=.60f;
    UPROPERTY() float WebToughness=120.f;
    UPROPERTY() int32 WebElectrifyStacks=2;
    UPROPERTY() int32 BarrageElectrifyStacks=2;
    UPROPERTY() float ElectrifyDuration=5.f;
    UPROPERTY() float ElectricBonusPerStack=.03f;
    UPROPERTY() int32 OverloadStacks=5;
    UPROPERTY() float OverloadStun=1.2f;
    UPROPERTY() float OverloadRange=225.f;
    UPROPERTY() float VerdictToughness=450.f;
    UPROPERTY() float VerdictStunSeconds=1.6f;
    UPROPERTY() float DetonationBonusPerStack=.12f;
    UPROPERTY() int32 DetonationMaxStacks=10;
    UPROPERTY() int32 DetonationOverloadThreshold=3;
    UPROPERTY() float CastSpeed=1.f;
    UPROPERTY() float CriticalChance=0.f;
    UPROPERTY() float VerdictCriticalChance=0.f;
    UPROPERTY() float CriticalDamageBonus=0.f;
    UPROPERTY() float MagicPenetration=0.f;
    UPROPERTY() float MagicDamageBonus=0.f;
    UPROPERTY() float StunExtensionSeconds=0.f;
    UPROPERTY() int32 CastHasteStacks=0;
    UPROPERTY() float CastHasteDuration=5.f;
    UPROPERTY() bool bGrantChain=false;
    UPROPERTY() bool bRequiresStaff=true;
    UPROPERTY() bool bAllowsThunderHammer=true;
    // Cross-skill & Thunder God Hammer synergies
    UPROPERTY() bool bHasteSynergy=false;
    UPROPERTY() bool bStormDomainSynergy=false;
    UPROPERTY() bool bHammerEquipped=false;
    UPROPERTY() bool bGuanLeiAnchor=false;
    UPROPERTY() bool bJiLeiSynergy=false;
    UPROPERTY() float GuanLeiSnapRadius=350.f;
    UPROPERTY() float GuanLeiRadiusBonus=.20f;
    UPROPERTY() float GuanLeiBarrageBonus=.20f;
    UPROPERTY() float GuanLeiShockwaveRadius=500.f;
    UPROPERTY() float GuanLeiShockwaveMultiplier=1.5f;
    UPROPERTY() float GuanLeiShockwaveToughness=200.f;
    UPROPERTY() float GuanLeiEmpowerSeconds=6.f;
    UPROPERTY() float GuanLeiRecallMultiplier=2.f;
    UPROPERTY() int32 GuanLeiRecallElectrifyStacks=3;
    UPROPERTY() float GuanLeiFreeHeavySeconds=3.f;
    UPROPERTY() float JiLeiResonanceSeconds=8.f;
    UPROPERTY() float JiLeiChargeSpeedBonus=.50f;
    UPROPERTY() float JiLeiCallRadiusCM=450.f;
    UPROPERTY() bool bHammerConductionRune=false;
    UPROPERTY() float RuneElectrifyChance=0.f;
    UPROPERTY() int32 OverloadRetainedStacks=0;
    UPROPERTY() bool bEchoRune=false;
    UPROPERTY() bool bLeiXiPommel=false;
    // 7-node specialization parameters (skill-tree.json:specializations.thunderJudgment, ThunderJudgment20261129)
    UPROPERTY() float BarrageToughness=0.f;
    UPROPERTY() float VerdictMagicPenetration=0.f;
    UPROPERTY() float VerdictShredRatio=0.f;
    UPROPERTY() float VerdictShredSeconds=5.f;
    UPROPERTY() float WardSeconds=0.f;
    UPROPERTY() float WardReduction=0.f;
    UPROPERTY() float RefluxCooldownRefund=0.f;
    UPROPERTY() float RefluxManaRefund=0.f;
    UPROPERTY() int32 RefluxMaxTriggers=0;
    UPROPERTY() bool bEternalCore=false;
    UPROPERTY() float CoreDuration=3.f;
    UPROPERTY() float CoreTickSeconds=.6f;
    UPROPERTY() float CorePullCM=45.f;
    UPROPERTY() int32 CoreMaxArcTargets=3;
    UPROPERTY() float CoreArcBarrageRatio=.35f;
    UPROPERTY() int32 CoreArcElectrifyStacks=1;
    UPROPERTY() float CoreCollapseVerdictRatio=.65f;
    UPROPERTY() float CoreCollapseToughness=200.f;

    static float ComputeScaledInnerRadius(float FinalRadius,float BaseInnerCM=450.f,float BaseRadiusCM=750.f)
    {
        const float R=FMath::Max(100.f,FinalRadius);
        const float Extra=FMath::Max(0.f,R-BaseRadiusCM);
        const float Scaled=BaseInnerCM+Extra*.50f;
        const float Cap=FMath::Min(900.f,R*.65f);
        const float Floor=FMath::Min(Cap,BaseInnerCM);
        return FMath::Clamp(Scaled,Floor,Cap);
    }

    float CollapseStartTime() const { return WarningSeconds + float(FMath::Max(1, WaveCount)) * WaveIntervalSeconds; }
    float VerdictTime() const { return CollapseStartTime() + CollapseSeconds; }
    float CoreEndTime() const { return VerdictTime() + (bEternalCore ? CoreDuration : 0.f); }
    float GameplayEndTime() const { return CoreEndTime() + .15f; }
    float TotalLifeTime() const { return CoreEndTime() + 6.2f; }
};

struct FThunderJudgmentRewards
{
    int32 Hits=0, Kills=0, CriticalHits=0, CriticalKills=0, DetonationTriggers=0;
    bool bMultiHit=false;
    TMap<TWeakObjectPtr<AActor>,int64> KillRewards;
};
