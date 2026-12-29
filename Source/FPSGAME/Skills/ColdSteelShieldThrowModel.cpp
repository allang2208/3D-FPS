#include "../UI/ColdSteelStatusModel.h"
#include "ColdSteelSkillRules.h"
#include "ColdSteelSkillTree.h"
#include "NetCastUtils.h"
#include "../Weapons/ShieldStats.h"
#include "../Weapons/MeleeWeaponStats.h"
#include "../Weapons/GunsmithSystem.h"
#include "../Weapons/WeaponReloadStages.h"
#include "../Multiplayer/ColdSteelPlayerState.h"
#include "../Multiplayer/UppercutStaminaReceipt.h"
#include "../Movement/FPSExhaustionComponent.h"
#include "../FPSGAMECharacter.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"
#include "Dom/JsonObject.h"
#include "GameFramework/GameStateBase.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"

namespace
{
float PickShieldThrowTier(int32 Rank, const ColdSteelSkillTree::FSpecNode* Node,
    const TCHAR* Key1, float Def1, const TCHAR* Key2, float Def2, const TCHAR* Key3 = nullptr, float Def3 = 0.f)
{
    if (Rank <= 0) return 0.f;
    if (Rank == 1) return Node ? Node->Param(Key1, Def1) : Def1;
    if (Rank == 2 || !Key3) return Node ? Node->Param(Key2, Def2) : Def2;
    return Node ? Node->Param(Key3, Def3) : Def3;
}
}

FShieldThrowCast UColdSteelStatusModel::ShieldThrowStats(int32 AtLevel, bool bApplySpecs) const
{
    const auto& D = MasteryDefinition(ShieldThrow::SkillId);
    const int32 SkillLevel = FMath::Clamp(AtLevel < 0 ? MasteryProgress(D.Id).Level : AtLevel, 1, D.MaxLevel);
    const float Alpha = float(SkillLevel - 1) / FMath::Max(1, D.MaxLevel - 1);
    FShieldThrowCast C = ShieldThrow::EvaluateBase(D.ShieldThrow, SkillLevel, D.MaxLevel);

    const float Strength = float(Attribute(TEXT("str")));
    const float StrFactor = FMath::Lerp(D.ShieldThrow.StrengthFactorBase, D.ShieldThrow.StrengthFactorMax, Alpha);
    const float DefFactor = FMath::Lerp(D.ShieldThrow.ShieldDefenseFactorBase, D.ShieldThrow.ShieldDefenseFactorMax, Alpha);

    float ShieldPhysDef = 0.f;
    float ShieldModDamageMul = 1.f;
    float ShieldModCooldownMul = 1.f;
    if (const FColdSteelItem* Shield = ActiveShield())
    {
        const FShieldStats ShieldEval = ColdSteelShield::Evaluate(*Shield, this);
        ShieldPhysDef = float(ShieldEval.PhysicalDefense);
        // 复仇飞盾属于投掷飞盾武技，仅受通用盾技伤害倍率与飞盾专属伤害倍率影响，不叠加 non_throw_shield_skill_damage_mult；
        // 冷却同时受通用盾技冷却倍率与复仇飞盾专属冷却倍率（如轻型缠皮铁杆握把）乘算影响。
        ShieldModDamageMul = float(ShieldEval.Modifiers.SkillDamage * ShieldEval.Modifiers.ThrowDamage);
        ShieldModCooldownMul = float(ShieldEval.Modifiers.SkillCooldown * ShieldEval.Modifiers.ShieldThrowCooldown);
        C.ModBleedChance = float(ShieldEval.Modifiers.ThrowBleedChance);
        C.ModBleedStacks = ShieldEval.Modifiers.ThrowBleedStacks;
        C.ModBleedDurationSeconds = ShieldEval.Modifiers.ThrowBleedSeconds > 0.
            ? float(ShieldEval.Modifiers.ThrowBleedSeconds) : 5.f;
    }
    C.ShieldPhysicalDefense = ShieldPhysDef;

    const float MasteryBonus = MasteryEffect(ShieldThrow::MasterySkillId).DamagePercent;
    C.ShieldMasteryBonus = MasteryBonus;

    float SpecDamageBonus = 0.f;
    float SpecStaminaReduction = 0.f;
    float SpecCooldownReduction = 0.f;
    if (bApplySpecs)
    {
        const auto* Spec = ColdSteelSkillTree::FindSpec(ShieldThrow::SkillId);
        auto RankOf = [&](const TCHAR* NodeId) -> int32 { return SpecRank(ShieldThrow::SkillId, FName(NodeId)); };
        auto NodeOf = [&](const TCHAR* NodeId) -> const ColdSteelSkillTree::FSpecNode* { return Spec ? Spec->Find(FName(NodeId)) : nullptr; };

        // Row 1 Col 0: 连环弹射 (chainMomentum)
        if (const int32 R = RankOf(TEXT("chainMomentum")); R > 0)
        {
            const auto* N = NodeOf(TEXT("chainMomentum"));
            C.RicochetRadiusCM *= (1.f + float(R) * (N ? N->Param(TEXT("ricochetRadiusPercentPerRank"), 12.f) : 12.f) * 0.01f);
            C.WallBankSearchRadiusCM += float(R) * (N ? N->Param(TEXT("wallBankRadiusMetersPerRank"), 1.0f) : 1.0f) * 100.f;
            C.ToughnessDamage += float(R) * (N ? N->Param(TEXT("toughnessBonusPerRank"), 60.f) : 60.f);
            const int32 MaxR = N ? FMath::Max(1, N->MaxRank) : 3;
            if (R >= MaxR)
            {
                C.MaxTargets += FMath::Max(0, FMath::RoundToInt(N ? N->Param(TEXT("bonusMaxTargetsAtMaxRank"), 1.f) : 1.f));
            }
        }

        // Row 1 Col 1: 递进震裂 (escalatingImpact)
        if (const int32 R = RankOf(TEXT("escalatingImpact")); R > 0)
        {
            const auto* N = NodeOf(TEXT("escalatingImpact"));
            SpecDamageBonus += PickShieldThrowTier(R, N,
                TEXT("damageRank1"), 10.f, TEXT("damageRank2"), 18.f, TEXT("damageRank3"), 26.f) * 0.01f;
            C.BounceDamageBonusPerHit = PickShieldThrowTier(R, N,
                TEXT("bounceBonusRank1"), 5.f, TEXT("bounceBonusRank2"), 10.f, TEXT("bounceBonusRank3"), 15.f) * 0.01f;
            C.BounceMaxStacks = FMath::Max(1, FMath::RoundToInt(N ? N->Param(TEXT("bounceMaxStacks"), 4.f) : 4.f));
            C.ArmorCorrosionStacks = FMath::Max(1, FMath::RoundToInt(PickShieldThrowTier(R, N,
                TEXT("armorCorrosionRank1"), 2.f, TEXT("armorCorrosionRank2"), 3.f, TEXT("armorCorrosionRank3"), 4.f)));
            C.CritVulnerabilityStacks = FMath::Max(1, FMath::RoundToInt(PickShieldThrowTier(R, N,
                TEXT("critVulnRank1"), 1.f, TEXT("critVulnRank2"), 2.f, TEXT("critVulnRank3"), 3.f)));
        }

        // Row 2 Col 0: 归盾铁护 (returningAegis)
        if (const int32 R = RankOf(TEXT("returningAegis")); R > 0)
        {
            const auto* N = NodeOf(TEXT("returningAegis"));
            C.InFlightDamageReduction = PickShieldThrowTier(R, N,
                TEXT("inFlightDrRank1"), 12.f, TEXT("inFlightDrRank2"), 20.f, TEXT("inFlightDrRank3"), 28.f) * 0.01f;
            C.AegisDefenseMultiplier = PickShieldThrowTier(R, N,
                TEXT("aegisDefMulRank1"), 1.6f, TEXT("aegisDefMulRank2"), 2.4f, TEXT("aegisDefMulRank3"), 3.2f);
            C.AegisMaxHpCapRatio = PickShieldThrowTier(R, N,
                TEXT("aegisCapHpRank1"), 22.f, TEXT("aegisCapHpRank2"), 30.f, TEXT("aegisCapHpRank3"), 38.f) * 0.01f;
            C.AegisSeconds = N ? N->Param(TEXT("aegisSeconds"), 6.f) : 6.f;
        }

        // Row 2 Col 1: 单手协战 (oneHandSynergy)
        if (const int32 R = RankOf(TEXT("oneHandSynergy")); R > 0)
        {
            const auto* N = NodeOf(TEXT("oneHandSynergy"));
            C.SynergyActionSpeedBonus = PickShieldThrowTier(R, N,
                TEXT("actionSpeedRank1"), 14.f, TEXT("actionSpeedRank2"), 24.f) * 0.01f;
            C.SynergyRightHandDamageBonus = PickShieldThrowTier(R, N,
                TEXT("rightHandDamageRank1"), 15.f, TEXT("rightHandDamageRank2"), 28.f) * 0.01f;
            C.SynergyPostCatchSeconds = N ? N->Param(TEXT("postCatchSeconds"), 3.5f) : 3.5f;
            C.CatchStaminaRestore = PickShieldThrowTier(R, N,
                TEXT("catchStaminaRank1"), 10.f, TEXT("catchStaminaRank2"), 18.f);
            C.CatchPistolReloadRatio = PickShieldThrowTier(R, N,
                TEXT("catchReloadPercentRank1"), 30.f, TEXT("catchReloadPercentRank2"), 60.f) * 0.01f;
        }

        // Row 3 Col 0: 疾旋远投 (hyperSpin)
        if (const int32 R = RankOf(TEXT("hyperSpin")); R > 0)
        {
            const auto* N = NodeOf(TEXT("hyperSpin"));
            C.FlightSpeedCMPerSec *= (1.f + float(R) * (N ? N->Param(TEXT("speedPercentPerRank"), 12.f) : 12.f) * 0.01f);
            C.RangeCM *= (1.f + float(R) * (N ? N->Param(TEXT("rangePercentPerRank"), 15.f) : 15.f) * 0.01f);
            SpecStaminaReduction = FMath::Clamp(float(R) * (N ? N->Param(TEXT("staminaReductionPercentPerRank"), 10.f) : 10.f) * 0.01f, 0.f, 0.7f);
        }

        // Row 3 Col 1: 回旋涌流 (cycloneReflux)
        if (const int32 R = RankOf(TEXT("cycloneReflux")); R > 0)
        {
            const auto* N = NodeOf(TEXT("cycloneReflux"));
            SpecCooldownReduction = PickShieldThrowTier(R, N,
                TEXT("cooldownBonusRank1"), 1.0f, TEXT("cooldownBonusRank2"), 2.0f);
            C.RefluxCooldownRefund = PickShieldThrowTier(R, N,
                TEXT("cooldownRefundRank1"), 0.6f, TEXT("cooldownRefundRank2"), 1.1f);
            C.RefluxOtherShieldCdRefund = PickShieldThrowTier(R, N,
                TEXT("otherShieldCdRefundRank1"), 0.4f, TEXT("otherShieldCdRefundRank2"), 0.7f);
            C.RefluxStaminaRefund = PickShieldThrowTier(R, N,
                TEXT("staminaRefundRank1"), 4.f, TEXT("staminaRefundRank2"), 7.f);
            C.RefluxMaxTriggers = FMath::Max(1, FMath::RoundToInt(N ? N->Param(TEXT("maxTriggersPerCast"), 5.f) : 5.f));
            C.SwiftMinHits = FMath::Max(1, FMath::RoundToInt(N ? N->Param(TEXT("swiftMinHits"), 3.f) : 3.f));
            C.SwiftSeconds = N ? N->Param(TEXT("swiftSeconds"), 4.f) : 4.f;
            C.SwiftMoveSpeedBonus = PickShieldThrowTier(R, N,
                TEXT("swiftMoveSpeedRank1"), 15.f, TEXT("swiftMoveSpeedRank2"), 25.f) * 0.01f;
        }

        // Core A: 裁决震环 (judgmentVortexCore)
        if (RankOf(TEXT("judgmentVortexCore")) > 0)
        {
            const auto* N = NodeOf(TEXT("judgmentVortexCore"));
            C.bJudgmentVortexCore = true;
            C.VortexRadiusCM = (N ? N->Param(TEXT("waveRadiusMeters"), 3.8f) : 3.8f) * 100.f;
            C.VortexDamageRatio = (N ? N->Param(TEXT("waveDamagePercent"), 95.f) : 95.f) * 0.01f;
            C.VortexToughness = N ? N->Param(TEXT("waveToughness"), 280.f) : 280.f;
            C.VortexStunSeconds = N ? N->Param(TEXT("waveStunSeconds"), 1.2f) : 1.2f;
            C.VortexWeaknessStacks = FMath::Max(1, FMath::RoundToInt(N ? N->Param(TEXT("waveWeaknessStacks"), 2.f) : 2.f));
            C.BankVortexRadiusCM = (N ? N->Param(TEXT("bankWaveRadiusMeters"), 4.5f) : 4.5f) * 100.f;
            C.BankVortexDamageRatio = (N ? N->Param(TEXT("bankWaveDamagePercent"), 125.f) : 125.f) * 0.01f;
            C.BankVortexToughness = N ? N->Param(TEXT("bankWaveToughness"), 360.f) : 360.f;
            C.BrokenExecuteBonus = (N ? N->Param(TEXT("brokenExecuteBonusPercent"), 40.f) : 40.f) * 0.01f;
        }
        // Core B: 多重弹射 (boomerangDuelistCore, mutually exclusive with Core A)
        else if (RankOf(TEXT("boomerangDuelistCore")) > 0)
        {
            const auto* N = NodeOf(TEXT("boomerangDuelistCore"));
            C.bBoomerangDuelistCore = true;
            C.ReturnSweepDamageRatio = (N ? N->Param(TEXT("returnSweepDamagePercent"), 50.f) : 50.f) * 0.01f;
            C.ReturnSweepToughness = N ? N->Param(TEXT("returnSweepToughness"), 120.f) : 120.f;
            C.ReturnSweepStunSeconds = N ? N->Param(TEXT("returnSweepStunSeconds"), 0.5f) : 0.5f;
            const float ReboundM = N ? N->Param(TEXT("surfaceReboundRadiusMeters"), N->Param(TEXT("lonePingPongDistanceMeters"), 4.8f)) : 4.8f;
            C.LonePingPongDistanceCM = FMath::Clamp(ReboundM * 100.f, 240.f, 650.f);
            C.LonePingPongDamageRatio = (N ? N->Param(TEXT("repeatHitDamagePercent"), N->Param(TEXT("lonePingPongDamagePercent"), 55.f)) : 55.f) * 0.01f;
            C.RepeatHitDamageRatio2 = (N ? N->Param(TEXT("repeatHitDamageRank2"), 40.f) : 40.f) * 0.01f;
            C.RepeatHitDamageRatioFloor = (N ? N->Param(TEXT("repeatHitDamageFloor"), 30.f) : 30.f) * 0.01f;
            C.LonePingPongToughness = N ? N->Param(TEXT("repeatHitToughness"), N->Param(TEXT("lonePingPongToughness"), 120.f)) : 120.f;
            C.RepeatHitToughness2 = N ? N->Param(TEXT("repeatHitToughnessRank2"), 90.f) : 90.f;
            C.RepeatHitToughnessFloor = N ? N->Param(TEXT("repeatHitToughnessFloor"), 70.f) : 70.f;
            C.RepeatHitStunSeconds = N ? N->Param(TEXT("repeatHitStunSeconds"), 0.4f) : 0.4f;
            C.CatchMinHitsForTempo = FMath::Max(1, FMath::RoundToInt(N ? N->Param(TEXT("catchMinHitsForTempo"), 2.f) : 2.f));
            C.CatchCdPercentRefund = (N ? N->Param(TEXT("catchCdPercentRefund"), 20.f) : 20.f) * 0.01f;
            C.FreeShieldSkillSeconds = N ? N->Param(TEXT("freeShieldSkillSeconds"), 5.f) : 5.f;
        }
    }

    const auto Mods = ColdSteelMelee::EquippedModifiers(this);
    const float BaseRaw = C.Damage + Strength * StrFactor + ShieldPhysDef * DefFactor;
    C.Damage = FMath::RoundToFloat(BaseRaw * (1.f + MasteryBonus) * (1.f + SpecDamageBonus) * float(Mods.AllAttackDamage) * ShieldModDamageMul);
    C.KnockbackCM *= float(Mods.AllAttackKnockback);
    C.CooldownSeconds = FMath::Max(2.0f, (C.CooldownSeconds - SpecCooldownReduction) * float(Mods.MartialCooldownMultiplier()) * ShieldModCooldownMul);
    C.StaminaCost = float(ColdSteelMelee::ModifiedAttackStamina(
        C.StaminaCost * (1.f - SpecStaminaReduction), Mods.Stamina, ColdSteelMelee::TemporaryModifiers(this).Stamina, this));
    return C;
}

bool UColdSteelStatusModel::CommitShieldThrowCast(const FShieldThrowCast& Cast)
{
    if (!ActiveShield() || MasteryProgress(ShieldThrow::SkillId).Level < 1 || ShieldThrowCooldown() > 0.f)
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
    Current.ShieldThrowCooldown = HasNoAbilityCooldown() ? 0.f : Cast.CooldownSeconds;
    Current.ShieldThrowCooldownDuration = Current.ShieldThrowCooldown;
    Current.MartialCooldownRevision = FMath::Min(Current.MartialCooldownRevision, MAX_int64 - 1) + 1;
    bTrainingDirty = true;
    TrainingFlushAccumulator = 0.f;
    if (Exhaustion) Exhaustion->ObserveStamina(Current.Stamina);
    OnStaminaChanged.Broadcast();
    return true;
}

void UColdSteelStatusModel::ApplyShieldThrowReceipt(double TotalSpent, float Cooldown, float Duration, int64 Revision, double ServerAt)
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
        Current.ShieldThrowCooldown = NetCast::RemainingCooldown(Cooldown, ServerAt, Now);
        Current.ShieldThrowCooldownDuration = Duration;
        Current.MartialCooldownRevision = Revision;
    }
    bTrainingDirty = true;
    TrainingFlushAccumulator = 0.f;
    OnStaminaChanged.Broadcast();
}

void UColdSteelStatusModel::ApplyShieldThrowReflux(float ThrowCooldownSeconds, float OtherShieldCooldownSeconds,
    float StaminaAmount, float ThrowPercentRefund)
{
    if (ThrowCooldownSeconds <= 0.f && OtherShieldCooldownSeconds <= 0.f && StaminaAmount <= 0.f && ThrowPercentRefund <= 0.f)
        return;
    if (CurrentPawn.IsValid() && !CurrentPawn->HasAuthority()) return;
    bool bChanged = false;
    if (!HasNoAbilityCooldown() && Current.ShieldThrowCooldown > 0.f && (ThrowCooldownSeconds > 0.f || ThrowPercentRefund > 0.f))
    {
        float Next = FMath::Max(0.f, Current.ShieldThrowCooldown - FMath::Max(0.f, ThrowCooldownSeconds));
        if (ThrowPercentRefund > 0.f)
            Next *= FMath::Clamp(1.f - ThrowPercentRefund, 0.f, 1.f);
        if (Next < Current.ShieldThrowCooldown)
        {
            Current.ShieldThrowCooldown = Next;
            Current.MartialCooldownRevision = FMath::Min(Current.MartialCooldownRevision, MAX_int64 - 1) + 1;
            bChanged = true;
        }
    }
    if (OtherShieldCooldownSeconds > 0.f && !HasNoAbilityCooldown())
    {
        if (Current.ShieldSlamCooldown > 0.f)
        {
            Current.ShieldSlamCooldown = FMath::Max(0.f, Current.ShieldSlamCooldown - OtherShieldCooldownSeconds);
            Current.MartialCooldownRevision = FMath::Min(Current.MartialCooldownRevision, MAX_int64 - 1) + 1;
            bChanged = true;
        }
        if (Current.ShieldChargeCooldown > 0.f)
        {
            Current.ShieldChargeCooldown = FMath::Max(0.f, Current.ShieldChargeCooldown - OtherShieldCooldownSeconds);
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

int32 UColdSteelStatusModel::TopOffShieldThrowPistolMagazine(float Fraction)
{
    if (Fraction <= 0.f || !CurrentPawn.IsValid() || !CurrentPawn->HasAuthority()) return 0;
    const FColdSteelItem* Main = Equipped();
    if (!Main || !ColdSteelInventory::IsDualPistol(*Main)) return 0;
    const auto* Gunsmith = GetGameInstance() ? GetGameInstance()->GetSubsystem<UGunsmithSystem>() : nullptr;
    if (!Gunsmith) return 0;
    const int32 Capacity = Gunsmith->CalculateItem(*Main, Gunsmith->Installed(*Main)).Capacity;
    if (Capacity <= 0) return 0;

    const FString MainId = Main->InstanceId;
    SyncRuntime();
    auto State = Snapshot();
    auto* Gun = State.Items.FindByPredicate([&](const FColdSteelItem& I) { return I.InstanceId == MainId; });
    if (!Gun) return 0;
    const int32 Missing = FMath::Max(0, Capacity - Gun->Magazine);
    if (Missing <= 0) return 0;

    const FString AmmoId = AmmoDefinitionFor(*Gun);
    const int32 Want = FMath::Min(Missing, FMath::Max(1, FMath::CeilToInt(float(Capacity) * FMath::Clamp(Fraction, 0.f, 1.f))));
    const int32 Taken = int32(FMath::Min<int64>(Want, State.AmmoPouch.FindRef(AmmoId)));
    if (Taken <= 0) return 0;

    State.AmmoPouch.FindOrAdd(AmmoId) -= Taken;
    Gun->Magazine += Taken;
    Gun->LoadedAmmoType = AmmoId;
    if (Gun->Definition == TEXT("ue_dan_wesson715") || Gun->Definition == TEXT("ue_rsh12"))
    {
        const int32 PrevCases = int32(ColdSteelInventory::Number(*Gun, TEXT("revolver_case_count"), 0));
        TSharedPtr<FJsonObject> Obj;
        if (FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Gun->Data), Obj) && Obj)
        {
            Obj->SetNumberField(TEXT("revolver_case_count"), FMath::Max(Gun->Magazine, PrevCases));
            Gun->Data.Reset();
            FJsonSerializer::Serialize(Obj.ToSharedRef(), TJsonWriterFactory<>::Create(&Gun->Data));
        }
    }
    WeaponReloadStages::SetNeedsCycle(*Gun, 0);
    if (!CommitState(MoveTemp(State))) return 0;
    return Taken;
}

void UColdSteelStatusModel::TrainShieldThrow(int32 Hits, int32 Kills)
{
    const auto& D = MasteryDefinition(ShieldThrow::SkillId);
    const int32 ThrowLevel = MasteryProgress(D.Id).Level;
    const auto& MasteryDef = MasteryDefinition(ShieldThrow::MasterySkillId);
    const int32 MasteryLevel = MasteryProgress(MasteryDef.Id).Level;

    int32 ThrowXP = 0;
    if (ThrowLevel >= 1 && ThrowLevel < D.MaxLevel)
    {
        ThrowXP = FMath::Max(0, D.UseExperience);
        if (Hits >= 2) ThrowXP += FMath::Max(0, D.MultiHitExperience);
        else if (Hits == 1) ThrowXP += FMath::Max(0, D.HitExperience);
        if (Kills >= 2) ThrowXP += FMath::Max(0, D.ShieldThrow.MultiKillExperience);
        else if (Kills == 1) ThrowXP += FMath::Max(0, D.KillExperience);
    }

    int32 MasteryXP = 0;
    if (MasteryLevel >= 1 && MasteryLevel < MasteryDef.MaxLevel && (Hits > 0 || Kills > 0))
    {
        MasteryXP += Hits * FMath::Max(0, MasteryDef.HitExperience);
        if (Hits >= 2) MasteryXP += FMath::Max(0, MasteryDef.MultiHitExperience);
        MasteryXP += Kills * FMath::Max(0, MasteryDef.KillExperience);
    }

    if (ThrowXP <= 0 && MasteryXP <= 0) return;
    SyncRuntime();
    auto P = Snapshot();
    if (ThrowXP > 0) ColdSteelSkills::AddExperience(P, D, ThrowXP);
    if (MasteryXP > 0) ColdSteelSkills::AddExperience(P, MasteryDef, MasteryXP);
    StageTraining(MoveTemp(P));
}
