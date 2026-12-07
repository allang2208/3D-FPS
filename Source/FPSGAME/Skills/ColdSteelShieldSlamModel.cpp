#include "../UI/ColdSteelStatusModel.h"
#include "ColdSteelSkillRules.h"
#include "ColdSteelSkillTree.h"
#include "ColdSteelSpellRewards.h"
#include "NetCastUtils.h"
#include "../Combat/CombatStatusFormula.h"
#include "../Weapons/ShieldStats.h"
#include "../Weapons/MeleeWeaponStats.h"
#include "../Multiplayer/UppercutStaminaReceipt.h"
#include "../Movement/FPSExhaustionComponent.h"
#include "../FPSGAMECharacter.h"
#include "Engine/World.h"
#include "GameFramework/GameStateBase.h"

namespace
{
float PickShieldSlamTier(int32 Rank, const ColdSteelSkillTree::FSpecNode* Node,
    const TCHAR* Key1, float Def1, const TCHAR* Key2, float Def2, const TCHAR* Key3 = nullptr, float Def3 = 0.f)
{
    if (Rank <= 0) return 0.f;
    if (Rank == 1) return Node ? Node->Param(Key1, Def1) : Def1;
    if (Rank == 2 || !Key3) return Node ? Node->Param(Key2, Def2) : Def2;
    return Node ? Node->Param(Key3, Def3) : Def3;
}
}

FShieldSlamCast UColdSteelStatusModel::ShieldSlamStats(int32 AtLevel, bool bApplySpecs) const
{
    const auto& D = MasteryDefinition(ShieldSlam::SkillId);
    const int32 SkillLevel = FMath::Clamp(AtLevel < 0 ? MasteryProgress(D.Id).Level : AtLevel, 1, D.MaxLevel);
    const float Alpha = float(SkillLevel - 1) / FMath::Max(1, D.MaxLevel - 1);
    FShieldSlamCast C = ShieldSlam::EvaluateBase(D.ShieldSlam, SkillLevel, D.MaxLevel);

    const float Strength = float(Attribute(TEXT("str")));
    const float StrFactor = FMath::Lerp(D.ShieldSlam.StrengthFactorBase, D.ShieldSlam.StrengthFactorMax, Alpha);
    const float DefFactor = FMath::Lerp(D.ShieldSlam.ShieldDefenseFactorBase, D.ShieldSlam.ShieldDefenseFactorMax, Alpha);

    float ShieldPhysDef = 0.f;
    float ShieldModDamageMul = 1.f;
    float ShieldModCooldownMul = 1.f;
    if (const FColdSteelItem* Shield = ActiveShield())
    {
        const FShieldStats ShieldEval = ColdSteelShield::Evaluate(*Shield, this);
        ShieldPhysDef = float(ShieldEval.PhysicalDefense);
        ShieldModDamageMul = float(ShieldEval.Modifiers.SkillDamage * ShieldEval.Modifiers.NonThrowSkillDamage * ShieldEval.Modifiers.SlamDamage);
        ShieldModCooldownMul = float(ShieldEval.Modifiers.SkillCooldown);
        C.ModDamageMultiplier = ShieldModDamageMul;
        C.ModBleedChance = float(ShieldEval.Modifiers.SlamBleedChance);
        C.ModBleedStacks = ShieldEval.Modifiers.SlamBleedStacks;
        C.ModBleedDurationSeconds = ShieldEval.Modifiers.SlamBleedSeconds > 0.
            ? float(ShieldEval.Modifiers.SlamBleedSeconds) : 5.f;
    }
    C.ShieldPhysicalDefense = ShieldPhysDef;

    const float MasteryBonus = MasteryEffect(ShieldSlam::MasterySkillId).DamagePercent;
    C.ShieldMasteryBonus = MasteryBonus;

    float SpecDamageBonus = 0.f;
    float SpecStaminaReduction = 0.f;
    float SpecCooldownReduction = 0.f;
    if (bApplySpecs)
    {
        const auto* Spec = ColdSteelSkillTree::FindSpec(ShieldSlam::SkillId);
        auto RankOf = [&](const TCHAR* NodeId) -> int32 { return SpecRank(ShieldSlam::SkillId, FName(NodeId)); };
        auto NodeOf = [&](const TCHAR* NodeId) -> const ColdSteelSkillTree::FSpecNode* { return Spec ? Spec->Find(FName(NodeId)) : nullptr; };

        // Path 1 Col 0: 裂风阔扫 (wideSweep)
        if (const int32 R = RankOf(TEXT("wideSweep")); R > 0)
        {
            const auto* N = NodeOf(TEXT("wideSweep"));
            C.RangeCM *= (1.f + float(R) * (N ? N->Param(TEXT("rangePercentPerRank"), 12.f) : 12.f) * 0.01f);
            C.FanHalfAngleDegrees = FMath::Clamp(C.FanHalfAngleDegrees
                + float(R) * (N ? N->Param(TEXT("fanAngleDegreesPerRank"), 12.f) : 12.f) * 0.5f, 60.f, 90.f);
            C.ToughnessDamage += float(R) * (N ? N->Param(TEXT("toughnessBonusPerRank"), 80.f) : 80.f);
        }

        // Path 1 Col 1: 震骨碎阵 (boneCrusher)
        if (const int32 R = RankOf(TEXT("boneCrusher")); R > 0)
        {
            const auto* N = NodeOf(TEXT("boneCrusher"));
            SpecDamageBonus += PickShieldSlamTier(R, N,
                TEXT("damageRank1"), 12.f, TEXT("damageRank2"), 22.f, TEXT("damageRank3"), 32.f) * 0.01f;
            C.StunSeconds = PickShieldSlamTier(R, N,
                TEXT("stunRank1"), 0.8f, TEXT("stunRank2"), 1.1f, TEXT("stunRank3"), 1.4f);
            C.ArmorCorrosionStacks = FMath::Max(1, FMath::RoundToInt(PickShieldSlamTier(R, N,
                TEXT("armorCorrosionRank1"), 2.f, TEXT("armorCorrosionRank2"), 4.f, TEXT("armorCorrosionRank3"), 6.f)));
            C.WallSlamBonusRatio = PickShieldSlamTier(R, N,
                TEXT("wallSlamBonusRank1"), 30.f, TEXT("wallSlamBonusRank2"), 55.f, TEXT("wallSlamBonusRank3"), 80.f) * 0.01f;
            C.WallSlamBonusStunSeconds = PickShieldSlamTier(R, N,
                TEXT("wallSlamStunRank1"), 0.4f, TEXT("wallSlamStunRank2"), 0.7f, TEXT("wallSlamStunRank3"), 1.0f);
        }

        // Path 2 Col 0: 磐石护盾 (aegisSweep)
        if (const int32 R = RankOf(TEXT("aegisSweep")); R > 0)
        {
            const auto* N = NodeOf(TEXT("aegisSweep"));
            C.CastFrontalDamageReduction = PickShieldSlamTier(R, N,
                TEXT("castDrRank1"), 30.f, TEXT("castDrRank2"), 50.f, TEXT("castDrRank3"), 70.f) * 0.01f;
            C.AegisDefenseMultiplier = PickShieldSlamTier(R, N,
                TEXT("aegisDefMulRank1"), 1.5f, TEXT("aegisDefMulRank2"), 2.2f, TEXT("aegisDefMulRank3"), 3.0f);
            C.AegisMaxHpCapRatio = PickShieldSlamTier(R, N,
                TEXT("aegisCapHpRank1"), 20.f, TEXT("aegisCapHpRank2"), 28.f, TEXT("aegisCapHpRank3"), 36.f) * 0.01f;
            C.AegisSeconds = N ? N->Param(TEXT("aegisSeconds"), 6.f) : 6.f;
        }

        // Path 2 Col 1: 招架瞬扫 (parryRetaliation)
        if (const int32 R = RankOf(TEXT("parryRetaliation")); R > 0)
        {
            const auto* N = NodeOf(TEXT("parryRetaliation"));
            C.BlockCooldownRefund = PickShieldSlamTier(R, N, TEXT("blockCdRefundRank1"), 1.0f, TEXT("blockCdRefundRank2"), 1.8f);
            C.ParryCooldownRefund = PickShieldSlamTier(R, N, TEXT("parryCdRefundRank1"), 3.5f, TEXT("parryCdRefundRank2"), 7.0f);
            C.ParryCounterSeconds = N ? N->Param(TEXT("counterSeconds"), 4.f) : 4.f;
            C.ParryCounterDamageBonus = PickShieldSlamTier(R, N, TEXT("counterDamageRank1"), 35.f, TEXT("counterDamageRank2"), 60.f) * 0.01f;
            C.ParryCounterToughnessBonus = PickShieldSlamTier(R, N, TEXT("counterToughnessRank1"), 160.f, TEXT("counterToughnessRank2"), 280.f);
        }

        // Path 3 Col 0: 疾扫收势 (swiftSweep)
        if (const int32 R = RankOf(TEXT("swiftSweep")); R > 0)
        {
            const auto* N = NodeOf(TEXT("swiftSweep"));
            SpecStaminaReduction = FMath::Clamp(float(R) * (N ? N->Param(TEXT("staminaReductionPercentPerRank"), 12.f) : 12.f) * 0.01f, 0.f, 0.7f);
            SpecCooldownReduction = float(R) * (N ? N->Param(TEXT("cooldownBonusPerRank"), 0.8f) : 0.8f);
            C.KnockbackCM *= (1.f + float(R) * (N ? N->Param(TEXT("knockbackPercentPerRank"), 10.f) : 10.f) * 0.01f);
        }

        // Path 3 Col 1: 横扫回涌 (sweepReflux)
        if (const int32 R = RankOf(TEXT("sweepReflux")); R > 0)
        {
            const auto* N = NodeOf(TEXT("sweepReflux"));
            C.RefluxStaminaRefund = PickShieldSlamTier(R, N, TEXT("staminaRefundRank1"), 5.f, TEXT("staminaRefundRank2"), 9.f);
            C.RefluxCooldownRefund = PickShieldSlamTier(R, N, TEXT("cooldownRefundRank1"), 0.5f, TEXT("cooldownRefundRank2"), 0.9f);
            C.RefluxMaxTriggers = FMath::Max(1, FMath::RoundToInt(N ? N->Param(TEXT("maxTriggersPerCast"), 5.f) : 5.f));
            C.SwiftMinHits = FMath::Max(1, FMath::RoundToInt(N ? N->Param(TEXT("swiftMinHits"), 3.f) : 3.f));
            C.SwiftSeconds = N ? N->Param(TEXT("swiftSeconds"), 4.f) : 4.f;
            C.SwiftMoveSpeedBonus = PickShieldSlamTier(R, N, TEXT("swiftMoveSpeedRank1"), 15.f, TEXT("swiftMoveSpeedRank2"), 25.f) * 0.01f;
        }

        // Core A: 气浪重锤 (galeBlastCore)
        if (RankOf(TEXT("galeBlastCore")) > 0)
        {
            const auto* N = NodeOf(TEXT("galeBlastCore"));
            C.bGaleBlastCore = true;
            C.GaleWaveRangeCM = (N ? N->Param(TEXT("waveRangeMeters"), 8.f) : 8.f) * 100.f;
            C.GaleWaveDamageRatio = (N ? N->Param(TEXT("waveDamagePercent"), 105.f) : 105.f) * 0.01f;
            C.GaleWaveToughness = N ? N->Param(TEXT("waveToughness"), 320.f) : 320.f;
            C.GaleWaveKnockbackCM = N ? N->Param(TEXT("waveKnockbackCM"), 260.f) : 260.f;
            C.BrokenExecuteBonus = (N ? N->Param(TEXT("brokenExecuteBonusPercent"), 45.f) : 45.f) * 0.01f;
        }
        // Core B: 铁壁反杀 (bastionCounterCore, mutually exclusive with Core A)
        else if (RankOf(TEXT("bastionCounterCore")) > 0)
        {
            const auto* N = NodeOf(TEXT("bastionCounterCore"));
            C.bBastionCounterCore = true;
            C.AftershockDelaySeconds = N ? N->Param(TEXT("aftershockDelaySeconds"), 0.28f) : 0.28f;
            C.AftershockRadiusCM = (N ? N->Param(TEXT("aftershockRadiusMeters"), 4.2f) : 4.2f) * 100.f;
            C.AftershockDamageRatio = (N ? N->Param(TEXT("aftershockDamagePercent"), 95.f) : 95.f) * 0.01f;
            C.AftershockToughness = N ? N->Param(TEXT("aftershockToughness"), 260.f) : 260.f;
            C.AftershockWeaknessStacks = FMath::Max(1, FMath::RoundToInt(N ? N->Param(TEXT("aftershockWeaknessStacks"), 2.f) : 2.f));
            C.BastionSeconds = N ? N->Param(TEXT("bastionSeconds"), 5.f) : 5.f;
            C.BastionGuardStaminaReduction = (N ? N->Param(TEXT("bastionGuardStaminaReductionPercent"), 40.f) : 40.f) * 0.01f;
            C.BastionParryWindowBonus = (N ? N->Param(TEXT("bastionParryWindowBonusPercent"), 25.f) : 25.f) * 0.01f;
            C.ParryWaveRadiusCM = (N ? N->Param(TEXT("parryWaveRadiusMeters"), 3.2f) : 3.2f) * 100.f;
            C.ParryWaveDamageRatio = (N ? N->Param(TEXT("parryWaveDamagePercent"), 70.f) : 70.f) * 0.01f;
            C.ParryWaveToughness = N ? N->Param(TEXT("parryWaveToughness"), 240.f) : 240.f;
            C.ParryWaveKnockbackCM = N ? N->Param(TEXT("parryWaveKnockbackCM"), 180.f) : 180.f;
        }
    }

    const auto Mods = ColdSteelMelee::EquippedModifiers(this);
    const float BaseRaw = C.Damage + Strength * StrFactor + ShieldPhysDef * DefFactor;
    C.Damage = FMath::RoundToFloat(BaseRaw * (1.f + MasteryBonus) * (1.f + SpecDamageBonus) * float(Mods.AllAttackDamage) * ShieldModDamageMul);
    C.KnockbackCM *= float(Mods.AllAttackKnockback);
    C.RangeCM *= float(Mods.MartialRange);
    C.CooldownSeconds = FMath::Max(2.0f, (C.CooldownSeconds - SpecCooldownReduction) * float(Mods.MartialCooldownMultiplier()) * ShieldModCooldownMul);
    C.StaminaCost = float(ColdSteelMelee::ModifiedAttackStamina(
        C.StaminaCost * (1.f - SpecStaminaReduction), Mods.Stamina, ColdSteelMelee::TemporaryModifiers(this).Stamina, this));

    // Live runtime combat buffs (only applied on live cast queries AtLevel < 0, not static level tables).
    if (AtLevel < 0 && CurrentPawn.IsValid())
    {
        if (const auto* Status = CurrentPawn->FindComponentByClass<UCombatStatusFormula>())
        {
            float LiveDmgBonus = 0.f;
            float LiveToughBonus = 0.f;
            bool bFreeStam = false;
            if (Status->HasShieldChargeMomentum())
            {
                LiveDmgBonus += Status->ShieldChargeMomentumDamageBonus();
                LiveToughBonus += Status->ShieldChargeMomentumToughnessBonus();
                bFreeStam = true;
            }
            if (Status->HasShieldSlamParryCounter())
            {
                LiveDmgBonus += Status->ShieldSlamParryCounterDamageBonus();
                LiveToughBonus += Status->ShieldSlamParryCounterToughnessBonus();
                bFreeStam = true;
            }
            if (Status->HasShieldThrowDuelistTempo())
            {
                bFreeStam = true;
            }
            if (LiveDmgBonus > 0.f) C.Damage = FMath::RoundToFloat(C.Damage * (1.f + LiveDmgBonus));
            C.ToughnessDamage += LiveToughBonus;
            if (bFreeStam) C.StaminaCost = 0.f;
        }
    }
    return C;
}

bool UColdSteelStatusModel::CommitShieldSlamCast(const FShieldSlamCast& Cast)
{
    if (!ActiveShield() || MasteryProgress(ShieldSlam::SkillId).Level < 1 || ShieldSlamCooldown() > 0.f)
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
    Current.ShieldSlamCooldown = HasNoAbilityCooldown() ? 0.f : Cast.CooldownSeconds;
    Current.ShieldSlamCooldownDuration = Current.ShieldSlamCooldown;
    Current.MartialCooldownRevision = FMath::Min(Current.MartialCooldownRevision, MAX_int64 - 1) + 1;
    if (CurrentPawn.IsValid())
    {
        if (auto* Status = CurrentPawn->FindComponentByClass<UCombatStatusFormula>())
        {
            if (Status->HasShieldChargeMomentum()) Status->ConsumeShieldChargeMomentum(0);
            if (Status->HasShieldSlamParryCounter()) Status->ConsumeShieldSlamParryCounter();
            if (Status->HasShieldThrowDuelistTempo()) Status->ConsumeShieldThrowDuelistTempo();
        }
    }
    bTrainingDirty = true;
    TrainingFlushAccumulator = 0.f;
    if (Exhaustion) Exhaustion->ObserveStamina(Current.Stamina);
    OnStaminaChanged.Broadcast();
    return true;
}

void UColdSteelStatusModel::ApplyShieldSlamReflux(float SlamCooldownSeconds, float ChargeCooldownSeconds, float StaminaAmount)
{
    if (SlamCooldownSeconds <= 0.f && ChargeCooldownSeconds <= 0.f && StaminaAmount <= 0.f) return;
    if (CurrentPawn.IsValid() && !CurrentPawn->HasAuthority()) return;
    bool bChanged = false;
    if (SlamCooldownSeconds > 0.f && !HasNoAbilityCooldown() && Current.ShieldSlamCooldown > 0.f)
    {
        const float Next = FMath::Max(0.f, Current.ShieldSlamCooldown - SlamCooldownSeconds);
        if (Next < Current.ShieldSlamCooldown)
        {
            Current.ShieldSlamCooldown = Next;
            Current.MartialCooldownRevision = FMath::Min(Current.MartialCooldownRevision, MAX_int64 - 1) + 1;
            bChanged = true;
        }
    }
    if (ChargeCooldownSeconds > 0.f && !HasNoAbilityCooldown() && Current.ShieldChargeCooldown > 0.f)
    {
        const float Next = FMath::Max(0.f, Current.ShieldChargeCooldown - ChargeCooldownSeconds);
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

void UColdSteelStatusModel::ResetShieldSlamCooldown()
{
    if (CurrentPawn.IsValid() && !CurrentPawn->HasAuthority()) return;
    if (Current.ShieldSlamCooldown <= 0.f && Current.ShieldSlamCooldownDuration <= 0.f) return;
    Current.ShieldSlamCooldown = 0.f;
    Current.ShieldSlamCooldownDuration = 0.f;
    Current.MartialCooldownRevision = FMath::Min(Current.MartialCooldownRevision, MAX_int64 - 1) + 1;
    bTrainingDirty = true;
    TrainingFlushAccumulator = 0.f;
    OnStaminaChanged.Broadcast();
}

void UColdSteelStatusModel::ApplyShieldSlamReceipt(double TotalSpent, float Cooldown, float Duration, int64 Revision, double ServerAt)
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
        Current.ShieldSlamCooldown = NetCast::RemainingCooldown(Cooldown, ServerAt, Now);
        Current.ShieldSlamCooldownDuration = Duration;
        Current.MartialCooldownRevision = Revision;
    }
    bTrainingDirty = true;
    TrainingFlushAccumulator = 0.f;
    OnStaminaChanged.Broadcast();
}

void UColdSteelStatusModel::TrainShieldSlam(int32 Hits, int32 Kills)
{
    const auto& D = MasteryDefinition(ShieldSlam::SkillId);
    const int32 SlamLevel = MasteryProgress(D.Id).Level;
    const auto& MasteryDef = MasteryDefinition(ShieldSlam::MasterySkillId);
    const int32 MasteryLevel = MasteryProgress(MasteryDef.Id).Level;

    int32 SlamXP = 0;
    if (SlamLevel >= 1 && SlamLevel < D.MaxLevel)
    {
        SlamXP = FMath::Max(0, D.UseExperience);
        if (Hits >= 2) SlamXP += FMath::Max(0, D.MultiHitExperience);
        else if (Hits == 1) SlamXP += FMath::Max(0, D.HitExperience);
        if (Kills >= 2) SlamXP += FMath::Max(0, D.ShieldSlam.MultiKillExperience);
        else if (Kills == 1) SlamXP += FMath::Max(0, D.KillExperience);
    }

    int32 MasteryXP = 0;
    if (MasteryLevel >= 1 && MasteryLevel < MasteryDef.MaxLevel && (Hits > 0 || Kills > 0))
    {
        MasteryXP += Hits * FMath::Max(0, MasteryDef.HitExperience);
        if (Hits >= 2) MasteryXP += FMath::Max(0, MasteryDef.MultiHitExperience);
        MasteryXP += Kills * FMath::Max(0, MasteryDef.KillExperience);
    }

    if (SlamXP <= 0 && MasteryXP <= 0) return;
    SyncRuntime();
    auto P = Snapshot();
    if (SlamXP > 0) ColdSteelSkills::AddExperience(P, D, SlamXP);
    if (MasteryXP > 0) ColdSteelSkills::AddExperience(P, MasteryDef, MasteryXP);
    StageTraining(MoveTemp(P));
}

void UColdSteelStatusModel::TrainShieldMastery(int32 Experience)
{
    if (Experience <= 0) return;
    const auto& D = MasteryDefinition(ShieldSlam::MasterySkillId);
    const int32 SkillLevel = MasteryProgress(D.Id).Level;
    if (SkillLevel < 1 || SkillLevel >= D.MaxLevel) return;
    SyncRuntime();
    auto P = Snapshot();
    ColdSteelSkills::AddExperience(P, D, Experience);
    StageTraining(MoveTemp(P));
}
