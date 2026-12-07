#include "../UI/ColdSteelStatusModel.h"
#include "../UI/ColdSteelEnhancementSystem.h"
#include "../Weapons/MeleeWeaponStats.h"
#include "../Combat/CombatStatusFormula.h"
#include "../FPSGAMECharacter.h"
#include "../Multiplayer/ColdSteelPlayerState.h"
#include "FPSLightningHasteComponent.h"
#include "ColdSteelSkillRules.h"
#include "ColdSteelSkillTree.h"
#include "ColdSteelSpellCrafting.h"
#include "Engine/GameInstance.h"

FLightningHasteCast UColdSteelStatusModel::LightningHasteStats(int32 AtLevel,bool bApplySpecs) const
{
    const auto& T=LightningHasteSkill.LightningHaste;
    const int32 L=FMath::Clamp(AtLevel<0?MasteryProgress(TEXT("lightningHaste")).Level:AtLevel,1,LightningHasteSkill.MaxLevel);
    const float K=L-1;
    const float BaseLevelMana=T.ManaBase+K*T.ManaPerLevel;
    FLightningHasteCast C;C.MoveBonus=T.MoveBase+K*T.MovePerLevel;C.ActionBonus=T.ActionBase+K*T.ActionPerLevel;
    C.Duration=T.DurationBase+K*T.DurationPerLevel;C.Cooldown=T.Cooldown;C.ManaCost=SpellManaCost(TEXT("lightningHaste"),L);
    float Reduction=0;
    if(const auto* Item=Equipped();Item&&ColdSteelInventory::Text(*Item,TEXT("weaponType"))==TEXT("staff"))
        if(auto* E=GetGameInstance()->GetSubsystem<UColdSteelEnhancementSystem>())
        {
            Reduction=float(E->CraftEffect(*Item,TEXT("magicCooldownPercent"))+E->CraftEffect(*Item,TEXT("electricCooldownPercent")));
            C.CastSpeed=FMath::Max(.1f,1.f+float(E->CraftEffect(*Item,TEXT("castSpeedPercent"))+E->CraftEffect(*Item,TEXT("electricCastSpeedPercent"))));
        }
    const auto Rune=ColdSteelMelee::EquippedModifiers(this);
    C.MagicAttack=Derived(TEXT("matk"));
    C.MagicDamageBonus=(1.f+SetEffect(TEXT("magicDamage")))*Rune.MagicDamage-1.f;
    C.ElectrifyDuration=LightningSkill.Lightning.ElectrifyDuration;
    C.ElectricBonusPerStack=LightningSkill.Lightning.ElectricBonusPerStack;
    C.OverloadStacks=LightningSkill.Lightning.OverloadStacks;

    if(bApplySpecs)
    {
        const auto* Spec=ColdSteelSkillTree::FindSpec(TEXT("lightningHaste"));
        auto NodeParam=[Spec](FName NodeId,const TCHAR* Key,float Default)
        {
            const auto* N=Spec?Spec->Find(NodeId):nullptr;
            return N?N->Param(Key,Default):Default;
        };

        // 1. Velocity line: 电驰疾影 (+move & +action speed) & 雷闪轻身 (+dodge dist, -dodge/sprint stamina, +stamina regen)
        const int32 VelRank=SpecRank(TEXT("lightningHaste"),TEXT("voltVelocity"));
        if(VelRank>0)
        {
            C.MoveBonus+=SpecStat(TEXT("lightningHaste"),TEXT("moveBonusPercent"))/100.f;
            C.ActionBonus+=float(VelRank)*NodeParam(TEXT("voltVelocity"),TEXT("actionBonusPerRank"),3.f)/100.f;
        }
        const int32 FlashRank=SpecRank(TEXT("lightningHaste"),TEXT("flashStep"));
        if(FlashRank>0)
        {
            C.DodgeDistanceBonusCM=FlashRank>=2?NodeParam(TEXT("flashStep"),TEXT("dodgeDistanceRank2CM"),110.f)
                :NodeParam(TEXT("flashStep"),TEXT("dodgeDistanceRank1CM"),55.f);
            const float CostCut=(FlashRank>=2?NodeParam(TEXT("flashStep"),TEXT("staminaCostCutRank2"),35.f)
                :NodeParam(TEXT("flashStep"),TEXT("staminaCostCutRank1"),20.f))/100.f;
            C.StaminaCostMultiplier=FMath::Clamp(1.f-CostCut,.25f,1.f);
            const float RegenAdd=(FlashRank>=2?NodeParam(TEXT("flashStep"),TEXT("staminaRegenRank2"),45.f)
                :NodeParam(TEXT("flashStep"),TEXT("staminaRegenRank1"),25.f))/100.f;
            C.StaminaRegenMultiplier=1.f+FMath::Max(0.f,RegenAdd);
        }

        // 2. Surge line: 静电充盈 (+crit chance & +crit dmg) & 奔雷连势 (kill momentum stacks + stamina/mana refund)
        const int32 StaticRank=SpecRank(TEXT("lightningHaste"),TEXT("staticWeapon"));
        if(StaticRank>0)
        {
            C.CritChanceBonus=SpecStat(TEXT("lightningHaste"),TEXT("critChancePercent"));
            C.CritDamageBonus=float(StaticRank)*NodeParam(TEXT("staticWeapon"),TEXT("critDamagePercentPerRank"),8.f)/100.f;
        }
        const int32 MomRank=SpecRank(TEXT("lightningHaste"),TEXT("thunderMomentum"));
        if(MomRank>0)
        {
            C.MomentumMaxStacks=FMath::Clamp(FMath::RoundToInt(NodeParam(TEXT("thunderMomentum"),TEXT("maxStacks"),5.f)),1,10);
            C.MomentumActionPerStack=(MomRank>=2?NodeParam(TEXT("thunderMomentum"),TEXT("actionPerStackRank2"),3.5f)
                :NodeParam(TEXT("thunderMomentum"),TEXT("actionPerStackRank1"),2.f))/100.f;
            C.MomentumMovePerStack=(MomRank>=2?NodeParam(TEXT("thunderMomentum"),TEXT("movePerStackRank2"),3.f)
                :NodeParam(TEXT("thunderMomentum"),TEXT("movePerStackRank1"),2.f))/100.f;
            C.MomentumKillStamina=MomRank>=2?NodeParam(TEXT("thunderMomentum"),TEXT("killStaminaRank2"),14.f)
                :NodeParam(TEXT("thunderMomentum"),TEXT("killStaminaRank1"),8.f);
            C.MomentumKillMana=MomRank>=2?NodeParam(TEXT("thunderMomentum"),TEXT("killManaRank2"),9.f)
                :NodeParam(TEXT("thunderMomentum"),TEXT("killManaRank1"),5.f);
        }

        // 3. Current line: 恒流蓄电 (+duration, -cooldown%, -mana%) & 电弧护体 (DR + evaded dodge CD/stamina refund)
        const int32 CurRank=SpecRank(TEXT("lightningHaste"),TEXT("sustainedCurrent"));
        if(CurRank>0)
        {
            C.Duration+=SpecStat(TEXT("lightningHaste"),TEXT("durationSeconds"));
            const float CdPct=FMath::Clamp(float(CurRank)*NodeParam(TEXT("sustainedCurrent"),TEXT("cooldownReductionPercentPerRank"),5.f)/100.f,0.f,.35f);
            C.Cooldown=FMath::Max(4.f,C.Cooldown*(1.f-CdPct));
            const float ManaCut=FMath::Clamp(float(CurRank)*NodeParam(TEXT("sustainedCurrent"),TEXT("manaReductionPercentPerRank"),8.f)/100.f,0.f,.75f);
            ColdSteelSpellCrafting::ApplySpecManaDiscount(C.ManaCost,BaseLevelMana,ManaCut);
        }
        const int32 ShieldRank=SpecRank(TEXT("lightningHaste"),TEXT("phaseShield"));
        if(ShieldRank>0)
        {
            const float DrPct=ShieldRank>=2?NodeParam(TEXT("phaseShield"),TEXT("damageReductionRank2"),15.f)
                :NodeParam(TEXT("phaseShield"),TEXT("damageReductionRank1"),8.f);
            C.DamageReduction=FMath::Clamp(DrPct/100.f,0.f,.50f);
            C.DodgeCooldownRefund=ShieldRank>=2?NodeParam(TEXT("phaseShield"),TEXT("dodgeCooldownRank2"),4.5f)
                :NodeParam(TEXT("phaseShield"),TEXT("dodgeCooldownRank1"),2.5f);
            C.DodgeStaminaRefund=ShieldRank>=2?NodeParam(TEXT("phaseShield"),TEXT("dodgeStaminaRank2"),20.f)
                :NodeParam(TEXT("phaseShield"),TEXT("dodgeStaminaRank1"),12.f);
            C.MaxDodgeRefundTriggers=FMath::Clamp(FMath::RoundToInt(NodeParam(TEXT("phaseShield"),TEXT("maxDodgeTriggers"),5.f)),0,16);
        }

        // 4. Capstone core: 瞬雷残影 (dodge lightning burst + kill duration extend & pursuit arc)
        if(SpecRank(TEXT("lightningHaste"),TEXT("blinkArcCore"))>0)
        {
            C.bBlinkArcCore=true;
            C.DodgeArcRadiusCM=FMath::Max(120.f,NodeParam(TEXT("blinkArcCore"),TEXT("dodgeArcRadiusMeters"),3.8f)*100.f);
            C.DodgeArcBaseDamage=FMath::Max(0.f,NodeParam(TEXT("blinkArcCore"),TEXT("dodgeArcBaseDamage"),45.f));
            C.DodgeArcMagicRatio=FMath::Clamp(NodeParam(TEXT("blinkArcCore"),TEXT("dodgeArcMagicPercent"),75.f)/100.f,0.f,4.f);
            C.DodgeArcElectrifyStacks=FMath::Clamp(FMath::RoundToInt(NodeParam(TEXT("blinkArcCore"),TEXT("dodgeArcElectrifyStacks"),2.f)),0,5);
            C.DodgeArcStunSeconds=FMath::Max(0.f,NodeParam(TEXT("blinkArcCore"),TEXT("dodgeArcStunSeconds"),.6f));
            C.DodgeArcIcd=FMath::Max(.25f,NodeParam(TEXT("blinkArcCore"),TEXT("dodgeArcCooldownSeconds"),1.2f));
            C.KillExtendSeconds=FMath::Max(0.f,NodeParam(TEXT("blinkArcCore"),TEXT("killExtendSeconds"),1.f));
            C.KillMaxExtendSeconds=FMath::Max(0.f,NodeParam(TEXT("blinkArcCore"),TEXT("killMaxExtendSeconds"),4.5f));
            C.KillArcRangeCM=FMath::Max(150.f,NodeParam(TEXT("blinkArcCore"),TEXT("killArcRangeMeters"),5.5f)*100.f);
            C.KillArcBaseDamage=FMath::Max(0.f,NodeParam(TEXT("blinkArcCore"),TEXT("killArcBaseDamage"),35.f));
            C.KillArcMagicRatio=FMath::Clamp(NodeParam(TEXT("blinkArcCore"),TEXT("killArcMagicPercent"),65.f)/100.f,0.f,4.f);
            C.KillArcElectrifyStacks=FMath::Clamp(FMath::RoundToInt(NodeParam(TEXT("blinkArcCore"),TEXT("killArcElectrifyStacks"),1.f)),0,5);
        }
    }

    C.Cooldown*=ColdSteelSpellCrafting::AuraCooldownMultiplier(Reduction,float(SetEffect(TEXT("cooldown"))),
        Rune.SkillCooldown,Rune.MagicCooldown);
    // Guardrail: cap baseline uptime <= 0.85 so Lightning Haste cannot stay permanently active at 0% CDR.
    C.Cooldown=FMath::Max(C.Cooldown,C.Duration/.85f);
    ApplySpellCastSpeed(C.CastSpeed);
    C.CastExperience=T.CastExperience;C.KillExperience=T.KillExperience;C.Kill6Bonus=T.Kill6Bonus;C.Kill11Bonus=T.Kill11Bonus;
    return C;
}
bool UColdSteelStatusModel::BeginLightningHasteCast(const FLightningHasteCast& Spell)
{
    if(LightningHasteCooldown()>0||!CanSpendMana(Spell.ManaCost))return false;
    if(const auto* P=RuntimePawn())
    {
        if(const auto* A=P->FindComponentByClass<UFPSLightningHasteComponent>();A&&A->Remaining()>0)return false;
        if(const auto* S=P->FindComponentByClass<UCombatStatusFormula>();S&&S->IsImmune())return false;
    }
    SyncRuntime();auto P=Snapshot();const float Paid=HasInfiniteMana()?0.f:Spell.ManaCost;if(Paid>0.f)P.Mana-=Paid;
    // Reserve the cooldown with payment; release restarts its full duration.
    P.LightningHasteCooldown=P.LightningHasteCooldownDuration=HasNoAbilityCooldown()?0.f:Spell.Cooldown;
    const bool bOk=CommitState(MoveTemp(P));
    if(bOk)ArmStaffCrownManaRefund(Paid);
    return bOk;
}
void UColdSteelStatusModel::CommitLightningHasteCast(const FLightningHasteCast& Spell)
{
    SyncRuntime();auto P=Snapshot();
    P.LightningHasteCooldown=P.LightningHasteCooldownDuration=HasNoAbilityCooldown()?0.f:Spell.Cooldown;
    if(CommitState(MoveTemp(P)))NotifyMagicReleased();
}
void UColdSteelStatusModel::ApplyLightningHasteReflux(float CooldownSeconds,float ManaAmount,float StaminaAmount)
{
    if(CooldownSeconds>0.f&&!HasNoAbilityCooldown())
    {
        SyncRuntime();auto P=Snapshot();
        const float Before=P.LightningHasteCooldown;
        if(Before>0.f)
        {
            const float FloorCd=FMath::Min(Before,4.f);
            P.LightningHasteCooldown=FMath::Max(FloorCd,Before-CooldownSeconds);
            if(P.LightningHasteCooldown<Before)
            {
                ++CooldownReductionRevisions.FindOrAdd(TEXT("lightningHaste"));
                StageTraining(MoveTemp(P));
                if(bNetShadowProfile)
                    if(auto* Pawn=RuntimePawn())
                        if(auto* PS=Pawn->GetPlayerState<AColdSteelPlayerState>())PS->MarkGuestProfileDirty();
            }
        }
    }
    if(ManaAmount>0.f&&!HasInfiniteMana())
        if(auto* Pawn=RuntimePawn();Pawn&&Pawn->HasAuthority())
            RestoreMagicCrystalResources(Pawn,0.f,ManaAmount);
    if(StaminaAmount>0.f)
    {
        const double Total=RefundOathStamina(StaminaAmount);
        if(auto* Pawn=RuntimePawn();Pawn&&Pawn->HasAuthority())
        {
            if(bNetShadowProfile)
                if(auto* PS=Pawn->GetPlayerState<AColdSteelPlayerState>())PS->MarkGuestProfileDirty();
            if(!Pawn->IsLocallyControlled())
                if(auto* Haste=Pawn->FindComponentByClass<UFPSLightningHasteComponent>())
                    Haste->ClientStaminaRefund(Total);
        }
    }
}
void UColdSteelStatusModel::FinishLightningHasteTraining(int32 Experience)
{
    if(Experience<=0)return;SyncRuntime();auto P=Snapshot();ColdSteelSkills::AddExperience(P,LightningHasteSkill,Experience);StageTraining(MoveTemp(P));
}
