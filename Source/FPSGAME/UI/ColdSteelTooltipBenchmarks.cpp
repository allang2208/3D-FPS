#include "ColdSteelTooltipBenchmarks.h"
#include "ColdSteelDetailRules.h"
#include "ColdSteelEnhancementSystem.h"
#include "ColdSteelStatusModel.h"
#include "../Combat/CombatItemFormula.h"
#include "../Weapons/Bow/BowStats.h"
#include "../Weapons/GunsmithSystem.h"
#include "../Weapons/MeleeWeaponStats.h"
#include "../Weapons/PojunGrip.h"
#include "../Weapons/RuneSwordGuardTuning.h"
#include "../Weapons/ShieldStats.h"
#include "../Weapons/Throwables/ThrowableTypes.h"
#include "../Weapons/WeaponStatEvaluation.h"
#include "../Weapons/WoodenTorchItem.h"
#include "Engine/GameInstance.h"
#include "Serialization/JsonSerializer.h"

namespace ColdSteelTooltipBenchmarks
{
namespace
{
struct FMetricValue
{
    double Value = 0.;
    int32 Digits = 0;
    FString Unit;
    bool bLowerBetter = false;
    bool bValid = false;
};

struct FSpan
{
    double MinVal = TNumericLimits<double>::Max();
    double MaxVal = TNumericLimits<double>::Lowest();
    void Expand(double V)
    {
        if (!FMath::IsFinite(V)) return;
        MinVal = FMath::Min(MinVal, V);
        MaxVal = FMath::Max(MaxVal, V);
    }
    bool IsValid() const { return MinVal <= MaxVal && FMath::IsFinite(MinVal) && FMath::IsFinite(MaxVal); }
};

struct FClassCatalogCache
{
    TArray<FString> Definitions;
    FSpan IntervalMs;
    FSpan Capacity;
    FSpan Range;
    FSpan Reload;
    FSpan EmptyReload;
    FSpan Stamina;
    FSpan Reach;
    FSpan DrawSec;
    FSpan NockSec;
    FSpan AdsMs;
};

struct FBenchmarkRegistry
{
    int32 CachedDefCount = -1;
    TMap<EWeaponClass, FClassCatalogCache> Classes;

    void EnsureBuilt(const UColdSteelStatusModel* Model, const UGunsmithSystem* Gunsmith)
    {
        if (!Model) return;
        const auto& Defs = Model->ItemDefinitions();
        if (Defs.Num() == 0 || Defs.Num() == CachedDefCount) return;
        CachedDefCount = Defs.Num();
        Classes.Reset();

        for (const auto& Pair : Defs)
        {
            FColdSteelItem Probe;
            Probe.Definition = Pair.Key;
            Probe.Data = Pair.Value;
            const EWeaponClass WClass = Classify(Probe, Gunsmith);
            if (WClass == EWeaponClass::None) continue;

            FClassCatalogCache& Bucket = Classes.FindOrAdd(WClass);
            Bucket.Definitions.Add(Pair.Key);

            if (Gunsmith && Gunsmith->Weapon(Pair.Key))
            {
                const FGunsmithStats S = Gunsmith->Calculate(Pair.Key, {});
                Bucket.IntervalMs.Expand(S.Interval * 1000.);
                Bucket.Capacity.Expand(double(S.Capacity));
                Bucket.Range.Expand(S.Range);
                Bucket.Reload.Expand(S.Reload);
                Bucket.EmptyReload.Expand(S.EmptyReload);
            }
            else if (WClass == EWeaponClass::Bow)
            {
                const auto Bow = ColdSteelBow::Evaluate(Probe, nullptr);
                Bucket.DrawSec.Expand(Bow.Draw);
                Bucket.NockSec.Expand(Bow.Nock);
                Bucket.Range.Expand(Bow.Range);
                Bucket.Stamina.Expand(Bow.Stamina);
                Bucket.AdsMs.Expand(Bow.ADS * 1000.);
            }
            else if (WClass == EWeaponClass::TwoHandSword || WClass == EWeaponClass::TwoHandBlunt || WClass == EWeaponClass::OneHandMelee)
            {
                const auto Melee = ColdSteelMelee::Evaluate(Probe, nullptr);
                Bucket.IntervalMs.Expand(Melee.AttackSeconds * 1000.);
                Bucket.Stamina.Expand(Melee.AttackStamina > 0. ? Melee.AttackStamina : (WClass == EWeaponClass::OneHandMelee ? 10. : 18.));
                const double ReachM = (WClass == EWeaponClass::OneHandMelee ? Melee.BaseReach : Melee.ThrustReach) / 100.;
                Bucket.Reach.Expand(ReachM);
            }
        }
    }
};

FBenchmarkRegistry& Registry()
{
    static FBenchmarkRegistry Instance;
    return Instance;
}

FString FormatNum(double Value, int32 Digits)
{
    FString Result = FString::Printf(TEXT("%.*f"), Digits, Value);
    if (Digits > 0)
    {
        while (Result.EndsWith(TEXT("0"))) Result.LeftChopInline(1);
        if (Result.EndsWith(TEXT("."))) Result.LeftChopInline(1);
    }
    return Result == TEXT("-0") ? TEXT("0") : Result;
}

/** Builds a clean factory probe of a catalog definition at a specified enhancement level. */
FColdSteelItem MakeFactoryProbe(const FString& Definition, const UColdSteelStatusModel* Model, int32 EnhanceLevel)
{
    FColdSteelItem Probe;
    Probe.Definition = Definition;
    if (Model)
    {
        if (const FString* DefJson = Model->ItemDefinitions().Find(Definition))
        {
            Probe.Data = *DefJson;
        }
    }
    if (EnhanceLevel > 0 && !Probe.Data.IsEmpty())
    {
        TSharedPtr<FJsonObject> Obj;
        if (FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Probe.Data), Obj) && Obj.IsValid())
        {
            Obj->SetNumberField(TEXT("enhanceLevel"), EnhanceLevel);
            FString Serialized;
            FJsonSerializer::Serialize(Obj.ToSharedRef(), TJsonWriterFactory<TCHAR, TCondensedJsonPrintPolicy<TCHAR>>::Create(&Serialized));
            Probe.Data = MoveTemp(Serialized);
        }
    }
    return Probe;
}

/** Evaluates a single core metric for an item using the same live gameplay calculators as TooltipSummary. */
FMetricValue EvalMetric(const FColdSteelItem& Item, FName FieldId, UColdSteelStatusModel* Model, UGunsmithSystem* Gunsmith, bool bFactoryParts)
{
    using namespace ColdSteelDetail::Fields;
    FMetricValue Out;
    const FGunsmithParts Parts = (!bFactoryParts && Gunsmith && Gunsmith->ModifiableWeapon(Item.Definition))
        ? Gunsmith->Installed(Item) : FGunsmithParts();

    if (Gunsmith && Gunsmith->Weapon(Item.Definition))
    {
        FGunsmithStats S = Gunsmith->CalculateItem(Item, Parts);
        ColdSteelWeaponStats::ApplyFirearmEquipmentHandling(S, Model, &Item);
        if (FieldId == Damage.Id)
        {
            Out = { ColdSteelWeaponStats::DamageParts(Item, Model, S).Total(), 1, TEXT(""), false, true };
        }
        else if (FieldId == AttackInterval.Id || FieldId == BurstInterval.Id)
        {
            Out = { ColdSteelWeaponStats::Interval(&Item, Model, S.Interval) * 1000., 0, TEXT(" ms"), true, true };
        }
        else if (FieldId == Capacity.Id)
        {
            Out = { double(S.Capacity), 0, TEXT(""), false, true };
        }
        else if (FieldId == EffectiveRange.Id)
        {
            Out = { S.Range, 0, TEXT(" m"), false, true };
        }
        else if (FieldId == Reload.Id)
        {
            Out = { ColdSteelWeaponStats::Reload(&Item, Model, S.Reload), 2, TEXT(" s"), true, true };
        }
        else if (FieldId == EmptyReload.Id)
        {
            Out = { ColdSteelWeaponStats::Reload(&Item, Model, S.EmptyReload), 2, TEXT(" s"), true, true };
        }
        return Out;
    }

    if (ColdSteelInventory::IsBow(Item))
    {
        const auto Bow = ColdSteelBow::Evaluate(Item, Model, bFactoryParts ? &Parts : nullptr);
        if (FieldId == Damage.Id) Out = { Bow.Damage.Total(), 1, TEXT(""), false, true };
        else if (FieldId == DrawTime.Id) Out = { Bow.Draw, 2, TEXT(" s"), true, true };
        else if (FieldId == NockTime.Id) Out = { Bow.Nock, 2, TEXT(" s"), true, true };
        else if (FieldId == EffectiveRange.Id) Out = { Bow.Range, 0, TEXT(" m"), false, true };
        else if (FieldId == FName(TEXT("bow_stamina"))) Out = { Bow.Stamina, 2, TEXT(""), true, true };
        else if (FieldId == ADS.Id) Out = { Bow.ADS * 1000. * (Model ? Model->ADSTimeMultiplier() : 1.), 0, TEXT(" ms"), true, true };
        return Out;
    }

    if (ColdSteelInventory::IsShield(Item))
    {
        const FShieldStats Shield = ColdSteelShield::Evaluate(Item, Model, bFactoryParts ? &Parts : nullptr);
        if (FieldId == Defense.Id) Out = { Shield.PhysicalDefense, 0, TEXT(""), false, true };
        else if (FieldId == MagicDefense.Id) Out = { Shield.MagicDefense, 0, TEXT(""), false, true };
        else if (FieldId == ShieldBlockReduction.Id)
        {
            const double Pct = FMath::Clamp((1. - RuneSwordGuardTuning::DamageTakenRatio) + Shield.Modifiers.BlockReductionAdd, 0., 0.95) * 100.;
            Out = { Pct, 0, TEXT("%"), false, true };
        }
        else if (FieldId == ShieldBlockStamina.Id)
        {
            const double Stam = RuneSwordGuardTuning::BlockStamina * Shield.GuardStaminaMultiplier * (Model ? Model->SetEffect(TEXT("actionStaminaCost")) : 1.);
            Out = { Stam, 2, TEXT(""), true, true };
        }
        else if (FieldId == ShieldParrySeconds.Id)
        {
            Out = { RuneSwordGuardTuning::ParrySeconds * Shield.ParryWindowMultiplier, 2, TEXT(" s"), false, true };
        }
        else if (FieldId == ShieldGuardMoveSpeed.Id)
        {
            const double Move = FMath::Clamp(RuneSwordGuardTuning::MoveMultiplier * Shield.Modifiers.GuardMoveSpeed, 0.2, 1.0) * 100.;
            Out = { Move, 0, TEXT("%"), false, true };
        }
        return Out;
    }

    if (Item.Definition == TEXT("ue_alchemy_spellbook") || ColdSteelInventory::Text(Item, TEXT("weaponType")) == TEXT("spellbook"))
    {
        if (FieldId == EquipmentMagicAttack.Id && Model)
        {
            Out = { Model->ItemMagicAttack(Item), 1, TEXT(""), false, true };
        }
        else if (const auto Data = CombatItemFormula::ReadOnly(Item))
        {
            const TSharedPtr<FJsonObject>* Focus = nullptr;
            if (Data->TryGetObjectField(TEXT("focusEffects"), Focus) && Focus && (*Focus).IsValid())
            {
                auto ReadNum = [&](const TCHAR* Key, double DefaultVal)
                {
                    double V = DefaultVal;
                    (*Focus)->TryGetNumberField(Key, V);
                    return V;
                };
                if (FieldId == FocusCastSpeed.Id) Out = { (ReadNum(TEXT("castSpeedMultiplier"), 1.) - 1.) * 100., 0, TEXT("%"), false, true };
                else if (FieldId == FocusManaCost.Id) Out = { (ReadNum(TEXT("manaCostMultiplier"), 1.) - 1.) * 100., 0, TEXT("%"), true, true };
                else if (FieldId == FocusMoveSpeed.Id) Out = { (ReadNum(TEXT("movementMultiplier"), 0.67) - 1.) * 100., 0, TEXT("%"), false, true };
                else if (FieldId == FocusInterruptPenalty.Id) Out = { ReadNum(TEXT("interruptMaxManaFraction"), 0.25) * 100., 0, TEXT("%"), true, true };
            }
        }
        return Out;
    }

    if (ColdSteelInventory::IsStaff(Item))
    {
        if (FieldId == EquipmentMagicAttack.Id && Model)
        {
            Out = { Model->ItemMagicAttack(Item), 1, TEXT(""), false, true };
            return Out;
        }
        if (FieldId == Damage.Id)
        {
            Out = { ColdSteelWeaponStats::DamageParts(Item, Model, 3.).Total(), 1, TEXT(""), false, true };
            return Out;
        }
        if (FieldId == AttackInterval.Id)
        {
            Out = { ColdSteelWeaponStats::Interval(&Item, Model, 0.5) * 1000., 0, TEXT(" ms"), true, true };
            return Out;
        }
        // Staff _craftEffects fields (e.g. staff_fx:magicCritPercent)
        const FString KeyStr = FieldId.ToString();
        if (KeyStr.StartsWith(TEXT("staff_fx:")))
        {
            const FString EffectKey = KeyStr.Mid(9);
            const bool bLower = (EffectKey == TEXT("magicMpCostPercent"));
            double Raw = 0.;
            if (bFactoryParts)
            {
                if (EffectKey == TEXT("magicMpCostPercent")) Raw = -0.10; // factory white crystal default
            }
            else if (const auto Data = CombatItemFormula::ReadOnly(Item))
            {
                const TSharedPtr<FJsonObject>* CraftFx = nullptr;
                if (Data->TryGetObjectField(TEXT("_craftEffects"), CraftFx) && CraftFx && (*CraftFx).IsValid())
                {
                    (*CraftFx)->TryGetNumberField(EffectKey, Raw);
                }
            }
            Out = { Raw * 100., 0, TEXT("%"), bLower, true };
            return Out;
        }
    }

    if (ThrowableAssets::IsThrowableDefinition(Item.Definition))
    {
        const EThrowableKind Kind = ThrowableAssets::GetThrowableKind(Item.Definition);
        const double Wis = bFactoryParts ? 0. : (Model ? Model->Attribute(TEXT("wis")) : 10.);
        const double Dex = bFactoryParts ? 0. : (Model ? Model->Attribute(TEXT("dex")) : 10.);
        const auto Data = CombatItemFormula::ReadOnly(Item);
        const TSharedPtr<FJsonObject>* EffectPtr = nullptr;
        const FJsonObject* Effect = (Data && Data->TryGetObjectField(TEXT("useEffect"), EffectPtr) && EffectPtr) ? EffectPtr->Get() : nullptr;
        auto ReadEff = [&](const TCHAR* Key, double DefaultVal)
        {
            double V = DefaultVal;
            if (Effect) Effect->TryGetNumberField(Key, V);
            return V;
        };

        if (FieldId == ThrowDamage.Id && Kind == EThrowableKind::Frag)
        {
            Out = { double(ThrowableAssets::ComputeMagicCenterDamage(Wis, Dex)), 0, TEXT(""), false, true };
        }
        else if (FieldId == ThrowBurstDamage.Id && Kind == EThrowableKind::Incendiary)
        {
            Out = { double(ThrowableAssets::ComputeIncendiaryBurstDamage(Wis, Dex)), 0, TEXT(""), false, true };
        }
        else if (FieldId == ThrowBurnDps.Id && Kind == EThrowableKind::Incendiary)
        {
            const double Tick = double(ThrowableAssets::ComputeIncendiaryTickDamage(Wis, Dex));
            Out = { Tick / FMath::Max(0.1, double(ThrowableAssets::IncendiaryTickInterval)), 0, TEXT(" /s"), false, true };
        }
        else if (FieldId == ThrowFullBurn.Id && Kind == EThrowableKind::Incendiary)
        {
            const double Burst = double(ThrowableAssets::ComputeIncendiaryBurstDamage(Wis, Dex));
            const double Tick = double(ThrowableAssets::ComputeIncendiaryTickDamage(Wis, Dex));
            const int32 Ticks = FMath::Max(1, FMath::RoundToInt(ThrowableAssets::IncendiaryBurnDuration / ThrowableAssets::IncendiaryTickInterval));
            Out = { Burst + Tick * Ticks, 0, TEXT(""), false, true };
        }
        else if (FieldId == ThrowRadius.Id)
        {
            Out = { ReadEff(TEXT("blastRadiusCm"), ThrowableAssets::GetBlastRadiusCm(Kind)) / 100., 1, TEXT(" m"), false, true };
        }
        else if (FieldId == ThrowFuse.Id)
        {
            Out = { ReadEff(TEXT("fuseSeconds"), ThrowableAssets::GetFuseSeconds(Kind)), 1, TEXT(" s"), true, true };
        }
        else if (FieldId == ThrowDuration.Id && Kind == EThrowableKind::Incendiary)
        {
            Out = { ReadEff(TEXT("burnDurationSeconds"), ThrowableAssets::IncendiaryBurnDuration), 1, TEXT(" s"), false, true };
        }
        else if (FieldId == ThrowToughness.Id && Kind == EThrowableKind::Frag)
        {
            Out = { ReadEff(TEXT("toughnessDamage"), 90.), 0, TEXT(""), false, true };
        }
        else if (FieldId == ThrowKnockback.Id && Kind == EThrowableKind::Frag)
        {
            Out = { ReadEff(TEXT("knockbackSpeed"), ThrowableAssets::DefaultMonsterKnockbackSpeed) / 100., 1, TEXT(" m/s"), false, true };
        }
        else if (FieldId == ThrowStun.Id && Kind == EThrowableKind::Stun)
        {
            Out = { ReadEff(TEXT("stunSeconds"), ThrowableAssets::StunBaseSeconds), 1, TEXT(" s"), false, true };
        }
        else if (FieldId == ThrowHumanoidStun.Id && Kind == EThrowableKind::Stun)
        {
            const double Base = ReadEff(TEXT("stunSeconds"), ThrowableAssets::StunBaseSeconds);
            const double Bonus = bFactoryParts ? 0. : ReadEff(TEXT("humanoidBonusStunSeconds"), ThrowableAssets::StunHumanoidBonusSeconds);
            Out = { Base + Bonus, 1, TEXT(" s"), false, true };
        }
        return Out;
    }

    if (ColdSteelInventory::IsMeleeWeapon(Item))
    {
        const auto S = ColdSteelMelee::Evaluate(Item, Model, bFactoryParts ? &Parts : nullptr);
        if (FieldId == Damage.Id) Out = { S.Damage, 1, TEXT(""), false, true };
        else if (FieldId == AttackInterval.Id) Out = { S.AttackSeconds * 1000., 0, TEXT(" ms"), true, true };
        else if (FieldId == FName(TEXT("melee_stamina"))) Out = { S.AttackStamina, 1, TEXT(""), true, true };
        else if (FieldId == AttackDistance.Id)
        {
            const bool bOneHand = ColdSteelInventory::IsOneHandedMelee(Item);
            Out = { (bOneHand ? S.BaseReach : S.ThrustReach) / 100., 2, TEXT(" m"), false, true };
        }
        else if (FieldId == BlockReduction.Id) Out = { S.BlockReduction * 100., 0, TEXT("%"), false, true };
        return Out;
    }

    return Out;
}

/** Normalizes a numeric metric value onto [0.10, 0.96] where higher ALWAYS means better/faster. */
float NormalizeMetric(EWeaponClass WClass, FName FieldId, double Value, bool bLowerBetter,
    double GrowthCap, const FClassCatalogCache* Cache)
{
    using namespace ColdSteelDetail::Fields;
    auto NormForward = [](double V, double Lo, double Hi) -> float
    {
        if (Hi <= Lo + 1e-6) return 0.60f;
        return FMath::Clamp(float((V - Lo) / (Hi - Lo)), 0.10f, 0.96f);
    };
    auto NormLowerBetter = [](double V, double BestLow, double WorstHigh) -> float
    {
        if (WorstHigh <= BestLow + 1e-6) return 0.60f;
        return FMath::Clamp(float(1. - (V - BestLow) / (WorstHigh - BestLow)), 0.10f, 0.96f);
    };

    // 1. Dynamic growth stats (Total Damage, Equipment Magic Attack, Physical/Magic Defense)
    if (FieldId == Damage.Id || FieldId == EquipmentMagicAttack.Id || FieldId == Defense.Id || FieldId == MagicDefense.Id)
    {
        return NormForward(Value, 0., FMath::Max(1., GrowthCap));
    }

    // 2. Shield natural bounds
    if (WClass == EWeaponClass::Shield)
    {
        if (FieldId == ShieldBlockReduction.Id) return NormForward(Value, 0., 95.);
        if (FieldId == ShieldBlockStamina.Id)   return NormLowerBetter(Value, 4., 18.);
        if (FieldId == ShieldParrySeconds.Id)   return NormForward(Value, 0.12, 0.45);
        if (FieldId == ShieldGuardMoveSpeed.Id) return NormForward(Value, 20., 100.);
    }

    // 3. Spellbook focus bounds
    if (WClass == EWeaponClass::Spellbook)
    {
        if (FieldId == FocusCastSpeed.Id)        return NormForward(Value, 0., 150.);
        if (FieldId == FocusManaCost.Id)         return NormLowerBetter(Value, -40., 10.);
        if (FieldId == FocusMoveSpeed.Id)        return NormForward(100. + Value, 35., 100.);
        if (FieldId == FocusInterruptPenalty.Id) return NormLowerBetter(Value, 0., 50.);
    }

    // 4. Staff casting effects
    if (WClass == EWeaponClass::Staff)
    {
        const FString KeyStr = FieldId.ToString();
        if (KeyStr == TEXT("staff_fx:magicMpCostPercent")) return NormLowerBetter(Value, -40., 30.);
        if (KeyStr.StartsWith(TEXT("staff_fx:")))          return NormForward(Value + 10., 0., 50.);
        if (FieldId == AttackInterval.Id)                  return NormLowerBetter(Value, 320., 800.);
    }

    // 5. Melee block reduction
    if (FieldId == BlockReduction.Id) return NormForward(Value, 0., 95.);

    // 5b. Tactical Throwables shared benchmark ruler (all 3 grenades share one spatial & fuse ruler; damage scales dynamically with live Wis/Dex cap)
    if (WClass == EWeaponClass::Throwable)
    {
        if (FieldId == ThrowDamage.Id || FieldId == ThrowBurstDamage.Id || FieldId == ThrowBurnDps.Id || FieldId == ThrowFullBurn.Id)
            return NormForward(Value, 0., FMath::Max(1., GrowthCap));
        if (FieldId == ThrowRadius.Id)       return NormForward(Value, 0., 8.5);
        if (FieldId == ThrowFuse.Id)         return NormLowerBetter(Value, 1.2, 4.2);
        if (FieldId == ThrowDuration.Id)     return NormForward(Value, 0., 9.0);
        if (FieldId == ThrowToughness.Id)    return NormForward(Value, 0., 120.);
        if (FieldId == ThrowKnockback.Id)    return NormForward(Value, 0., 8.0);
        if (FieldId == ThrowStun.Id || FieldId == ThrowHumanoidStun.Id) return NormForward(Value, 0., 5.0);
    }

    // 6. Catalog-derived subclass bounds for Firearms / Melee / Bows
    if (Cache)
    {
        if (FieldId == AttackInterval.Id || FieldId == BurstInterval.Id)
        {
            if (Cache->IntervalMs.IsValid())
            {
                const double Best = FMath::Max(30., Cache->IntervalMs.MinVal * 0.72);
                const double Worst = FMath::Max(Best + 40., Cache->IntervalMs.MaxVal * 1.18);
                return NormLowerBetter(Value, Best, Worst);
            }
        }
        else if (FieldId == Capacity.Id && Cache->Capacity.IsValid())
        {
            const double Hi = FMath::Max(10., Cache->Capacity.MaxVal * 1.75);
            return NormForward(Value, 0., Hi);
        }
        else if (FieldId == EffectiveRange.Id && Cache->Range.IsValid())
        {
            const double Hi = FMath::Max(30., Cache->Range.MaxVal * 1.35);
            return NormForward(Value, 0., Hi);
        }
        else if (FieldId == Reload.Id && Cache->Reload.IsValid())
        {
            const double Best = FMath::Max(0.6, Cache->Reload.MinVal * 0.70);
            const double Worst = FMath::Max(Best + 1.0, Cache->Reload.MaxVal * 1.18);
            return NormLowerBetter(Value, Best, Worst);
        }
        else if (FieldId == EmptyReload.Id && Cache->EmptyReload.IsValid())
        {
            const double Best = FMath::Max(0.8, Cache->EmptyReload.MinVal * 0.70);
            const double Worst = FMath::Max(Best + 1.2, Cache->EmptyReload.MaxVal * 1.18);
            return NormLowerBetter(Value, Best, Worst);
        }
        else if (FieldId == DrawTime.Id && Cache->DrawSec.IsValid())
        {
            const double Best = FMath::Max(0.45, Cache->DrawSec.MinVal * 0.55);
            const double Worst = FMath::Max(Best + 0.6, Cache->DrawSec.MaxVal * 1.25);
            return NormLowerBetter(Value, Best, Worst);
        }
        else if (FieldId == NockTime.Id && Cache->NockSec.IsValid())
        {
            const double Best = FMath::Max(0.25, Cache->NockSec.MinVal * 0.50);
            const double Worst = FMath::Max(Best + 0.35, Cache->NockSec.MaxVal * 1.30);
            return NormLowerBetter(Value, Best, Worst);
        }
        else if (FieldId == ADS.Id && Cache->AdsMs.IsValid())
        {
            const double Best = FMath::Max(80., Cache->AdsMs.MinVal * 0.60);
            const double Worst = FMath::Max(Best + 120., Cache->AdsMs.MaxVal * 1.35);
            return NormLowerBetter(Value, Best, Worst);
        }
        else if ((FieldId == FName(TEXT("melee_stamina")) || FieldId == FName(TEXT("bow_stamina"))) && Cache->Stamina.IsValid())
        {
            const double Best = FMath::Max(1.0, Cache->Stamina.MinVal * 0.55);
            const double Worst = FMath::Max(Best + 3.0, Cache->Stamina.MaxVal * 1.45);
            return NormLowerBetter(Value, Best, Worst);
        }
        else if (FieldId == AttackDistance.Id && Cache->Reach.IsValid())
        {
            const double Hi = FMath::Max(3.0, Cache->Reach.MaxVal * 1.35);
            return NormForward(Value, 0., Hi);
        }
    }

    return bLowerBetter ? 0.55f : 0.60f;
}
} // namespace

EWeaponClass Classify(const FColdSteelItem& Item, const UGunsmithSystem* Gunsmith)
{
    if (ThrowableAssets::IsThrowableDefinition(Item.Definition)) return EWeaponClass::Throwable;
    if (ColdSteelInventory::IsWoodenTorch(Item) || ColdSteelInventory::IsFishingRod(Item)) return EWeaponClass::None;
    if (Gunsmith && Gunsmith->Weapon(Item.Definition))
    {
        const FString Type = ColdSteelInventory::Text(Item, TEXT("weaponType"));
        if (Type == TEXT("pistol")) return EWeaponClass::Pistol;
        if (Type == TEXT("shotgun")) return EWeaponClass::Shotgun;
        if (Type == TEXT("sniper")) return EWeaponClass::Sniper;
        if (Type == TEXT("machineGun")) return EWeaponClass::MachineGun;
        return EWeaponClass::Rifle;
    }
    if (ColdSteelInventory::IsBow(Item)) return EWeaponClass::Bow;
    if (ColdSteelInventory::IsShield(Item)) return EWeaponClass::Shield;
    if (Item.Definition == TEXT("ue_alchemy_spellbook") || ColdSteelInventory::Text(Item, TEXT("weaponType")) == TEXT("spellbook"))
        return EWeaponClass::Spellbook;
    if (ColdSteelInventory::IsStaff(Item)) return EWeaponClass::Staff;
    if (PojunGrip::UsesHammerMotion(Item) || ColdSteelInventory::IsTwoHandedBlunt(Item)) return EWeaponClass::TwoHandBlunt;
    if (ColdSteelInventory::IsTwoHandedSword(Item)) return EWeaponClass::TwoHandSword;
    if (ColdSteelInventory::IsOneHandedMelee(Item)) return EWeaponClass::OneHandMelee;
    return EWeaponClass::None;
}

FString ClassLabel(EWeaponClass Class)
{
    switch (Class)
    {
    case EWeaponClass::Rifle:        return TEXT("突击步枪");
    case EWeaponClass::Pistol:       return TEXT("手枪");
    case EWeaponClass::Shotgun:      return TEXT("霰弹枪");
    case EWeaponClass::Sniper:       return TEXT("狙击步枪");
    case EWeaponClass::MachineGun:   return TEXT("轻机枪");
    case EWeaponClass::TwoHandSword: return TEXT("双手剑刀");
    case EWeaponClass::TwoHandBlunt: return TEXT("双手钝器");
    case EWeaponClass::OneHandMelee: return TEXT("单手近战");
    case EWeaponClass::Shield:       return TEXT("盾牌");
    case EWeaponClass::Staff:        return TEXT("法杖");
    case EWeaponClass::Spellbook:    return TEXT("魔法书");
    case EWeaponClass::Bow:          return TEXT("弓箭");
    case EWeaponClass::Throwable:    return TEXT("战术投掷物");
    default:                         return FString();
    }
}

void Apply(const FColdSteelItem& Item, const FColdSteelItem* ComparedItem, UColdSteelStatusModel* Model, UGunsmithSystem* Gunsmith, FColdSteelTooltipContent& Out)
{
    const EWeaponClass WClass = Classify(Item, Gunsmith);
    if (WClass == EWeaponClass::None) return;

    Registry().EnsureBuilt(Model, Gunsmith);
    const FClassCatalogCache* Cache = Registry().Classes.Find(WClass);
    Out.BenchmarkLabel = ClassLabel(WClass);

    const bool bCompareSameClass = ComparedItem && ComparedItem->InstanceId != Item.InstanceId && Classify(*ComparedItem, Gunsmith) == WClass;
    const int32 ItemEnhance = FMath::Max(0, Out.EnhancementLevel);
    int32 ComparedEnhance = 0;
    if (bCompareSameClass)
    {
        ComparedEnhance = FMath::Max(0, int32(ColdSteelInventory::Number(*ComparedItem, TEXT("enhanceLevel"))));
        Out.BenchmarkRefLabel = TEXT("对比 ") + ColdSteelInventory::Text(*ComparedItem, TEXT("name"));
    }
    else if (WClass == EWeaponClass::Spellbook)
    {
        Out.BenchmarkRefLabel = ItemEnhance > 0 ? TEXT("对比 +0 基准") : TEXT("典籍基准");
    }
    else if (WClass == EWeaponClass::Throwable)
    {
        const EThrowableKind TKind = ThrowableAssets::GetThrowableKind(Item.Definition);
        Out.BenchmarkRefLabel = TKind == EThrowableKind::Stun ? TEXT("基础眩晕基准") : TEXT("基础底值 · 属性成长");
    }
    else
    {
        Out.BenchmarkRefLabel = Out.ModInstalledCount > 0 ? TEXT("原厂基准") : TEXT("同类标尺");
    }

    // Dynamic growth caps evaluated across all definitions in this subclass at RefLevel.
    const int32 RefLevel = FMath::Max(ItemEnhance, ComparedEnhance);
    auto ComputeGrowthCap = [&](FName FieldId, double CurVal, double RefVal) -> double
    {
        double Peak = FMath::Max(CurVal, RefVal);
        int32 PeerCount = 0;
        if (Cache && Model)
        {
            for (const FString& PeerDef : Cache->Definitions)
            {
                const FColdSteelItem Peer = MakeFactoryProbe(PeerDef, Model, RefLevel);
                const FMetricValue MV = EvalMetric(Peer, FieldId, Model, Gunsmith, true);
                if (MV.bValid)
                {
                    Peak = FMath::Max(Peak, MV.Value);
                    ++PeerCount;
                }
            }
        }
        const double Headroom = PeerCount <= 1 ? 1.35 : 1.25;
        return FMath::Max(1., Peak * Headroom);
    };

    const FColdSteelItem FactorySelf = MakeFactoryProbe(Item.Definition, Model, WClass == EWeaponClass::Spellbook ? 0 : ItemEnhance);
    const bool bHasSelfRef = (WClass == EWeaponClass::Throwable) ? true : ((WClass == EWeaponClass::Spellbook) ? (ItemEnhance > 0) : (Out.ModInstalledCount > 0));

    using namespace ColdSteelDetail::Fields;
    const double LiveWis = Model ? Model->Attribute(TEXT("wis")) : 10.;
    const double LiveDex = Model ? Model->Attribute(TEXT("dex")) : 10.;
    const double ThrowSinglePeak = FMath::Max(
        double(ThrowableAssets::ComputeMagicCenterDamage(LiveWis, LiveDex)),
        double(ThrowableAssets::ComputeIncendiaryBurstDamage(LiveWis, LiveDex)));
    const double ThrowDpsPeak = double(ThrowableAssets::ComputeIncendiaryTickDamage(LiveWis, LiveDex))
        / FMath::Max(0.1, double(ThrowableAssets::IncendiaryTickInterval));
    const int32 BurnTicks = FMath::Max(1, FMath::RoundToInt(ThrowableAssets::IncendiaryBurnDuration / ThrowableAssets::IncendiaryTickInterval));
    const double ThrowFullBurnPeak = double(ThrowableAssets::ComputeIncendiaryBurstDamage(LiveWis, LiveDex))
        + double(ThrowableAssets::ComputeIncendiaryTickDamage(LiveWis, LiveDex)) * BurnTicks;

    for (FColdSteelTooltipRow& Row : Out.Summary)
    {
        if (Row.bSection || Row.FieldId.IsNone()) continue;
        const FMetricValue Cur = EvalMetric(Item, Row.FieldId, Model, Gunsmith, false);
        if (!Cur.bValid) continue;

        FMetricValue Ref;
        if (bCompareSameClass)
        {
            Ref = EvalMetric(*ComparedItem, Row.FieldId, Model, Gunsmith, false);
        }
        else if (bHasSelfRef)
        {
            Ref = EvalMetric(WClass == EWeaponClass::Throwable ? Item : FactorySelf, Row.FieldId, Model, Gunsmith, true);
        }

        double GrowthCap = 0.;
        if (Row.FieldId == Damage.Id || Row.FieldId == EquipmentMagicAttack.Id || Row.FieldId == Defense.Id || Row.FieldId == MagicDefense.Id)
        {
            GrowthCap = ComputeGrowthCap(Row.FieldId, Cur.Value, Ref.bValid ? Ref.Value : 0.);
        }
        else if (Row.FieldId == ThrowDamage.Id || Row.FieldId == ThrowBurstDamage.Id)
        {
            GrowthCap = FMath::Max(220., ThrowSinglePeak * 1.25);
        }
        else if (Row.FieldId == ThrowBurnDps.Id)
        {
            GrowthCap = FMath::Max(140., ThrowDpsPeak * 1.30);
        }
        else if (Row.FieldId == ThrowFullBurn.Id)
        {
            GrowthCap = FMath::Max(800., ThrowFullBurnPeak * 1.25);
        }

        Row.bHasBar = true;
        Row.bBarLowerBetter = Cur.bLowerBetter;

        // Bar visual style: 1=Magic (staff/spellbook/throwable magic & shield magic def), 2=Gold (shield phys def / throwable spatial-control), 0=Steel
        if (Row.FieldId == EquipmentMagicAttack.Id || Row.FieldId == MagicDefense.Id ||
            Row.FieldId.ToString().StartsWith(TEXT("staff_fx:")) ||
            Row.FieldId == FocusCastSpeed.Id || Row.FieldId == FocusManaCost.Id ||
            Row.FieldId == ThrowDamage.Id || Row.FieldId == ThrowBurstDamage.Id ||
            Row.FieldId == ThrowBurnDps.Id || Row.FieldId == ThrowFullBurn.Id ||
            Row.FieldId == ThrowHumanoidStun.Id)
        {
            Row.BarStyle = 1;
        }
        else if ((Row.FieldId == Defense.Id && WClass == EWeaponClass::Shield) ||
            Row.FieldId == ThrowRadius.Id || Row.FieldId == ThrowStun.Id || Row.FieldId == ThrowDuration.Id)
        {
            Row.BarStyle = 2;
        }
        else
        {
            Row.BarStyle = 0;
        }

        const float CurNorm = NormalizeMetric(WClass, Row.FieldId, Cur.Value, Cur.bLowerBetter, GrowthCap, Cache);
        Row.BarCurrent01 = CurNorm;

        // Throwables: scaling rows show base payload tick + live attribute bonus delta; non-scaling rows show clean tactical tags.
        if (WClass == EWeaponClass::Throwable)
        {
            const bool bScalingRow = (Row.FieldId == ThrowDamage.Id || Row.FieldId == ThrowBurstDamage.Id ||
                Row.FieldId == ThrowBurnDps.Id || Row.FieldId == ThrowFullBurn.Id || Row.FieldId == ThrowHumanoidStun.Id);
            if (bScalingRow && Ref.bValid)
            {
                const float RefNorm = NormalizeMetric(WClass, Row.FieldId, Ref.Value, Cur.bLowerBetter, GrowthCap, Cache);
                Row.BarTick01 = RefNorm;
                Row.BarBase01 = FMath::Min(CurNorm, RefNorm);
                const double Diff = Cur.Value - Ref.Value;
                const FString DiffStr = FormatNum(Diff, Cur.Digits);
                if (DiffStr == TEXT("0"))
                {
                    Row.BarDeltaText = TEXT("基础值");
                    Row.BarDeltaTone = 0;
                }
                else
                {
                    Row.BarDeltaText = TEXT("+") + DiffStr + Cur.Unit;
                    Row.BarDeltaTone = 1;
                }
            }
            else
            {
                Row.BarBase01 = CurNorm;
                Row.BarTick01 = -1.f;
                const EThrowableKind TKind = ThrowableAssets::GetThrowableKind(Item.Definition);
                if (Row.FieldId == ThrowFuse.Id)
                {
                    Row.BarDeltaText = TKind == EThrowableKind::Incendiary ? TEXT("撞击即爆") : TKind == EThrowableKind::Stun ? TEXT("可反弹") : TEXT("可温雷");
                    Row.BarDeltaTone = TKind == EThrowableKind::Frag ? 0 : 1;
                }
                else if (Row.FieldId == ThrowRadius.Id)
                {
                    Row.BarDeltaText = TKind == EThrowableKind::Incendiary ? TEXT("边缘 55%") : TKind == EThrowableKind::Frag ? TEXT("边缘 28%") : TEXT("掩体阻挡");
                    Row.BarDeltaTone = 0;
                }
                else if (Row.FieldId == ThrowDuration.Id)
                {
                    Row.BarDeltaText = FString::Printf(TEXT("%d 次灼烧"), BurnTicks);
                    Row.BarDeltaTone = 1;
                }
                else if (Row.FieldId == ThrowToughness.Id)
                {
                    Row.BarDeltaText = TEXT("破韧冲击");
                    Row.BarDeltaTone = 1;
                }
                else if (Row.FieldId == ThrowKnockback.Id)
                {
                    Row.BarDeltaText = TEXT("强击退");
                    Row.BarDeltaTone = 0;
                }
                else if (Row.FieldId == ThrowStun.Id)
                {
                    Row.BarDeltaText = TEXT("打断施法");
                    Row.BarDeltaTone = 1;
                }
                else
                {
                    Row.BarDeltaText.Empty();
                    Row.BarDeltaTone = 0;
                }
            }
            continue;
        }

        // Spellbook focus rows carry intrinsic gain/drawback semantics rather than mod comparison deltas.
        if (WClass == EWeaponClass::Spellbook && Row.FieldId != EquipmentMagicAttack.Id)
        {
            if (Row.FieldId == FocusCastSpeed.Id)
            {
                Row.BarBase01 = CurNorm;
                Row.BarTick01 = -1.f;
                Row.BarDeltaText = FString::Printf(TEXT("%.1f×"), 1. + Cur.Value / 100.);
                Row.BarDeltaTone = 1;
            }
            else if (Row.FieldId == FocusManaCost.Id)
            {
                Row.BarBase01 = CurNorm;
                Row.BarTick01 = -1.f;
                Row.BarDeltaText = FString::Printf(TEXT("%.2f×"), 1. + Cur.Value / 100.);
                Row.BarDeltaTone = 1;
            }
            else if (Row.FieldId == FocusMoveSpeed.Id)
            {
                // Intrinsic slowdown penalty: show crimson drawback hatch from CurNorm up to unpenalized reference.
                Row.BarBase01 = FMath::Min(CurNorm, 0.44f);
                Row.BarCurrent01 = Row.BarBase01;
                Row.BarTick01 = 0.66f;
                Row.BarDeltaText = TEXT("代价");
                Row.BarDeltaTone = -1;
            }
            else if (Row.FieldId == FocusInterruptPenalty.Id)
            {
                Row.BarBase01 = FMath::Min(CurNorm, 0.45f);
                Row.BarCurrent01 = Row.BarBase01;
                Row.BarTick01 = 0.70f;
                Row.BarDeltaText = TEXT("最大法力");
                Row.BarDeltaTone = -1;
            }
            continue;
        }

        if (Ref.bValid)
        {
            const float RefNorm = NormalizeMetric(WClass, Row.FieldId, Ref.Value, Cur.bLowerBetter, GrowthCap, Cache);
            Row.BarTick01 = RefNorm;
            const double Diff = Cur.Value - Ref.Value;
            const FString DiffStr = FormatNum(Diff, Cur.Digits);
            if (DiffStr == TEXT("0"))
            {
                Row.BarBase01 = CurNorm;
                Row.BarDeltaText = TEXT("持平");
                Row.BarDeltaTone = 0;
            }
            else
            {
                const bool bBetter = (Diff > 0.) != Cur.bLowerBetter;
                Row.BarDeltaTone = bBetter ? 1 : -1;
                Row.BarDeltaText = (Diff > 0. ? TEXT("+") : TEXT("")) + DiffStr + Cur.Unit;
                Row.BarBase01 = FMath::Min(CurNorm, RefNorm);
            }
        }
        else
        {
            Row.BarBase01 = CurNorm;
            Row.BarTick01 = -1.f;
            if (Row.Tone != 0 && Row.FieldId.ToString().StartsWith(TEXT("staff_fx:")))
            {
                Row.BarDeltaTone = Row.Tone;
                Row.BarDeltaText = Row.Value;
            }
            else
            {
                Row.BarDeltaText.Empty();
                Row.BarDeltaTone = 0;
            }
        }
    }
}
} // namespace ColdSteelTooltipBenchmarks
