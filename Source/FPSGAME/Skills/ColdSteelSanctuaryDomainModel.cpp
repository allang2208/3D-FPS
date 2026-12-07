#include "SanctuaryDomainTypes.h"
#include "ColdSteelSpellRewards.h"
#include "ColdSteelSpellCrafting.h"
#include "ColdSteelSpellFeedback.h"
#include "ColdSteelSkillRules.h"
#include "ColdSteelSkillTree.h"
#include "HolyLightDamage.h"
#include "HolyLightTargets.h"
#include "FPSHolyRenewalComponent.h"
#include "../UI/ColdSteelStatusModel.h"
#include "../UI/ColdSteelEnhancementSystem.h"
#include "../Combat/CombatFormulaRuntime.h"
#include "../Combat/CombatStatusFormula.h"
#include "../Weapons/MeleeWeaponStats.h"
#include "../Monsters/MonsterCombatComponent.h"
#include "../Dungeons/WardBreakableGlass.h"
#include "Components/PrimitiveComponent.h"
#include "Engine/GameInstance.h"
#include "Kismet/GameplayStatics.h"

FColdSteelSkillProgress UColdSteelStatusModel::SanctuaryDomainProgress() const
{
    return Current.Skills.FindRef(SanctuaryDomainSkill.Id);
}

FSanctuaryDomainCast UColdSteelStatusModel::SanctuaryDomainStats(int32 AtLevel, bool bApplySpecs) const
{
    const auto& T = SanctuaryDomainSkill.SanctuaryDomain;
    const int32 L = FMath::Clamp(AtLevel < 0 ? SanctuaryDomainProgress().Level : AtLevel, 1, SanctuaryDomainSkill.MaxLevel);
    const float K = float(L - 1);
    const float G = K / float(FMath::Max(1, SanctuaryDomainSkill.MaxLevel - 1));
    const double Matk = Derived(TEXT("matk"));
    const double Int = Attribute(TEXT("int"));
    const double Wis = Attribute(TEXT("wis"));

    FSanctuaryDomainCast C;
    C.bRequiresStaff = T.bRequiresStaff;
    C.ZombieMultiplier = T.ZombieMultiplier;
    C.RadiusCM = (T.RadiusBase + float(L) * T.RadiusPerLevel) * T.UnitsToCM;
    C.Duration = T.DurationBase + G * T.DurationGrowth;
    C.TickSeconds = FMath::Max(.15f, T.TickSeconds);
    C.CleanseIntervalSeconds = FMath::Max(.5f, T.CleanseIntervalSeconds);
    C.Cooldown = FMath::Max(2.f, T.Cooldown - G * T.CooldownReduction);
    C.CriticalChance = Derived(TEXT("crit"));
    C.CriticalDamageBonus = CriticalStrikeEffect().CriticalDamageBonus;

    const auto Rune = ColdSteelMelee::EquippedModifiers(this);
    C.MagicDamageBonus = (1.f + SetEffect(TEXT("magicDamage"))) * Rune.MagicDamage - 1.f;

    double DamageFactor = 1.0, HealFactor = 1.0, RadiusFactor = 1.0, CooldownReduction = 0.0;
    float LightUndeadBonus = 0.f, HealShieldBonus = 0.f;
    const int32 Chain = ColdSteelSpellCrafting::ChainSpellStacks(RuntimePawn());
    if (const auto* Item = Equipped(); Item && ColdSteelInventory::Text(*Item, TEXT("weaponType")) == TEXT("staff"))
    {
        if (auto* E = GetGameInstance()->GetSubsystem<UColdSteelEnhancementSystem>())
        {
            auto Craft = [&](const TCHAR* Key) { return E->CraftEffect(*Item, Key); };
            ColdSteelSpellCrafting::ApplyCriticalStats(C, *E, *Item, Chain);
            CooldownReduction = Craft(TEXT("magicCooldownPercent"));
            RadiusFactor *= 1.0 + Craft(TEXT("magicRangePercent"));
            C.CastSpeed = FMath::Max(.1f, float(1.0 + Craft(TEXT("castSpeedPercent"))));
            DamageFactor = (1.0 + Craft(TEXT("magicDamagePercent")) + Craft(TEXT("lightDamagePercent"))) * (1.0 + Chain * Craft(TEXT("chainSpellDamagePercent")));
            ColdSteelSpellCrafting::ApplyChainAndCastHaste(C, *E, *Item);
            C.RenewalStacks = FMath::Max(0, int32(Craft(TEXT("holyLightHoTStacks"))));
            C.RenewalSeconds = FMath::Max(3.f, float(E->CraftEffect(*Item, TEXT("holyLightHoTSeconds"), 3.0)));
            C.HealHasteStacks = FMath::Max(0, int32(Craft(TEXT("lightHasteStacks"))));
            C.HealHasteSeconds = FMath::Max(1.f, float(E->CraftEffect(*Item, TEXT("lightHasteDuration"), 5000.0) / 1000.0));
            LightUndeadBonus = float(FMath::Max(0.0, Craft(TEXT("lightUndeadDamagePercent"))));
            HealShieldBonus = float(FMath::Max(0.0, Craft(TEXT("magicHealShieldPercent"))));
            HealFactor += HealShieldBonus + Craft(TEXT("lightHealPercent"));
        }
    }

    const float BaseLevelMana = T.ManaBase + FMath::FloorToFloat(G * T.ManaGrowth);
    C.ManaCost = SpellManaCost(TEXT("sanctuaryDomain"), L);

    // ── 圣辉领域 8 节点双核心专精（skill-tree.json:specializations.sanctuaryDomain）──
    if (bApplySpecs)
    {
        const auto* Spec = ColdSteelSkillTree::FindSpec(TEXT("sanctuaryDomain"));
        auto NodeParam = [Spec](FName NodeId, const TCHAR* Key, float Default)
        {
            const auto* N = Spec ? Spec->Find(NodeId) : nullptr;
            return N ? N->Param(Key, Default) : Default;
        };

        // 1) 祝福路：圣泉滋养 (sanctuaryMend) + 净秽圣佑 (purifyingLight)
        const int32 MendRank = SpecRank(TEXT("sanctuaryDomain"), TEXT("sanctuaryMend"));
        if (MendRank > 0)
        {
            HealFactor *= 1.0 + double(MendRank) * double(NodeParam(TEXT("sanctuaryMend"), TEXT("healPercentPerRank"), 12.f)) / 100.0;
            C.RenewalStacks += MendRank * FMath::Max(1, FMath::RoundToInt(NodeParam(TEXT("sanctuaryMend"), TEXT("renewalStacksPerRank"), 1.f)));
            C.RenewalSeconds = FMath::Max(C.RenewalSeconds, NodeParam(TEXT("sanctuaryMend"), TEXT("renewalSeconds"), 3.f));
        }

        const int32 PurifyRank = SpecRank(TEXT("sanctuaryDomain"), TEXT("purifyingLight"));
        if (PurifyRank > 0)
        {
            C.CleanseIntervalSeconds = FMath::Max(.5f, PurifyRank >= 2
                ? NodeParam(TEXT("purifyingLight"), TEXT("cleanseIntervalRank2"), 1.1f)
                : NodeParam(TEXT("purifyingLight"), TEXT("cleanseIntervalRank1"), 1.5f));
            const float CleanseHealPct = PurifyRank >= 2
                ? NodeParam(TEXT("purifyingLight"), TEXT("cleanseHealPercentRank2"), 7.f)
                : NodeParam(TEXT("purifyingLight"), TEXT("cleanseHealPercentRank1"), 4.f);
            C.CleanseHealPercent = FMath::Clamp(CleanseHealPct / 100.f, 0.f, .35f);
            const float WardPct = PurifyRank >= 2
                ? NodeParam(TEXT("purifyingLight"), TEXT("wardReductionRank2"), 20.f)
                : NodeParam(TEXT("purifyingLight"), TEXT("wardReductionRank1"), 12.f);
            C.CleanseWardReduction = FMath::Clamp(WardPct / 100.f, 0.f, .60f);
            C.CleanseWardSeconds = FMath::Max(.5f, NodeParam(TEXT("purifyingLight"), TEXT("wardSeconds"), 4.f));
        }

        // 2) 辉光路：祝圣疆域 (sanctifiedGround) + 裁决震波 (judgmentPulse)
        const int32 GroundRank = SpecRank(TEXT("sanctuaryDomain"), TEXT("sanctifiedGround"));
        if (GroundRank > 0)
        {
            RadiusFactor *= 1.0 + double(GroundRank) * double(NodeParam(TEXT("sanctifiedGround"), TEXT("radiusPercentPerRank"), 10.f)) / 100.0;
            DamageFactor *= 1.0 + double(GroundRank) * double(NodeParam(TEXT("sanctifiedGround"), TEXT("damagePercentPerRank"), 10.f)) / 100.0;
            const float SlowPct = GroundRank >= 3
                ? NodeParam(TEXT("sanctifiedGround"), TEXT("slowPercentRank3"), 35.f)
                : GroundRank == 2
                    ? NodeParam(TEXT("sanctifiedGround"), TEXT("slowPercentRank2"), 25.f)
                    : NodeParam(TEXT("sanctifiedGround"), TEXT("slowPercentRank1"), 15.f);
            C.EnemySlowPercent = FMath::Clamp(SlowPct / 100.f, 0.f, .70f);
            C.EnemySlowSeconds = FMath::Max(.4f, NodeParam(TEXT("sanctifiedGround"), TEXT("slowSeconds"), 1.2f));
        }

        const int32 PulseRank = SpecRank(TEXT("sanctuaryDomain"), TEXT("judgmentPulse"));
        if (PulseRank > 0)
        {
            C.PulseTickPeriod = FMath::Clamp(FMath::RoundToInt(NodeParam(TEXT("judgmentPulse"), TEXT("pulseTickPeriod"), 6.f)), 2, 20);
            C.PulseDamageRatio = FMath::Clamp(PulseRank >= 2
                ? NodeParam(TEXT("judgmentPulse"), TEXT("pulseDamageRatioRank2"), 1.5f)
                : NodeParam(TEXT("judgmentPulse"), TEXT("pulseDamageRatioRank1"), .9f), .1f, 4.f);
            C.PulseToughness = FMath::Max(0.f, PulseRank >= 2
                ? NodeParam(TEXT("judgmentPulse"), TEXT("pulseToughnessRank2"), 220.f)
                : NodeParam(TEXT("judgmentPulse"), TEXT("pulseToughnessRank1"), 120.f));
            const float ShredPct = PulseRank >= 2
                ? NodeParam(TEXT("judgmentPulse"), TEXT("magicShredRank2"), 25.f)
                : NodeParam(TEXT("judgmentPulse"), TEXT("magicShredRank1"), 15.f);
            C.PulseMagicShredRatio = FMath::Clamp(ShredPct / 100.f, 0.f, .80f);
            C.PulseMagicShredSeconds = FMath::Max(.5f, NodeParam(TEXT("judgmentPulse"), TEXT("magicShredSeconds"), 4.f));
        }

        // 3) 恩泽路：长明圣烛 (extendedSanctuary) + 恩典回涌 (graceReflux)
        const int32 ExtendRank = SpecRank(TEXT("sanctuaryDomain"), TEXT("extendedSanctuary"));
        if (ExtendRank > 0)
        {
            const float ManaDiscount = float(ExtendRank) * NodeParam(TEXT("extendedSanctuary"), TEXT("manaReductionPercentPerRank"), 6.f) / 100.f;
            ColdSteelSpellCrafting::ApplySpecManaDiscount(C.ManaCost, BaseLevelMana, ManaDiscount);
            C.Duration += float(ExtendRank) * NodeParam(TEXT("extendedSanctuary"), TEXT("durationBonusPerRank"), 1.f);
            // Offset cooldown symmetrically so duration extension cannot drive uptime to 100%.
            C.Cooldown += float(ExtendRank) * NodeParam(TEXT("extendedSanctuary"), TEXT("cooldownOffsetPerRank"), 1.f);
            const float DrPct = ExtendRank >= 3
                ? NodeParam(TEXT("extendedSanctuary"), TEXT("casterDrPercentRank3"), 20.f)
                : ExtendRank == 2
                    ? NodeParam(TEXT("extendedSanctuary"), TEXT("casterDrPercentRank2"), 14.f)
                    : NodeParam(TEXT("extendedSanctuary"), TEXT("casterDrPercentRank1"), 8.f);
            C.CasterDamageReduction = FMath::Clamp(DrPct / 100.f, 0.f, .50f);
        }

        const int32 RefluxRank = SpecRank(TEXT("sanctuaryDomain"), TEXT("graceReflux"));
        if (RefluxRank > 0)
        {
            const float CdPct = FMath::Clamp((RefluxRank >= 2
                ? NodeParam(TEXT("graceReflux"), TEXT("cooldownPercentRank2"), 15.f)
                : NodeParam(TEXT("graceReflux"), TEXT("cooldownPercentRank1"), 8.f)) / 100.f, 0.f, .35f);
            C.Cooldown = FMath::Max(4.f, C.Cooldown * (1.f - CdPct));
            C.RefluxCooldownRefund = FMath::Max(0.f, RefluxRank >= 2
                ? NodeParam(TEXT("graceReflux"), TEXT("cooldownRefundRank2"), 1.3f)
                : NodeParam(TEXT("graceReflux"), TEXT("cooldownRefundRank1"), .8f));
            C.RefluxManaRefund = FMath::Max(0.f, RefluxRank >= 2
                ? NodeParam(TEXT("graceReflux"), TEXT("manaRefundRank2"), 8.f)
                : NodeParam(TEXT("graceReflux"), TEXT("manaRefundRank1"), 5.f));
            C.RefluxMaxTriggers = FMath::Clamp(FMath::RoundToInt(NodeParam(TEXT("graceReflux"), TEXT("maxTriggersPerCast"), 4.f)), 1, 10);
        }

        // 4) 核心二选一：圣城庇护 (radiantCitadelCore) vs 炽阳圣域 (blazingSanctuaryCore)
        if (SpecRank(TEXT("sanctuaryDomain"), TEXT("radiantCitadelCore")) > 0)
        {
            C.bRadiantCitadelCore = true;
            RadiusFactor *= 1.0 + double(NodeParam(TEXT("radiantCitadelCore"), TEXT("radiusBonusPercent"), 25.f)) / 100.0;
            HealFactor *= 1.0 + double(NodeParam(TEXT("radiantCitadelCore"), TEXT("healBonusPercent"), 25.f)) / 100.0;
            DamageFactor *= FMath::Max(.35, 1.0 - double(NodeParam(TEXT("radiantCitadelCore"), TEXT("damagePenaltyPercent"), 15.f)) / 100.0);
            C.OverhealShieldRatio = FMath::Clamp(NodeParam(TEXT("radiantCitadelCore"), TEXT("overhealShieldRatio"), .5f), .05f, 1.5f);
            C.OverhealShieldCapMaxHpRatio = FMath::Clamp(NodeParam(TEXT("radiantCitadelCore"), TEXT("shieldCapMaxHpRatio"), .25f) * (1.f + HealShieldBonus), .05f, .75f);
            C.OverhealShieldSeconds = FMath::Clamp(NodeParam(TEXT("radiantCitadelCore"), TEXT("shieldSeconds"), 6.f), 1.f, 20.f);
            C.AllyMoveSpeedBonus = FMath::Clamp(NodeParam(TEXT("radiantCitadelCore"), TEXT("allyMoveSpeedPercent"), 15.f) / 100.f, 0.f, .50f);
        }
        else if (SpecRank(TEXT("sanctuaryDomain"), TEXT("blazingSanctuaryCore")) > 0)
        {
            C.bBlazingSanctuaryCore = true;
            C.bAnchoredInWorld = true;
            DamageFactor *= 1.0 + double(NodeParam(TEXT("blazingSanctuaryCore"), TEXT("damageBonusPercent"), 45.f)) / 100.0;
            C.ZombieMultiplier = FMath::Max(C.ZombieMultiplier, NodeParam(TEXT("blazingSanctuaryCore"), TEXT("zombieMultiplier"), 3.2f));
            C.MagicPenetration = FMath::Clamp(C.MagicPenetration + NodeParam(TEXT("blazingSanctuaryCore"), TEXT("magicPenetrationPercent"), 25.f) / 100.f, 0.f, .95f);
            C.FinaleDamageRatio = FMath::Clamp(NodeParam(TEXT("blazingSanctuaryCore"), TEXT("finaleDamageRatio"), 3.2f), .5f, 6.f);
            C.FinaleToughness = FMath::Max(0.f, NodeParam(TEXT("blazingSanctuaryCore"), TEXT("finaleToughness"), 280.f));
            C.FinaleStunSeconds = FMath::Clamp(NodeParam(TEXT("blazingSanctuaryCore"), TEXT("finaleStunSeconds"), 1.2f), 0.f, 4.f);
        }
    }

    if (LightUndeadBonus > 0.f)
        C.ZombieMultiplier *= 1.f + LightUndeadBonus;

    const double RawDamage = double(T.DamageBase + float(L) * T.DamagePerLevel)
        + Matk * double(T.MagicBase + float(L) * T.MagicPerLevel);
    const double RawHeal = double(T.HealBase + float(L) * T.HealPerLevel)
        + (Int + Wis) * double(T.HealAttrBase + float(L) * T.HealAttrPerLevel);

    C.RadiusCM = FMath::Clamp(float(C.RadiusCM * RadiusFactor * MagicRangeMultiplier()), 180.f, 1600.f);
    C.TickDamage = FMath::Max(1.f, FMath::FloorToFloat(RawDamage * DamageFactor * MagicImplementMultiplier()));
    C.TickHeal = FMath::Max(1.f, FMath::FloorToFloat(RawHeal * HealFactor));

    ColdSteelSpellCrafting::ApplyCooldownMultipliers(C.Cooldown, CooldownReduction, SetEffect(TEXT("cooldown")),
        Rune.SkillCooldown * Rune.MagicCooldown);
    // Domain uptime guardrail: cooldown cannot drop below duration / 0.85 so uptime stays <= 85%.
    C.Cooldown = FMath::Max(C.Cooldown, C.Duration / .85f);
    ApplySpellCastSpeed(C.CastSpeed);
    return C;
}

bool UColdSteelStatusModel::BeginSanctuaryDomainCast(const FSanctuaryDomainCast& Spell)
{
    if (Spell.bRequiresStaff && !HasEquippedStaff()) { Message = TEXT("需要法杖"); return false; }
    if (SanctuaryDomainCooldown() > 0.f) { Message = TEXT("圣辉领域尚未就绪"); return false; }
    if (!CanSpendMana(Spell.ManaCost)) { Message = TEXT("魔法不足"); return false; }
    SyncRuntime();
    auto P = Snapshot();
    const float Paid = HasInfiniteMana() ? 0.f : Spell.ManaCost;
    if (Paid > 0.f) P.Mana -= Paid;
    P.SanctuaryDomainCooldown = P.SanctuaryDomainCooldownDuration = HasNoAbilityCooldown() ? 0.f : Spell.Cooldown;
    const bool bOk = CommitState(MoveTemp(P));
    if (bOk) ArmStaffCrownManaRefund(Paid);
    return bOk;
}

bool UColdSteelStatusModel::ApplySanctuaryDomainHit(APawn* Caster, AActor* Target, const FVector& Origin,
    const FSanctuaryDomainCast& Spell, float Damage, FSanctuaryDomainRewards& Batch,
    float BonusToughness, bool* bOutKilled)
{
    if (bOutKilled) *bOutKilled = false;
    if (Caster && Caster->HasAuthority() && Damage > 0.f)
    {
        if (auto* Pane = UWardBreakableGlass::IntactPane(Target))
        {
            Pane->BreakAt(Pane->GetComponentLocation(), Pane->GetComponentLocation() - Origin);
            return false;
        }
    }
    auto* Combat = IsValid(Target) ? Target->FindComponentByClass<UMonsterCombatComponent>() : nullptr;
    if (!Caster || !Caster->IsPlayerControlled() || !Caster->HasAuthority() || Target == Caster || !Combat || Combat->IsDead() || HolyLightTargets::IsFriendly(Target))
        return false;

    FFireballRewards Rewards;
    Rewards.Victim = Target;
    TGuardValue<FFireballRewards*> Scope(ActiveFireballRewards, &Rewards);
    bool Critical = false;
    const CombatFormulaRuntime::MagicHit Context{ Spell.CriticalChance, Spell.CriticalDamageBonus, Spell.MagicPenetration, Spell.MagicDamageBonus, &Critical, false };
    TGuardValue<const CombatFormulaRuntime::MagicHit*> MagicScope(CombatFormulaRuntime::ActiveMagicHit, &Context);

    const FVector End = Target->GetActorLocation();
    FHitResult Hit(Target, Cast<UPrimitiveComponent>(Target->GetRootComponent()), End, (Origin - End).GetSafeNormal());
    Hit.TraceStart = Origin;
    Hit.TraceEnd = End;
    StarMarrow::FHitRecovery CrystalRecovery(Caster, Target, Spell.StarMarrow);

    const float ZombieMul = HolyLightTargets::IsZombie(Target) ? Spell.ZombieMultiplier : 1.f;
    auto Deal = [&]()
    {
        return UGameplayStatics::ApplyPointDamage(Target, FMath::Max(1.f, FMath::FloorToFloat(Damage * ZombieMul)),
            (End - Origin).GetSafeNormal(), Hit, Caster->GetController(), Caster, UHolyLightDamage::StaticClass());
    };
    // Additive bonus toughness MUST pass via arg4 (BonusToughness), leaving arg3=-1 so base toughness computes normally.
    const float Applied = BonusToughness > 0.f ? Combat->ApplyHitWithToughnessScale(1.f, Deal, -1.f, BonusToughness) : Deal();
    CrystalRecovery.Finish(Applied);
    for (const auto& K : Rewards.Kills)
        Batch.KillRewards.Add(K.Key, int32(FMath::Clamp<int64>(K.Value, 0, MAX_int32)));
    if (Applied <= 0.f) return false;

    const bool bKilled = Combat->IsDead();
    if (bOutKilled) *bOutKilled = bKilled;
    ColdSteelSpellFeedback::NotifyHit(Caster, Target, Applied, *Combat, Critical, true, EStaffSpellElement::Light);
    if (!Target->ActorHasTag(TEXT("Summoned")) && !Target->ActorHasTag(TEXT("NoSkillTraining")))
    {
        ColdSteelSpellRewards::RecordTrainingHit(Batch, *Combat, Critical);
        Batch.DistinctHitTargets.Add(Target);
        if (bKilled) Batch.DistinctKilledTargets.Add(Target);
    }
    return true;
}

bool UColdSteelStatusModel::ApplySanctuaryDomainHeal(APawn* Caster, AActor* Target, const FSanctuaryDomainCast& Spell,
    FSanctuaryDomainRewards& Batch)
{
    if (!Caster || !Caster->HasAuthority() || !HolyLightTargets::IsFriendly(Target) || !HolyLightTargets::IsAlive(Target))
        return false;
    const float MaxHp = HolyLightTargets::MaximumHealth(Target);
    const float ActualHealed = HolyLightTargets::Heal(Target, Spell.TickHeal);

    if (Spell.RenewalStacks > 0)
        UFPSHolyRenewalComponent::Refresh(Target, Spell.RenewalStacks, Spell.RenewalSeconds);

    if (auto* Status = UCombatStatusFormula::GetOrAdd(Target); Status && !Status->IsImmune())
    {
        if (Spell.HealHasteStacks > 0)
            Status->RefreshHaste(Spell.HealHasteStacks, Spell.HealHasteSeconds);
        // Core: Radiant Citadel — grant allied speed boost (caster gets exact +15% via component MoveSpeedMultiplier).
        if (Spell.bRadiantCitadelCore && Spell.AllyMoveSpeedBonus > 0.f && Target != Caster)
            Status->RefreshHaste(FMath::Max(1, FMath::RoundToInt(Spell.AllyMoveSpeedBonus * 10.f)), 1.0f);
        // Core: Radiant Citadel — convert 50% overheal into a 6s Holy Aegis shield (cap 25% MaxHP, no nova payload).
        if (Spell.bRadiantCitadelCore && Spell.OverhealShieldRatio > 0.f && MaxHp > 0.f)
        {
            const float Overflow = FMath::Max(0.f, Spell.TickHeal - ActualHealed) * Spell.OverhealShieldRatio;
            const float Cap = FMath::FloorToFloat(MaxHp * Spell.OverhealShieldCapMaxHpRatio);
            if (Overflow >= 1.f && Cap >= 1.f)
            {
                Status->AddHolyAegis(Caster, Overflow, Cap, Spell.OverhealShieldSeconds,
                    0.f, 0.f, 1.f, 0.f, 0.f, 0.f, 0.f, 0.f, 0.f, 0.f);
            }
        }
    }

    ColdSteelSpellCrafting::TryTriggerCrownManaRefund(Caster);
    ColdSteelStaffPendant::OnAllyHealed(Caster, Target);
    if (ActualHealed > 0.f && !Target->ActorHasTag(TEXT("NoSkillTraining")))
        ++Batch.Heals;
    return true;
}

void UColdSteelStatusModel::ApplySanctuaryDomainReflux(float CooldownSeconds, float ManaAmount)
{
    if (CooldownSeconds <= 0.f && ManaAmount <= 0.f) return;
    if (CooldownSeconds > 0.f && !HasNoAbilityCooldown())
    {
        SyncRuntime();
        auto P = Snapshot();
        const float Before = P.SanctuaryDomainCooldown;
        if (Before > 0.f)
        {
            const float FloorCd = FMath::Min(Before, 5.f);
            P.SanctuaryDomainCooldown = FMath::Max(FloorCd, Before - CooldownSeconds);
            if (P.SanctuaryDomainCooldown < Before)
            {
                ++CooldownReductionRevisions.FindOrAdd(TEXT("sanctuaryDomain"));
                CommitState(MoveTemp(P));
            }
        }
    }
    if (ManaAmount > 0.f && !HasInfiniteMana())
    {
        if (auto* Pawn = RuntimePawn(); Pawn && Pawn->HasAuthority())
            RestoreMagicCrystalResources(Pawn, 0.f, ManaAmount);
    }
}

void UColdSteelStatusModel::FinishSanctuaryDomainCast(const FSanctuaryDomainRewards& Batch)
{
    if (Batch.Hits <= 0 && Batch.Kills <= 0 && Batch.Heals <= 0 && Batch.KillRewards.IsEmpty()) return;
    SyncRuntime();
    auto P = Snapshot();
    const auto& T = SanctuaryDomainSkill.SanctuaryDomain;
    int32 Exp = Batch.Hits * T.HitExperience + Batch.Kills * T.KillExperience + FMath::Min(Batch.Heals, 12) * T.HealExperience;
    if (Batch.DistinctHitTargets.Num() >= 3) Exp += T.MultiHitExperience;
    if (Batch.DistinctKilledTargets.Num() >= 3) Exp += T.MultiKillExperience;
    if (Exp > 0) ColdSteelSkills::AddExperience(P, SanctuaryDomainSkill, Exp);
    if (Batch.CriticalHits > 0 || Batch.CriticalKills > 0)
        ColdSteelSpellRewards::AccumulateCriticalTraining(P, CriticalStrikeSkill, Batch.CriticalHits, Batch.CriticalKills);
    TMap<TWeakObjectPtr<AActor>, int64> KillExp;
    KillExp.Reserve(Batch.KillRewards.Num());
    for (const auto& K : Batch.KillRewards) KillExp.Add(K.Key, int64(K.Value));
    ColdSteelSpellRewards::AccumulateKillExperience(P, KillExp, *this);
    if (StageTraining(MoveTemp(P)))
        for (const auto& K : Batch.KillRewards) RewardedVictims.Add(K.Key);
}
