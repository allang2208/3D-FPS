#include "../UI/ColdSteelStatusModel.h"
#include "ColdSteelSkillRules.h"
#include "ColdSteelSkillTree.h"
#include "ColdSteelSpellRewards.h"
#include "NetCastUtils.h"
#include "../Weapons/ShieldStats.h"
#include "../Weapons/MeleeWeaponStats.h"
#include "../Combat/CombatStatusFormula.h"
#include "../Multiplayer/UppercutStaminaReceipt.h"
#include "../Movement/FPSExhaustionComponent.h"
#include "../FPSGAMECharacter.h"
#include "Engine/World.h"
#include "GameFramework/GameStateBase.h"

namespace
{
float PickShieldChargeTier(int32 Rank, const ColdSteelSkillTree::FSpecNode* Node,
    const TCHAR* Key1, float Def1, const TCHAR* Key2, float Def2, const TCHAR* Key3 = nullptr, float Def3 = 0.f)
{
    if (Rank <= 0) return 0.f;
    if (Rank == 1) return Node ? Node->Param(Key1, Def1) : Def1;
    if (Rank == 2 || !Key3) return Node ? Node->Param(Key2, Def2) : Def2;
    return Node ? Node->Param(Key3, Def3) : Def3;
}
}

FShieldChargeCast UColdSteelStatusModel::ShieldChargeStats(int32 AtLevel, bool bApplySpecs) const
{
    const auto& D = MasteryDefinition(ShieldCharge::SkillId);
    const int32 SkillLevel = FMath::Clamp(AtLevel < 0 ? MasteryProgress(D.Id).Level : AtLevel, 1, D.MaxLevel);
    const float Alpha = float(SkillLevel - 1) / FMath::Max(1, D.MaxLevel - 1);
    FShieldChargeCast C = ShieldCharge::EvaluateBase(D.ShieldCharge, SkillLevel, D.MaxLevel);

    const float Strength = float(Attribute(TEXT("str")));
    const float StrFactor = FMath::Lerp(D.ShieldCharge.StrengthFactorBase, D.ShieldCharge.StrengthFactorMax, Alpha);
    const float DefFactor = FMath::Lerp(D.ShieldCharge.ShieldDefenseFactorBase, D.ShieldCharge.ShieldDefenseFactorMax, Alpha);

    float ShieldPhysDef = 0.f;
    float ShieldModDamageMul = 1.f;
    float ShieldModCooldownMul = 1.f;
    if (const FColdSteelItem* Shield = ActiveShield())
    {
        const FShieldStats ShieldEval = ColdSteelShield::Evaluate(*Shield, this);
        ShieldPhysDef = float(ShieldEval.PhysicalDefense);
        ShieldModDamageMul = float(ShieldEval.Modifiers.SkillDamage * ShieldEval.Modifiers.NonThrowSkillDamage);
        ShieldModCooldownMul = float(ShieldEval.Modifiers.SkillCooldown);
    }

    const float MasteryBonus = MasteryEffect(ShieldCharge::MasterySkillId).DamagePercent;
    C.ShieldMasteryBonus = MasteryBonus;

    float SpecDamageBonus = 0.f;
    float SpecStaminaReduction = 0.f;
    float SpecCooldownReduction = 0.f;
    if (bApplySpecs)
    {
        const auto* Spec = ColdSteelSkillTree::FindSpec(ShieldCharge::SkillId);
        auto RankOf = [&](const TCHAR* NodeId) -> int32 { return SpecRank(ShieldCharge::SkillId, FName(NodeId)); };
        auto NodeOf = [&](const TCHAR* NodeId) -> const ColdSteelSkillTree::FSpecNode* { return Spec ? Spec->Find(FName(NodeId)) : nullptr; };

        // Path 1 Col 0: 重盾冲击 (heavyImpact)
        if (const int32 R = RankOf(TEXT("heavyImpact")); R > 0)
        {
            const auto* N = NodeOf(TEXT("heavyImpact"));
            SpecDamageBonus += float(R) * (N ? N->PerRank : 12.f) * 0.01f;
            C.ToughnessDamage += float(R) * (N ? N->Param(TEXT("toughnessBonusPerRank"), 60.f) : 60.f);
            C.HitWidthCM += float(R) * (N ? N->Param(TEXT("hitWidthBonusPerRank"), 15.f) : 15.f);
        }

        // Path 1 Col 1: 碎甲重震 (armorShatter)
        if (const int32 R = RankOf(TEXT("armorShatter")); R > 0)
        {
            const auto* N = NodeOf(TEXT("armorShatter"));
            C.PhysicalVulnerabilityBonus = PickShieldChargeTier(R, N,
                TEXT("physVulnRank1"), 10.f, TEXT("physVulnRank2"), 18.f, TEXT("physVulnRank3"), 26.f) * 0.01f;
            C.PhysicalVulnerabilitySeconds = N ? N->Param(TEXT("physVulnSeconds"), 5.f) : 5.f;
            C.CritVulnerabilityStacks = FMath::Max(1, R * FMath::RoundToInt(N ? N->Param(TEXT("critVulnStacksPerRank"), 1.f) : 1.f));
            C.ArrestWallBonusDamageRatio = PickShieldChargeTier(R, N,
                TEXT("slamBonusRank1"), 35.f, TEXT("slamBonusRank2"), 60.f, TEXT("slamBonusRank3"), 85.f) * 0.01f;
            C.ArrestWallBonusStunSeconds = PickShieldChargeTier(R, N,
                TEXT("slamStunRank1"), 0.3f, TEXT("slamStunRank2"), 0.5f, TEXT("slamStunRank3"), 0.8f);
        }

        // Path 2 Col 0: 铁壁余势 (bulwarkMomentum)
        if (const int32 R = RankOf(TEXT("bulwarkMomentum")); R > 0)
        {
            const auto* N = NodeOf(TEXT("bulwarkMomentum"));
            const float ExtraDR = float(R) * (N ? N->Param(TEXT("drBonusPerRank"), 12.f) : 12.f) * 0.01f;
            C.FrontalDamageReduction = FMath::Clamp(C.FrontalDamageReduction + ExtraDR, 0.f, 1.f);
            C.PostWardSeconds = PickShieldChargeTier(R, N,
                TEXT("wardSecondsRank1"), 2.5f, TEXT("wardSecondsRank2"), 3.5f, TEXT("wardSecondsRank3"), 4.5f);
            C.PostWardDamageReduction = PickShieldChargeTier(R, N,
                TEXT("wardReductionRank1"), 15.f, TEXT("wardReductionRank2"), 22.f, TEXT("wardReductionRank3"), 30.f) * 0.01f;
        }

        // Path 2 Col 1: 逆势蓄震 (counterShock)
        if (const int32 R = RankOf(TEXT("counterShock")); R > 0)
        {
            const auto* N = NodeOf(TEXT("counterShock"));
            C.CounterShockDamageBonusPerStack = PickShieldChargeTier(R, N,
                TEXT("damageBonusRank1"), 25.f, TEXT("damageBonusRank2"), 45.f) * 0.01f;
            C.CounterShockMaxStacks = FMath::Max(1, FMath::RoundToInt(N ? N->Param(TEXT("maxStacks"), 2.f) : 2.f));
            C.CounterShockRadiusCM = (N ? N->Param(TEXT("waveRadiusMeters"), 2.8f) : 2.8f) * 100.f;
            C.CounterShockWeaknessStacks = FMath::Max(1, FMath::RoundToInt(PickShieldChargeTier(R, N,
                TEXT("weaknessStacksRank1"), 1.f, TEXT("weaknessStacksRank2"), 2.f)));
            C.CounterShockStaminaRefund = PickShieldChargeTier(R, N,
                TEXT("staminaRefundRank1"), 8.f, TEXT("staminaRefundRank2"), 14.f);
        }

        // Path 3 Col 0: 疾风突进 (galeRush)
        if (const int32 R = RankOf(TEXT("galeRush")); R > 0)
        {
            const auto* N = NodeOf(TEXT("galeRush"));
            const float DistBonus = float(R) * (N ? N->Param(TEXT("distancePercentPerRank"), 12.f) : 12.f) * 0.01f;
            const float KbBonus = float(R) * (N ? N->Param(TEXT("knockbackPercentPerRank"), 10.f) : 10.f) * 0.01f;
            SpecStaminaReduction = FMath::Clamp(float(R) * (N ? N->Param(TEXT("staminaReductionPercentPerRank"), 10.f) : 10.f) * 0.01f, 0.f, 0.7f);
            C.ChargeDistanceCM *= (1.f + DistBonus);
            C.KnockbackCM *= (1.f + KbBonus);
        }

        // Path 3 Col 1: 破阵回涌 (breakthroughReflux)
        if (const int32 R = RankOf(TEXT("breakthroughReflux")); R > 0)
        {
            const auto* N = NodeOf(TEXT("breakthroughReflux"));
            SpecCooldownReduction = PickShieldChargeTier(R, N,
                TEXT("cooldownBonusRank1"), 1.2f, TEXT("cooldownBonusRank2"), 2.4f);
            C.RefluxCooldownRefund = PickShieldChargeTier(R, N,
                TEXT("cooldownRefundRank1"), 0.7f, TEXT("cooldownRefundRank2"), 1.2f);
            C.RefluxStaminaRefund = PickShieldChargeTier(R, N,
                TEXT("staminaRefundRank1"), 5.f, TEXT("staminaRefundRank2"), 9.f);
            C.RefluxMaxTriggers = FMath::Max(1, FMath::RoundToInt(N ? N->Param(TEXT("maxTriggersPerCast"), 5.f) : 5.f));
        }

        // Core A: 撼地终结 (earthshatterCore — 推进裹挟 + 终点强制击倒 + 震地终结波)
        if (RankOf(TEXT("earthshatterCore")) > 0)
        {
            const auto* N = NodeOf(TEXT("earthshatterCore"));
            C.bEarthshatterCore = true;
            C.EarthshatterRadiusCM = (N ? N->Param(TEXT("waveRadiusMeters"), 3.4f) : 3.4f) * 100.f;
            C.EarthshatterDamageRatio = (N ? N->Param(TEXT("waveDamagePercent"), 85.f) : 85.f) * 0.01f;
            C.EarthshatterToughness = N ? N->Param(TEXT("waveToughness"), 200.f) : 200.f;
            C.EarthshatterStunSeconds = N ? N->Param(TEXT("waveStunSeconds"), 1.2f) : 1.2f;
            C.EarthshatterKnockbackCM = N ? N->Param(TEXT("waveKnockbackCM"), 140.f) : 140.f;
            C.EarthshatterArrestRadiusCM = (N ? N->Param(TEXT("arrestRadiusMeters"), 3.8f) : 3.8f) * 100.f;
            C.EarthshatterArrestDamageRatio = (N ? N->Param(TEXT("arrestDamagePercent"), 115.f) : 115.f) * 0.01f;
            C.EarthshatterArrestToughness = N ? N->Param(TEXT("arrestToughness"), 280.f) : 280.f;
            C.EarthshatterArrestStunSeconds = N ? N->Param(TEXT("arrestStunSeconds"), 1.5f) : 1.5f;
            C.EarthshatterArrestKnockbackCM = N ? N->Param(TEXT("arrestKnockbackCM"), 200.f) : 200.f;
            C.EarthshatterMaxCarryTargets = FMath::Max(1, FMath::RoundToInt(N ? N->Param(TEXT("maxCarryTargets"), 5.f) : 5.f));
            C.EarthshatterCarryKnockdownSeconds = N ? N->Param(TEXT("carryKnockdownSeconds"), 1.4f) : 1.4f;
            C.EarthshatterArrestCarryKnockdownSeconds = N ? N->Param(TEXT("arrestCarryKnockdownSeconds"), 1.7f) : 1.7f;
            C.EarthshatterCarryArrestBonusPerTarget = (N ? N->Param(TEXT("carryArrestBonusPercentPerTarget"), 8.f) : 8.f) * 0.01f;
            C.EarthshatterCarryArrestBonusMaxStacks = FMath::Max(0, FMath::RoundToInt(N ? N->Param(TEXT("carryArrestBonusMaxStacks"), 3.f) : 3.f));
        }
        // Core B: 战阵连击 (vanguardComboCore, mutually exclusive with Core A)
        else if (RankOf(TEXT("vanguardComboCore")) > 0)
        {
            const auto* N = NodeOf(TEXT("vanguardComboCore"));
            C.bVanguardComboCore = true;
            C.bSlowImmuneDuringCharge = true;
            C.GuardHalfAngleDegrees = FMath::Clamp((N ? N->Param(TEXT("guardArcDegrees"), 240.f) : 240.f) * 0.5f, 70.f, 180.f);
            C.MomentumSeconds = N ? N->Param(TEXT("comboSeconds"), 4.f) : 4.f;
            C.MomentumDamageBonus = (N ? N->Param(TEXT("comboDamageBonusPercent"), 55.f) : 55.f) * 0.01f;
            C.MomentumToughnessBonus = N ? N->Param(TEXT("comboToughnessBonus"), 180.f) : 180.f;
            C.MomentumAttackSpeedBonus = (N ? N->Param(TEXT("comboAttackSpeedPercent"), 25.f) : 25.f) * 0.01f;
        }
    }

    const auto Mods = ColdSteelMelee::EquippedModifiers(this);
    const float BaseRaw = C.Damage + Strength * StrFactor + ShieldPhysDef * DefFactor;
    C.Damage = FMath::RoundToFloat(BaseRaw * (1.f + MasteryBonus) * (1.f + SpecDamageBonus) * float(Mods.AllAttackDamage) * ShieldModDamageMul);
    C.KnockbackCM *= float(Mods.AllAttackKnockback);
    C.ChargeDistanceCM *= float(Mods.MartialRange);
    C.CooldownSeconds = FMath::Max(2.5f, (C.CooldownSeconds - SpecCooldownReduction) * float(Mods.MartialCooldownMultiplier()) * ShieldModCooldownMul);
    C.StaminaCost = float(ColdSteelMelee::ModifiedAttackStamina(
        C.StaminaCost * (1.f - SpecStaminaReduction), Mods.Stamina, ColdSteelMelee::TemporaryModifiers(this).Stamina, this));
    if (AtLevel < 0 && CurrentPawn.IsValid())
    {
        if (const auto* Status = CurrentPawn->FindComponentByClass<UCombatStatusFormula>();
            Status && Status->HasShieldThrowDuelistTempo())
        {
            C.StaminaCost = 0.f;
        }
    }
    return C;
}

bool UColdSteelStatusModel::CommitShieldChargeCast(const FShieldChargeCast& Cast)
{
    if (!ActiveShield() || MasteryProgress(ShieldCharge::SkillId).Level < 1 || ShieldChargeCooldown() > 0.f)
        return false;
    if (CurrentPawn.IsValid() && !CurrentPawn->HasAuthority())
        return false;
    if (!CanSpendStamina(Cast.StaminaCost))
    {
        Message = TEXT("体力不足");
        OnStaminaChanged.Broadcast();
        return false;
    }
    const float Before = Current.Stamina;
    auto* Exhaustion = CurrentPawn.IsValid() ? CurrentPawn->FindComponentByClass<UFPSExhaustionComponent>() : nullptr;
    if (Exhaustion) Exhaustion->ObserveStamina(Before);
    Current.Stamina = FMath::Max(0.f, Current.Stamina - Cast.StaminaCost);
    Current.StaminaRecoveryDelay = StaminaTuning.RecoveryDelay;
    if (Current.Stamina <= 0.f) Current.bSprintExhausted = true;
    Current.UppercutStaminaSpent += FMath::Max(0.f, Before - Current.Stamina);
    Current.ShieldChargeCooldown = HasNoAbilityCooldown() ? 0.f : Cast.CooldownSeconds;
    Current.ShieldChargeCooldownDuration = Current.ShieldChargeCooldown;
    Current.MartialCooldownRevision = FMath::Min(Current.MartialCooldownRevision, MAX_int64 - 1) + 1;
    if (CurrentPawn.IsValid())
    {
        if (auto* Status = CurrentPawn->FindComponentByClass<UCombatStatusFormula>(); Status && Status->HasShieldThrowDuelistTempo())
            Status->ConsumeShieldThrowDuelistTempo();
    }
    bTrainingDirty = true;
    TrainingFlushAccumulator = 0.f;
    if (Exhaustion) Exhaustion->ObserveStamina(Current.Stamina);
    OnStaminaChanged.Broadcast();
    return true;
}

void UColdSteelStatusModel::ApplyShieldChargeReceipt(double TotalSpent, float Cooldown, float Duration, int64 Revision, double ServerAt)
{
    auto* Exhaustion = CurrentPawn.IsValid() ? CurrentPawn->FindComponentByClass<UFPSExhaustionComponent>() : nullptr;
    if (Exhaustion) Exhaustion->ObserveStamina(Current.Stamina);
    if (TotalSpent > Current.UppercutStaminaSpent)
    {
        UppercutStaminaReceipt::Merge(Current, TotalSpent);
        DelayStaminaRecovery();
    }
    if (Exhaustion) Exhaustion->ObserveStamina(Current.Stamina);
    if (Revision >= Current.MartialCooldownRevision)
    {
        const auto* GS = GetWorld() ? GetWorld()->GetGameState() : nullptr;
        const double Now = GS ? GS->GetServerWorldTimeSeconds() : ServerAt;
        Current.ShieldChargeCooldown = NetCast::RemainingCooldown(Cooldown, ServerAt, Now);
        Current.ShieldChargeCooldownDuration = Duration;
        Current.MartialCooldownRevision = Revision;
    }
    bTrainingDirty = true;
    TrainingFlushAccumulator = 0.f;
    OnStaminaChanged.Broadcast();
}

void UColdSteelStatusModel::RestoreShieldChargeStamina(float StaminaAmount)
{
    if (StaminaAmount <= 0.f) return;
    if (CurrentPawn.IsValid() && !CurrentPawn->HasAuthority()) return;
    const float Before = Current.Stamina;
    RefundOathStamina(StaminaAmount);
    if (Current.Stamina > Before)
    {
        if (Current.Stamina > 0.f) Current.bSprintExhausted = false;
        if (auto* Exhaustion = CurrentPawn.IsValid() ? CurrentPawn->FindComponentByClass<UFPSExhaustionComponent>() : nullptr)
            Exhaustion->ObserveStamina(Current.Stamina);
        bTrainingDirty = true;
        TrainingFlushAccumulator = 0.f;
        OnStaminaChanged.Broadcast();
    }
}

void UColdSteelStatusModel::ApplyShieldChargeReflux(float CooldownSeconds, float StaminaAmount)
{
    if (CooldownSeconds <= 0.f && StaminaAmount <= 0.f) return;
    if (CurrentPawn.IsValid() && !CurrentPawn->HasAuthority()) return;
    bool bChanged = false;
    if (CooldownSeconds > 0.f && !HasNoAbilityCooldown() && Current.ShieldChargeCooldown > 0.f)
    {
        const float Next = FMath::Max(0.f, Current.ShieldChargeCooldown - CooldownSeconds);
        if (Next < Current.ShieldChargeCooldown)
        {
            Current.ShieldChargeCooldown = Next;
            Current.MartialCooldownRevision = FMath::Min(Current.MartialCooldownRevision, MAX_int64 - 1) + 1;
            bChanged = true;
        }
    }
    if (StaminaAmount > 0.f)
    {
        const float Before = Current.Stamina;
        RefundOathStamina(StaminaAmount);
        if (Current.Stamina > Before)
        {
            if (Current.Stamina > 0.f) Current.bSprintExhausted = false;
            if (auto* Exhaustion = CurrentPawn.IsValid() ? CurrentPawn->FindComponentByClass<UFPSExhaustionComponent>() : nullptr)
                Exhaustion->ObserveStamina(Current.Stamina);
            bChanged = true;
        }
    }
    if (bChanged)
    {
        bTrainingDirty = true;
        TrainingFlushAccumulator = 0.f;
        OnStaminaChanged.Broadcast();
    }
}

void UColdSteelStatusModel::TrainShieldCharge(int32 Hits, int32 Kills)
{
    const auto& D = MasteryDefinition(ShieldCharge::SkillId);
    const int32 ChargeLevel = MasteryProgress(D.Id).Level;
    const auto& MasteryDef = MasteryDefinition(ShieldCharge::MasterySkillId);
    const int32 MasteryLevel = MasteryProgress(MasteryDef.Id).Level;

    int32 ChargeXP = 0;
    if (ChargeLevel >= 1 && ChargeLevel < D.MaxLevel)
    {
        ChargeXP = FMath::Max(0, D.UseExperience);
        if (Hits >= 2) ChargeXP += FMath::Max(0, D.MultiHitExperience);
        else if (Hits == 1) ChargeXP += FMath::Max(0, D.HitExperience);
        if (Kills >= 2) ChargeXP += FMath::Max(0, D.ShieldCharge.MultiKillExperience);
        else if (Kills == 1) ChargeXP += FMath::Max(0, D.KillExperience);
    }

    int32 MasteryXP = 0;
    if (MasteryLevel >= 1 && MasteryLevel < MasteryDef.MaxLevel && (Hits > 0 || Kills > 0))
    {
        MasteryXP += Hits * FMath::Max(0, MasteryDef.HitExperience);
        if (Hits >= 2) MasteryXP += FMath::Max(0, MasteryDef.MultiHitExperience);
        MasteryXP += Kills * FMath::Max(0, MasteryDef.KillExperience);
    }

    if (ChargeXP <= 0 && MasteryXP <= 0) return;
    SyncRuntime();
    auto P = Snapshot();
    if (ChargeXP > 0) ColdSteelSkills::AddExperience(P, D, ChargeXP);
    if (MasteryXP > 0) ColdSteelSkills::AddExperience(P, MasteryDef, MasteryXP);
    StageTraining(MoveTemp(P));
}
