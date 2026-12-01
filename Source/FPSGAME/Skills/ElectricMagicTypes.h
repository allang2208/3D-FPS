#pragma once
#include "CoreMinimal.h"
#include "LightningTypes.h"
#include "ElectricMagicTypes.generated.h"

namespace ElectricMagic
{
    inline bool IsSkill(FName Id){return Id==TEXT("stormDomain")||Id==TEXT("thunderLance");}
}
struct FElectricMagicTuning
{
    float DamageBase=25,DamagePerLevel=4,MagicBase=.45f,MagicPerLevel=.05f,IntelligenceBase=.45f,IntelligencePerLevel=.05f;
    float ManaBase=80,ManaGrowth=40,Cooldown=30,CooldownReduction=0,Duration=10,DurationGrowth=3;
    float RadiusBase=220,RadiusPerLevel=8,RangeBase=550,RangePerLevel=0,UnitsToCM=1.5f;
    float StrikeSeconds=.9f,ChainRange=160,ChainDecay=.3f,StunSeconds=.25f;
    int32 ChainExtraBase=1,ChainLevelStep=8,ElectrifyStacks=1;
    float ElectrifySeconds=4,MinCharge=.5f,MaxCharge=2.5f,ChargeBonus=1.3f,StackDamage=.1f;
    float HalfWidth=40,KnockbackBase=50,KnockbackGrowth=100,EndRadius=90;
    // Lance beam lifetime only; stormDomain arcs keep their own hold/fade.
    float BeamHold=.45f,BeamFade=.6f;
    bool bRequiresStaff=false;
    int32 HitExperience=1,KillExperience=6,MultiHitExperience=5,MultiKillExperience=10;
};
USTRUCT()
struct FElectricMagicCast
{
    GENERATED_BODY()
    UPROPERTY() FLightningCast Hit;
    UPROPERTY() float Radius=342; UPROPERTY() float Duration=10; UPROPERTY() float StrikeSeconds=.9f; UPROPERTY() float MinCharge=.5f; UPROPERTY() float MaxCharge=2.5f;
    UPROPERTY() float ChargeBonus=1.3f; UPROPERTY() float StackDamage=.1f; UPROPERTY() float HalfWidth=60; UPROPERTY() float Knockback=75; UPROPERTY() float EndRadius=135;
    UPROPERTY() bool bRequiresStaff=false;
    // Thunder Lance 7-node specialization parameters (plain C++, non-UPROPERTY: zero NetDomain bandwidth overhead).
    float BeamVisualWidthScale=1.f;
    float SpreadScale=1.f;
    int32 MaxElectrifyBonusStacks=0;
    float PierceRampPerTarget=0.f;
    int32 PierceRampMaxStacks=4;
    float LanceToughness=0.f;
    float EndBlastRadiusCM=0.f;
    float EndBlastDamageRatio=0.f;
    int32 EndBlastElectrifyStacks=0;
    float HeadshotCritDamageBonus=0.f;
    float MagicShredRatio=0.f;
    float MagicShredSeconds=5.f;
    int32 MagicShredMinElectrify=3;
    float RefluxCooldownRefund=0.f;
    float RefluxManaRefund=0.f;
    int32 RefluxMaxTriggers=0;
    bool bMobileOverchargeCore=false;
    float MobileMoveSpeedScale=1.f;
    float ChargeDamageReduction=0.f;
    float OverchargeSeconds=0.f;
    float OverchargeDamageBonus=0.f;
    float OverchargeWallPierceCM=0.f;
    float OverchargeStunSeconds=0.f;
    float OverchargeBeamWidthScale=1.f;
    // Storm Domain 8-node specialization parameters (plain C++, non-UPROPERTY: zero NetDomain bandwidth overhead).
    int32 DomainExtraBolts=0;
    float DomainSubBoltDamageRatio=1.f;
    float DomainToughness=0.f;
    float DomainOverloadShredRatio=0.f;
    float DomainOverloadShredSeconds=5.f;
    float DomainMoveSpeedScale=1.f;
    float DomainDamageReduction=0.f;
    float DomainRefluxCooldownRefund=0.f;
    float DomainRefluxManaRefund=0.f;
    int32 DomainRefluxMaxTriggers=0;
    bool bConduitResonanceCore=false;
    float ResonanceCooldown=.5f;
    float ResonanceDamageRatio=1.15f;
    int32 ResonanceElectrifyStacks=2;
    float ResonanceCritChanceBonus=20.f;
    int32 ResonanceExtendEvery=3;
    float ResonanceExtendSeconds=1.2f;
    float ResonanceMaxExtendSeconds=4.8f;
    bool bStormBeaconCore=false;
    float BeaconExtendSeconds=3.f;
    float BeaconStrikeRateBonus=.35f;
    float BeaconRadiusBonus=.20f;
    float BeaconFinaleRadiusCM=600.f;
    float BeaconFinaleDamageRatio=2.2f;
    float BeaconFinaleStunSeconds=1.2f;
    float BeaconFinaleToughness=300.f;
};
struct FElectricMagicRewards
{
    FLightningRewards Hit;
    bool bMultiHit=false;
    float RefluxCooldownRefund=0.f;
    float RefluxManaRefund=0.f;
};

USTRUCT()
struct FStormDomainState
{
    GENERATED_BODY()
    UPROPERTY() FElectricMagicCast Cast;
    UPROPERTY() uint32 CastId=0;
    UPROPERTY() double StartedAt=0;
    UPROPERTY() double EndedAt=0;
    UPROPERTY() bool bActive=false;
    UPROPERTY() float MoveSpeedScale=1.f;
    UPROPERTY() bool bBeaconCore=false;
    UPROPERTY() bool bAnchored=false;
    UPROPERTY() FVector_NetQuantize AnchorLocation=FVector::ZeroVector;
};
