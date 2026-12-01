#pragma once
#include "CoreMinimal.h"
#include "LightningHasteTypes.generated.h"

struct FLightningHasteTuning
{
    float MoveBase=.10f,MovePerLevel=.01f,ActionBase=.05f,ActionPerLevel=.005f;
    float DurationBase=20,DurationPerLevel=.5f,ManaBase=40,ManaPerLevel=2,Cooldown=50;
    int32 CastExperience=1,KillExperience=3,Kill6Bonus=15,Kill11Bonus=40;
};

USTRUCT()
struct FLightningHasteCast
{
    GENERATED_BODY()
    UPROPERTY() float MoveBonus=.1f;
    UPROPERTY() float ActionBonus=.05f;
    UPROPERTY() float Duration=20;
    UPROPERTY() float ManaCost=40;
    UPROPERTY() float Cooldown=50;
    UPROPERTY() float CastSpeed=1;
    UPROPERTY() int32 CastExperience=1;
    UPROPERTY() int32 KillExperience=3;
    UPROPERTY() int32 Kill6Bonus=15;
    UPROPERTY() int32 Kill11Bonus=40;
    // Replicated client-predicted spec fields (skill-tree.json:specializations.lightningHaste, 2026-11-30)
    UPROPERTY() float DodgeDistanceBonusCM=0.f;
    UPROPERTY() float StaminaCostMultiplier=1.f;
    UPROPERTY() float StaminaRegenMultiplier=1.f;
    UPROPERTY() float CritChanceBonus=0.f;
    UPROPERTY() float CritDamageBonus=0.f;
    UPROPERTY() float MomentumActionPerStack=0.f;
    UPROPERTY() float MomentumMovePerStack=0.f;
    // Authority/local-only spec fields (non-UPROPERTY, zero extra net bandwidth)
    float MagicAttack=0.f;
    float MagicDamageBonus=0.f;
    float ElectrifyDuration=8.f;
    float ElectricBonusPerStack=.03f;
    int32 OverloadStacks=5;
    int32 MomentumMaxStacks=0;
    float MomentumKillStamina=0.f;
    float MomentumKillMana=0.f;
    float DamageReduction=0.f;
    float DodgeCooldownRefund=0.f;
    float DodgeStaminaRefund=0.f;
    int32 MaxDodgeRefundTriggers=0;
    bool bBlinkArcCore=false;
    float DodgeArcRadiusCM=380.f;
    float DodgeArcBaseDamage=45.f;
    float DodgeArcMagicRatio=.75f;
    float DodgeArcStunSeconds=.6f;
    float DodgeArcIcd=1.2f;
    int32 DodgeArcElectrifyStacks=2;
    float KillExtendSeconds=1.5f;
    float KillMaxExtendSeconds=9.f;
    float KillArcRangeCM=550.f;
    float KillArcBaseDamage=35.f;
    float KillArcMagicRatio=.65f;
    int32 KillArcElectrifyStacks=1;
};

USTRUCT()
struct FLightningHasteState
{
    GENERATED_BODY()
    UPROPERTY() FLightningHasteCast Cast;
    UPROPERTY() double StartedAt=0;
    UPROPERTY() uint32 CastId=0;
    UPROPERTY() uint32 Serial=0;
    UPROPERTY() uint8 MomentumStacks=0;
    UPROPERTY() bool bActive=false;
};

namespace LightningHasteAssets
{
inline constexpr const TCHAR* Arc=TEXT("/Game/Skills/LightningHaste20261019/NS_LightningHasteArc.NS_LightningHasteArc");
inline constexpr const TCHAR* CastSound=TEXT("/Game/Skills/ElectricMagic/S_ElectricCast1.S_ElectricCast1");
inline constexpr const TCHAR* EndSound=TEXT("/Game/Skills/ElectricMagic/S_ElectricCast2.S_ElectricCast2");
}
