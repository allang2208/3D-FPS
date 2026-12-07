#include "../UI/ColdSteelStatusModel.h"
#include "../UI/ColdSteelEnhancementSystem.h"
#include "../Combat/CombatFormulaRuntime.h"
#include "../Combat/CombatStatusFormula.h"
#include "../Weapons/MeleeWeaponStats.h"
#include "../Monsters/MonsterCombatComponent.h"
#include "../Monsters/MonsterCoreStats.h"
#include "../Monsters/UnknownSpellCombat.h"
#include "../FPSGAMECharacter.h"
#include "ColdSteelSkillTree.h"
#include "ColdSteelSpellCrafting.h"
#include "ColdSteelSpellFeedback.h"
#include "ColdSteelSpellRewards.h"
#include "FireTornadoDamage.h"
#include "HolyLightTargets.h"
#include "Engine/GameInstance.h"
#include "Kismet/GameplayStatics.h"

FColdSteelSkillProgress UColdSteelStatusModel::FireTornadoProgress() const
{ return Current.Skills.FindRef(TEXT("fireTornado")); }

float UColdSteelStatusModel::FireTornadoCooldown() const
{ return HasNoAbilityCooldown() ? 0.f : Current.FireTornadoCooldown; }

float UColdSteelStatusModel::FireTornadoCooldownDuration() const
{ return Current.FireTornadoCooldownDuration; }

FFireTornadoCast UColdSteelStatusModel::FireTornadoStats(int32 AtLevel, bool bApplySpecs) const
{
    const auto& D = FireTornadoSkill;
    const auto& T = D.FireTornado;
    const int32 L = FMath::Clamp(AtLevel < 0 ? FireTornadoProgress().Level : AtLevel, 1, D.MaxLevel);
    const float Growth = float(L - 1) / FMath::Max(1, D.MaxLevel - 1);
    const int32 K = L - 1;
    const float MAtk = Derived(TEXT("matk"));

    FFireTornadoCast C;
    C.MagicAttack = MAtk;
    C.Damage = FMath::FloorToFloat(T.DamageBase + K * T.DamagePerLevel + MAtk * (T.MagicBase + K * T.MagicPerLevel));
    C.Radius = FMath::Lerp(T.RadiusBaseCM, T.RadiusMaxCM, Growth);
    C.Height = FMath::Lerp(T.HeightBaseCM, T.HeightMaxCM, Growth);
    C.Distance = FMath::Lerp(T.DistanceBaseCM, T.DistanceMaxCM, Growth);
    C.MoveSpeed = FMath::Max(50.f, T.MoveSpeedCM);
    C.TickSeconds = FMath::Max(0.15f, T.TickSeconds);
    C.Cooldown = T.Cooldown - FMath::FloorToFloat(Growth * T.CooldownReduction);
    C.HoverDuration = T.HoverDuration;
    C.BurnStacks = T.BurnStacks;
    C.BurnSeconds = T.BurnSeconds;
    C.BurnMultiplier = T.BurnMultiplier;
    C.PullStrengthCM = T.PullStrengthCM;
    C.MaxActive = FMath::Max(1, T.MaxActive);
    C.bRequiresStaff = T.bRequiresStaff;
    C.CriticalChance = Derived(TEXT("crit"));
    C.CriticalDamageBonus = CriticalStrikeEffect().CriticalDamageBonus;

    const auto Rune = ColdSteelMelee::EquippedModifiers(this);
    C.MagicDamageBonus = (1.f + SetEffect(TEXT("magicDamage"))) * Rune.MagicDamage - 1.f;
    const int32 Chain = ColdSteelSpellCrafting::ChainSpellStacks(RuntimePawn());
    float DamageFactor = MagicImplementMultiplier();
    float CooldownReduction = 0.f;

    if (const auto* Item = Equipped(); Item && ColdSteelInventory::Text(*Item, TEXT("weaponType")) == TEXT("staff"))
    {
        if (auto* E = GetGameInstance()->GetSubsystem<UColdSteelEnhancementSystem>())
        {
            auto Craft = [&](const TCHAR* Key) { return E->CraftEffect(*Item, Key); };
            ColdSteelSpellCrafting::ApplyCriticalStats(C, *E, *Item, Chain);
            CooldownReduction = Craft(TEXT("magicCooldownPercent"));
            C.Radius *= 1.f + float(FMath::Max(0., Craft(TEXT("fireAreaPercent"))));
            C.Distance *= 1.f + Craft(TEXT("magicRangePercent"));
            C.CastSpeed = FMath::Max(0.1f, float(1.0 + Craft(TEXT("castSpeedPercent"))));
            DamageFactor *= (1.f + Craft(TEXT("magicDamagePercent")) + Craft(TEXT("fireDamagePercent")))
                * (1.f + Chain * Craft(TEXT("chainSpellDamagePercent")));
            ColdSteelSpellCrafting::ApplyChainAndCastHaste(C, *E, *Item);
            C.PendantBurnMultiplier = Craft(TEXT("fireBurnDamageMul"));
            C.PendantBurnSeconds = E->CraftEffect(*Item, TEXT("fireBurnDuration"), 3000) / 1000.f;
            C.PendantBurnTick = E->CraftEffect(*Item, TEXT("fireBurnTickMs"), 500) / 1000.f;
        }
    }

    C.Distance *= float(MagicRangeMultiplier());
    C.Damage = FMath::FloorToFloat(C.Damage * DamageFactor);

    // Specializations (skill-tree.json:specializations.fireTornado, 2026-11-28)
    if (bApplySpecs)
    {
        const auto* Spec = ColdSteelSkillTree::FindSpec(TEXT("fireTornado"));
        auto NodeParam = [Spec](FName NodeId, const TCHAR* Key, float Default)
        {
            const auto* N = Spec ? Spec->Find(NodeId) : nullptr;
            return N ? N->Param(Key, Default) : Default;
        };

        // 1. Burn line: 炽焰叠灼 (burn stacks/tick) + 烈火延燃 (duration & multiplier)
        const int32 BurnAdd = FMath::RoundToInt(SpecStat(TEXT("fireTornado"), TEXT("burnStacks")));
        if (BurnAdd > 0)
        {
            C.BurnStacks += BurnAdd;
            C.BurnSeconds = NodeParam(TEXT("cinderStack"), TEXT("burnSeconds"), T.BurnSeconds);
            C.BurnMultiplier = NodeParam(TEXT("cinderStack"), TEXT("burnMultiplier"), T.BurnMultiplier);
        }
        const int32 SearRank = SpecRank(TEXT("fireTornado"), TEXT("searingHeat"));
        if (SearRank > 0)
        {
            C.BurnSeconds += SpecStat(TEXT("fireTornado"), TEXT("burnSeconds"));
            C.BurnMultiplier += SearRank * NodeParam(TEXT("searingHeat"), TEXT("burnMultiplierPerRank"), 0.10f);
        }

        // 2. Vortex control line: 热浪阻滞 (slow) + 风暴聚引 (inward pull on ordinary + broken-toughness)
        const float SlowPct = SpecStat(TEXT("fireTornado"), TEXT("slowPercent"));
        if (SlowPct > 0.f)
        {
            C.SlowPercent = FMath::Clamp(SlowPct / 100.f, 0.f, 0.90f);
            C.SlowSeconds = NodeParam(TEXT("heatDrag"), TEXT("slowSeconds"), 1.2f);
        }
        const float PullAdd = SpecStat(TEXT("fireTornado"), TEXT("pullCM"));
        if (PullAdd > 0.f)
        {
            C.PullStrengthCM += PullAdd;
        }

        // 3. Capstone core: 炼狱焚爆 (slower vortex, +20% pull, auto end blast + burn detonation)
        const int32 CoreRank = SpecRank(TEXT("fireTornado"), TEXT("infernoCore"));
        if (CoreRank > 0)
        {
            C.bInfernoCore = true;
            const float SpeedPen = FMath::Clamp(NodeParam(TEXT("infernoCore"), TEXT("moveSpeedPenaltyPercent"), 15.f) / 100.f, 0.f, 0.5f);
            C.MoveSpeed = FMath::Max(100.f, C.MoveSpeed * (1.f - SpeedPen));
            const float PullBonus = FMath::Max(0.f, NodeParam(TEXT("infernoCore"), TEXT("pullBonusPercent"), 20.f) / 100.f);
            C.PullStrengthCM *= (1.f + PullBonus);
            C.BurnDetonateMagic = NodeParam(TEXT("infernoCore"), TEXT("burnDetonateMagic"), 0.55f);
            C.BurnDetonateCap = FMath::Clamp(FMath::RoundToInt(NodeParam(TEXT("infernoCore"), TEXT("burnDetonateCap"), 12.f)), 1, 40);
        }

        // 4. Terminal explosion line: 终点爆燃 + 爆炎震荡
        const int32 EndBlastRank = SpecRank(TEXT("fireTornado"), TEXT("endBlast"));
        const int32 ShockRank = SpecRank(TEXT("fireTornado"), TEXT("blastShock"));
        float BlastDamagePct = 0.f;
        if (EndBlastRank > 0)
        {
            const float BasePct = NodeParam(TEXT("endBlast"), TEXT("baseDamagePercent"), 60.f);
            BlastDamagePct = BasePct + SpecStat(TEXT("fireTornado"), TEXT("endBlastDamagePercent"));
        }
        if (C.bInfernoCore)
        {
            const float MinPct = NodeParam(TEXT("infernoCore"), TEXT("minEndBlastPercent"), 140.f);
            BlastDamagePct = FMath::Max(BlastDamagePct, MinPct);
        }
        if (BlastDamagePct > 0.f)
        {
            const float BaseRadiusMul = NodeParam(TEXT("endBlast"), TEXT("radiusMultiplier"), 1.25f);
            const float BonusRadiusPct = SpecStat(TEXT("fireTornado"), TEXT("endBlastRadiusPercent"));
            C.EndBlastDamage = FMath::FloorToFloat(C.Damage * (BlastDamagePct / 100.f));
            C.EndBlastRadius = C.Radius * BaseRadiusMul * (1.f + BonusRadiusPct / 100.f);
            if (ShockRank > 0)
            {
                C.EndBlastStunSeconds = ShockRank * NodeParam(TEXT("blastShock"), TEXT("stunPerRank"), 0.6f);
                C.EndBlastToughness = ShockRank >= 2
                    ? NodeParam(TEXT("blastShock"), TEXT("toughnessRank2"), 320.f)
                    : NodeParam(TEXT("blastShock"), TEXT("toughnessRank1"), 180.f);
            }
        }
    }

    // Decouple duration from range/speed so range buffs & infernoCore speed penalty never inflate total tick count.
    C.Duration = FMath::Lerp(3.0f, 6.0f, Growth);
    if (C.bInfernoCore)
    {
        C.Distance = C.MoveSpeed * C.Duration;
    }
    else
    {
        C.MoveSpeed = FMath::Max(100.f, C.Distance / FMath::Max(0.5f, C.Duration));
    }
    C.ManaCost = SpellManaCost(TEXT("fireTornado"), L);
    ColdSteelSpellCrafting::ApplyCooldownMultipliers(C.Cooldown, CooldownReduction, SetEffect(TEXT("cooldown")),
        Rune.SkillCooldown * Rune.MagicCooldown);
    ApplySpellCastSpeed(C.CastSpeed);
    return C;
}

bool UColdSteelStatusModel::BeginFireTornadoCast(const FFireTornadoCast& Spell)
{
    if (Current.bFireTornadoReserved || FireTornadoCooldown() > 0.f || !CanSpendMana(Spell.ManaCost) ||
        (Spell.bRequiresStaff && !HasEquippedStaff())) return false;
    SyncRuntime();
    auto P = Snapshot();
    const float Before = P.Mana;
    if (!HasInfiniteMana()) P.Mana -= Spell.ManaCost;
    const float Paid = Before - P.Mana;
    P.bFireTornadoReserved = true;
    P.FireTornadoReservedMana = Paid;
    P.FireTornadoCooldown = P.FireTornadoCooldownDuration = HasNoAbilityCooldown() ? 0.f : Spell.Cooldown;
    const bool bOk = CommitState(MoveTemp(P));
    if (bOk) ArmStaffCrownManaRefund(Paid);
    return bOk;
}

bool UColdSteelStatusModel::CommitFireTornadoRelease()
{
    if (!Current.bFireTornadoReserved) return false;
    SyncRuntime();
    auto P = Snapshot();
    P.bFireTornadoReserved = false;
    P.FireTornadoReservedMana = 0.f;
    const bool Released = CommitState(MoveTemp(P));
    if (Released) NotifyMagicReleased();
    return Released;
}

bool UColdSteelStatusModel::ApplyFireTornadoHit(APawn* Shooter, AActor* Target, const FFireTornadoCast& Spell,
    const FVector& TornadoCenter, FFireTornadoRewards& Batch)
{
    if (UnknownSpell::IsCaster(Shooter))
    {
        const bool Applied = UnknownSpell::Hit(Shooter, Target, Spell.Damage, Spell.CriticalChance,
            Spell.CriticalDamageBonus, Spell.MagicDamageBonus, Spell.MagicPenetration, UFireTornadoDamage::StaticClass());
        if (Applied)
        {
            if (auto* Status = UCombatStatusFormula::GetOrAdd(Target))
            {
                if (Spell.BurnStacks > 0 && Spell.BurnMultiplier > 0.f)
                    Status->AddBurn(Shooter, Spell.MagicAttack, Spell.BurnStacks, Spell.BurnSeconds, Spell.BurnMultiplier, 0.5f);
                if (Spell.SlowPercent > 0.f && Spell.SlowSeconds > 0.f)
                    Status->AddSlow(Spell.SlowSeconds, Spell.SlowPercent);
            }
            ++Batch.Hits;
        }
        return Applied;
    }

    auto* Combat = IsValid(Target) ? Target->FindComponentByClass<UMonsterCombatComponent>() : nullptr;
    const bool bFriendlyNpc = Shooter && !Shooter->IsPlayerControlled() && Shooter->ActorHasTag(TEXT("Friendly"));
    if (!Shooter || (!Shooter->IsPlayerControlled() && !bFriendlyNpc) || !Shooter->HasAuthority() || Target == Shooter ||
        !Combat || Combat->IsDead() || HolyLightTargets::IsFriendly(Target)) return false;

    TGuardValue<FTrainingHit*> TrainingScope(ActiveTrainingHit, nullptr);
    TGuardValue<FFireballRewards*> RewardScope(ActiveFireballRewards, nullptr);
    bool Critical = false;
    const CombatFormulaRuntime::MagicHit Context{
        Spell.CriticalChance, Spell.CriticalDamageBonus, Spell.MagicPenetration, Spell.MagicDamageBonus, &Critical, false
    };
    TGuardValue<const CombatFormulaRuntime::MagicHit*> MagicScope(CombatFormulaRuntime::ActiveMagicHit, &Context);
    StarMarrow::FHitRecovery CrystalRecovery(Shooter, Target, Spell.StarMarrow);
    const float Applied = UGameplayStatics::ApplyDamage(Target, Spell.Damage, Shooter->GetController(), Shooter, UFireTornadoDamage::StaticClass());
    CrystalRecovery.Finish(Applied);
    if (Applied <= 0.f) return false;

    if (!Combat->IsDead())
    {
        auto* Status = UCombatStatusFormula::GetOrAdd(Target);
        if (Status)
        {
            if (Spell.BurnStacks > 0 && Spell.BurnMultiplier > 0.f)
                Status->AddBurn(Shooter, Spell.MagicAttack, Spell.BurnStacks, Spell.BurnSeconds, Spell.BurnMultiplier, 0.5f);
            if (Spell.PendantBurnMultiplier > 0.f)
                Status->AddBurn(Shooter, Spell.MagicAttack, 1, Spell.PendantBurnSeconds, Spell.PendantBurnMultiplier, Spell.PendantBurnTick);
            if (Spell.SlowPercent > 0.f && Spell.SlowSeconds > 0.f)
                Status->AddSlow(Spell.SlowSeconds, Spell.SlowPercent);
        }

        // Inward vortex pull (风暴聚引): affects ordinary (Minor/Normal) AND currently toughness-broken monsters.
        if (Spell.PullStrengthCM > 0.f && (!Status || !Status->IsImmune()))
        {
            Combat->ReceiveFormationPull(Shooter, TornadoCenter, Spell.PullStrengthCM);
        }
    }

    ColdSteelSpellFeedback::NotifyHit(Shooter, Target, Applied, *Combat, Critical, true, EStaffSpellElement::Fire);
    if (bFriendlyNpc)
    {
        ++Batch.Hits;
        return true;
    }
    if (!Target->ActorHasTag(TEXT("Summoned")) && !Target->ActorHasTag(TEXT("NoSkillTraining")))
        ColdSteelSpellRewards::RecordTrainingHit(Batch, *Combat, Critical);
    return true;
}

bool UColdSteelStatusModel::ApplyFireTornadoEndBlastHit(APawn* Shooter, AActor* Target, const FFireTornadoCast& Spell,
    const FVector& BlastCenter, FFireTornadoRewards& Batch)
{
    if (Spell.EndBlastDamage <= 0.f) return false;

    // Optional capstone burn detonation bonus (炼狱焚爆): scales off target's current burn stacks without clearing them.
    float TotalBlastDamage = Spell.EndBlastDamage;
    if (Spell.bInfernoCore && Spell.BurnDetonateMagic > 0.f && IsValid(Target))
    {
        if (const auto* ExistingStatus = Target->FindComponentByClass<UCombatStatusFormula>())
        {
            const int32 BurnStacks = FMath::Min(ExistingStatus->BurnCount(), FMath::Max(1, Spell.BurnDetonateCap));
            if (BurnStacks > 0)
                TotalBlastDamage += FMath::FloorToFloat(BurnStacks * Spell.MagicAttack * Spell.BurnDetonateMagic);
        }
    }

    if (UnknownSpell::IsCaster(Shooter))
    {
        const bool Applied = UnknownSpell::Hit(Shooter, Target, TotalBlastDamage, Spell.CriticalChance,
            Spell.CriticalDamageBonus, Spell.MagicDamageBonus, Spell.MagicPenetration, UFireTornadoDamage::StaticClass());
        if (Applied)
        {
            if (auto* Status = UCombatStatusFormula::GetOrAdd(Target))
            {
                if (Spell.EndBlastStunSeconds > 0.f) Status->AddStun(Spell.EndBlastStunSeconds);
                if (Spell.BurnStacks > 0 && Spell.BurnMultiplier > 0.f)
                    Status->AddBurn(Shooter, Spell.MagicAttack, Spell.BurnStacks, Spell.BurnSeconds, Spell.BurnMultiplier, 0.5f);
                if (Spell.SlowPercent > 0.f && Spell.SlowSeconds > 0.f)
                    Status->AddSlow(Spell.SlowSeconds, Spell.SlowPercent);
            }
            ++Batch.Hits;
        }
        return Applied;
    }

    auto* Combat = IsValid(Target) ? Target->FindComponentByClass<UMonsterCombatComponent>() : nullptr;
    const bool bFriendlyNpc = Shooter && !Shooter->IsPlayerControlled() && Shooter->ActorHasTag(TEXT("Friendly"));
    if (!Shooter || (!Shooter->IsPlayerControlled() && !bFriendlyNpc) || !Shooter->HasAuthority() || Target == Shooter ||
        !Combat || Combat->IsDead() || HolyLightTargets::IsFriendly(Target)) return false;

    TGuardValue<FTrainingHit*> TrainingScope(ActiveTrainingHit, nullptr);
    TGuardValue<FFireballRewards*> RewardScope(ActiveFireballRewards, nullptr);
    bool Critical = false;
    const CombatFormulaRuntime::MagicHit Context{
        Spell.CriticalChance, Spell.CriticalDamageBonus, Spell.MagicPenetration, Spell.MagicDamageBonus, &Critical, false
    };
    TGuardValue<const CombatFormulaRuntime::MagicHit*> MagicScope(CombatFormulaRuntime::ActiveMagicHit, &Context);
    StarMarrow::FHitRecovery CrystalRecovery(Shooter, Target, Spell.StarMarrow);
    auto DoDamage = [&]()
    {
        return UGameplayStatics::ApplyDamage(Target, TotalBlastDamage, Shooter->GetController(), Shooter, UFireTornadoDamage::StaticClass());
    };
    const float Applied = Spell.EndBlastToughness > 0.f
        ? Combat->ApplyHitWithToughnessScale(1.f, DoDamage, -1.f, Spell.EndBlastToughness)
        : DoDamage();
    CrystalRecovery.Finish(Applied);
    if (Applied <= 0.f) return false;

    if (!Combat->IsDead())
    {
        if (auto* Status = UCombatStatusFormula::GetOrAdd(Target))
        {
            if (Spell.BurnStacks > 0 && Spell.BurnMultiplier > 0.f)
                Status->AddBurn(Shooter, Spell.MagicAttack, Spell.BurnStacks, Spell.BurnSeconds, Spell.BurnMultiplier, 0.5f);
            if (Spell.PendantBurnMultiplier > 0.f)
                Status->AddBurn(Shooter, Spell.MagicAttack, 1, Spell.PendantBurnSeconds, Spell.PendantBurnMultiplier, Spell.PendantBurnTick);
            if (Spell.SlowPercent > 0.f && Spell.SlowSeconds > 0.f)
                Status->AddSlow(Spell.SlowSeconds, Spell.SlowPercent);
        }
        if (Spell.EndBlastStunSeconds > 0.f)
            Combat->ReceiveStun(Shooter, Spell.EndBlastStunSeconds, 0.f);
    }

    ColdSteelSpellFeedback::NotifyHit(Shooter, Target, Applied, *Combat, Critical, true, EStaffSpellElement::Fire);
    if (bFriendlyNpc)
    {
        ++Batch.Hits;
        return true;
    }
    if (!Target->ActorHasTag(TEXT("Summoned")) && !Target->ActorHasTag(TEXT("NoSkillTraining")))
        ColdSteelSpellRewards::RecordTrainingHit(Batch, *Combat, Critical);
    return true;
}

void UColdSteelStatusModel::FinishFireTornadoCast(const FFireTornadoRewards& Batch)
{
    if (Batch.Hits <= 0) return;
    SyncRuntime();
    auto P = Snapshot();
    const auto& T = FireTornadoSkill.FireTornado;
    ColdSteelSpellRewards::AccumulateHitKillTraining(P, FireTornadoSkill, T, Batch.Hits, Batch.Kills, Batch.bMultiHit);
    ColdSteelSpellRewards::AccumulateCriticalTraining(P, CriticalStrikeSkill, Batch.CriticalHits, Batch.CriticalKills);
    StageTraining(MoveTemp(P));
}
