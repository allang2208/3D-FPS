#include "ShieldStats.h"
#include "StarMarrowComponent.h"
#include "../Building/WoodworkingQuality.h"
#include "../Combat/CombatFormulaRuntime.h"
#include "../Combat/CombatItemFormula.h"
#include "../Combat/EquipmentMaintenance.h"
#include "../Combat/CombatStatusFormula.h"
#include "../Monsters/M09ResonanceDamage.h"
#include "../Monsters/PoisonMaggotMonster.h"
#include "../Monsters/WildlifeAnimal.h"
#include "../Skills/AbsoluteZeroDamage.h"
#include "../Skills/CorrosivePusDamage.h"
#include "../Skills/EnemyAttackDamage.h"
#include "../Survival/FPSSurvivalTypes.h"
#include "../UI/ColdSteelEnhancementSystem.h"
#include "../UI/ColdSteelStatusModel.h"
#include "Dom/JsonObject.h"
#include "Engine/GameInstance.h"
#include "GameFramework/Actor.h"
#include "GameFramework/DamageType.h"
#include "GameFramework/ProjectileMovementComponent.h"

namespace
{
TSharedPtr<const FJsonObject> ReadSubObject(const TSharedPtr<const FJsonObject>& Root, const TCHAR* Key)
{
    const TSharedPtr<FJsonObject>* Child = nullptr;
    return Root && Root->TryGetObjectField(Key, Child) ? *Child : nullptr;
}

double ReadNumber(const TSharedPtr<const FJsonObject>& Obj, const TCHAR* Key, double Default = 0.)
{
    double Value = Default;
    return Obj && Obj->TryGetNumberField(Key, Value) ? Value : Default;
}

FString FormatCompact(double Value)
{
    FString Text = FString::Printf(TEXT("%.4f"), Value);
    while (Text.EndsWith(TEXT("0"))) Text.LeftChopInline(1);
    if (Text.EndsWith(TEXT("."))) Text.LeftChopInline(1);
    return Text == TEXT("-0") ? TEXT("0") : Text;
}

FString FormatDefenseExpression(double Base, double PerEnhance, double Curve, double CraftMultiplier, double Maintenance)
{
    FString Expr = FormatCompact(Base);
    if (PerEnhance > 0.)
    {
        Expr += TEXT(" + ") + FormatCompact(PerEnhance) + TEXT("×L");
    }
    if (Curve > 0.)
    {
        Expr += TEXT(" + ") + FormatCompact(Curve) + TEXT("×L(L-1)/2");
    }
    Expr = TEXT("⌊") + Expr + TEXT("⌋");
    if (!FMath::IsNearlyEqual(CraftMultiplier, 1.))
        Expr = TEXT("⌊") + Expr + TEXT(" × ") + FormatCompact(CraftMultiplier) + TEXT("⌋");
    return ColdSteelMaintenance::Append(Expr, Maintenance);
}

double ApplyDefenseQuality(double Value, double Craft, double Maintenance)
{
    if (Value > 0. && !FMath::IsNearlyEqual(Craft, 1.))
        Value = FMath::FloorToDouble(Value * Craft);
    // Keep the fractional contribution until the existing downstream rounding.
    return Value * Maintenance;
}
}

namespace ColdSteelShield
{
double PhysicalDefense(const FColdSteelItem& Item, int32 MaxLevel)
{
    const auto Data = CombatItemFormula::ReadOnly(Item);
    const auto Defense = ReadSubObject(Data, TEXT("defense"));
    if (!Defense) return 0.;
    const double Base = ReadNumber(Defense, TEXT("base"));
    const double Per = ReadNumber(Defense, TEXT("perEnhance"));
    const double Curve = ReadNumber(Defense, TEXT("enhanceCurve"));
    const double Level = FMath::Clamp(ColdSteelInventory::Number(Item, TEXT("enhanceLevel")), 0., double(FMath::Max(0, MaxLevel)));
    double Value = EvaluateDefenseCurve(Base, Per, Curve, Level);
    const double Mul = ColdSteelWoodQuality::Multiplier(Item, ColdSteelWoodQuality::EChannel::Defense);
    return ApplyDefenseQuality(Value, Mul, ColdSteelMaintenance::Multiplier(Data));
}

double MagicDefense(const FColdSteelItem& Item, int32 MaxLevel)
{
    const auto Data = CombatItemFormula::ReadOnly(Item);
    const auto Defense = ReadSubObject(Data, TEXT("defense"));
    if (!Defense) return 0.;
    const double Base = ReadNumber(Defense, TEXT("magicBase"));
    const double Per = ReadNumber(Defense, TEXT("magicPerEnhance"));
    const double Curve = ReadNumber(Defense, TEXT("magicEnhanceCurve"));
    const double Level = FMath::Clamp(ColdSteelInventory::Number(Item, TEXT("enhanceLevel")), 0., double(FMath::Max(0, MaxLevel)));
    double Value = EvaluateDefenseCurve(Base, Per, Curve, Level);
    const double Mul = ColdSteelWoodQuality::Multiplier(Item, ColdSteelWoodQuality::EChannel::Defense);
    return ApplyDefenseQuality(Value, Mul, ColdSteelMaintenance::Multiplier(Data));
}

FShieldStats Evaluate(const FColdSteelItem& Item, const UColdSteelStatusModel* Profile, const FGunsmithParts* PartsOverride)
{
    FShieldStats Result;
    const auto Data = CombatItemFormula::ReadOnly(Item);
    const auto Defense = ReadSubObject(Data, TEXT("defense"));
    const auto Shield = ReadSubObject(Data, TEXT("shield"));
    const auto Enhancement = ReadSubObject(Data, TEXT("enhancement"));

    int32 MaxLimit = int32(ReadNumber(Enhancement, TEXT("maxLevel"), 0.));
    if (MaxLimit <= 0)
    {
        if (const auto* GI = Profile ? Profile->GetGameInstance() : nullptr)
            if (const auto* Sys = GI->GetSubsystem<UColdSteelEnhancementSystem>())
                MaxLimit = Sys->MaxLevel(Item);
    }
    Result.MaxEnhanceLevel = MaxLimit > 0 ? FMath::Clamp(MaxLimit, 1, 100) : DefaultMaxEnhanceLevel;
    Result.EnhanceLevel = FMath::Clamp(int32(ColdSteelInventory::Number(Item, TEXT("enhanceLevel"))), 0, Result.MaxEnhanceLevel);

    Result.BasePhysicalDefense = ReadNumber(Defense, TEXT("base"));
    Result.PhysicalPerEnhance = ReadNumber(Defense, TEXT("perEnhance"));
    Result.PhysicalEnhanceCurve = ReadNumber(Defense, TEXT("enhanceCurve"));
    Result.BaseMagicDefense = ReadNumber(Defense, TEXT("magicBase"));
    Result.MagicPerEnhance = ReadNumber(Defense, TEXT("magicPerEnhance"));
    Result.MagicEnhanceCurve = ReadNumber(Defense, TEXT("magicEnhanceCurve"));

    Result.PhysicalDefense = EvaluateDefenseCurve(
        Result.BasePhysicalDefense, Result.PhysicalPerEnhance, Result.PhysicalEnhanceCurve, Result.EnhanceLevel);
    Result.MagicDefense = EvaluateDefenseCurve(
        Result.BaseMagicDefense, Result.MagicPerEnhance, Result.MagicEnhanceCurve, Result.EnhanceLevel);
    const double CraftMul = ColdSteelWoodQuality::Multiplier(Item, ColdSteelWoodQuality::EChannel::Defense);
    Result.CraftQualityMultiplier = CraftMul;
    Result.EnhancedFormulaMultiplier = ColdSteelMaintenance::Multiplier(Data);
    Result.PhysicalDefense = ApplyDefenseQuality(Result.PhysicalDefense, CraftMul, Result.EnhancedFormulaMultiplier);
    Result.MagicDefense = ApplyDefenseQuality(Result.MagicDefense, CraftMul, Result.EnhancedFormulaMultiplier);

    double StaminaMul = ReadNumber(Shield, TEXT("guardStaminaMultiplier"), 1.);
    double ParryMul = ReadNumber(Shield, TEXT("parryWindowMultiplier"), 1.);
    double ParryStunMul = 1.;

    if (const auto* GI = Profile ? Profile->GetGameInstance() : nullptr)
    {
        if (const auto* Gunsmith = GI->GetSubsystem<UGunsmithSystem>(); Gunsmith && Gunsmith->IsShield(Item.Definition))
        {
            const FGunsmithParts ResolvedParts = PartsOverride ? *PartsOverride : Gunsmith->Installed(Item);
            Result.Modifiers = Gunsmith->Calculate(Item.Definition, ResolvedParts).Shield;
            if (!FMath::IsNearlyEqual(Result.Modifiers.PhysicalDefense, 1.) || !FMath::IsNearlyZero(Result.Modifiers.PhysicalDefenseAdd))
                Result.PhysicalDefense = FMath::Max(0., FMath::RoundToDouble(Result.PhysicalDefense * Result.Modifiers.PhysicalDefense + Result.Modifiers.PhysicalDefenseAdd));
            if (!FMath::IsNearlyEqual(Result.Modifiers.MagicDefense, 1.) || !FMath::IsNearlyZero(Result.Modifiers.MagicDefenseAdd))
                Result.MagicDefense = FMath::Max(0., FMath::RoundToDouble(Result.MagicDefense * Result.Modifiers.MagicDefense + Result.Modifiers.MagicDefenseAdd));
            StaminaMul *= Result.Modifiers.GuardStamina;
            ParryMul *= Result.Modifiers.ParryWindow;
            ParryStunMul *= Result.Modifiers.ParryStun;
        }
    }

    Result.GuardStaminaMultiplier = FMath::Clamp(StaminaMul, MinGuardStaminaMultiplier, MaxGuardStaminaMultiplier);
    Result.ParryWindowMultiplier = FMath::Clamp(ParryMul, MinParryWindowMultiplier, MaxParryWindowMultiplier);
    Result.ParryStunMultiplier = FMath::Clamp(ParryStunMul, MinParryWindowMultiplier, MaxParryWindowMultiplier);
    return Result;
}

double ActiveGuardStaminaMultiplier(const UColdSteelStatusModel* Profile)
{
    const FColdSteelItem* Shield = Profile ? Profile->ActiveShield() : nullptr;
    if (!Shield) return 1.;
    double Mul = Evaluate(*Shield, Profile).GuardStaminaMultiplier;
    const float MasteryCdr = Profile->MasteryEffect(TEXT("shieldMastery")).CooldownReduction;
    if (MasteryCdr > 0.f) Mul *= FMath::Max(0.20, 1. - double(MasteryCdr));
    return FMath::Clamp(Mul, MinGuardStaminaMultiplier, MaxGuardStaminaMultiplier);
}

double ActiveParryWindowMultiplier(const UColdSteelStatusModel* Profile)
{
    const FColdSteelItem* Shield = Profile ? Profile->ActiveShield() : nullptr;
    if (!Shield) return 1.;
    double Mul = Evaluate(*Shield, Profile).ParryWindowMultiplier;
    const float MasteryParry = Profile->MasteryEffect(TEXT("shieldMastery")).CooldownReduction;
    if (MasteryParry > 0.f) Mul *= 1. + double(MasteryParry);
    return FMath::Clamp(Mul, MinParryWindowMultiplier, MaxParryWindowMultiplier);
}

double ActiveParryStunMultiplier(const UColdSteelStatusModel* Profile)
{
    const FColdSteelItem* Shield = Profile ? Profile->ActiveShield() : nullptr;
    if (!Shield) return 1.;
    return FMath::Clamp(Evaluate(*Shield, Profile).ParryStunMultiplier, MinParryWindowMultiplier, MaxParryWindowMultiplier);
}

double ActiveGuardMeleeReflectRatio(const UColdSteelStatusModel* Profile)
{
    const FColdSteelItem* Shield = Profile ? Profile->ActiveShield() : nullptr;
    if (!Shield) return 0.;
    return FMath::Clamp(Evaluate(*Shield, Profile).Modifiers.GuardMeleeReflectRatio, 0., 1.);
}

double ActiveActionStaminaMultiplier(const UColdSteelStatusModel* Profile)
{
    const FColdSteelItem* Shield = Profile ? Profile->ActiveShield() : nullptr;
    if (!Shield) return 1.;
    return FMath::Clamp(Evaluate(*Shield, Profile).Modifiers.ActionStamina, 0.25, 2.0);
}

double ActiveMartialCooldownMultiplier(const UColdSteelStatusModel* Profile)
{
    const FColdSteelItem* Shield = Profile ? Profile->ActiveShield() : nullptr;
    if (!Shield) return 1.;
    return FMath::Clamp(Evaluate(*Shield, Profile).Modifiers.MartialCooldown, 0.25, 2.0);
}

double ActiveRangedDamageReduction(const UColdSteelStatusModel* Profile)
{
    const FColdSteelItem* Shield = Profile ? Profile->ActiveShield() : nullptr;
    if (!Shield) return 0.;
    return FMath::Clamp(Evaluate(*Shield, Profile).Modifiers.RangedDamageReduction, 0., 0.75);
}

double ActivePhysicalDamageReduction(const UColdSteelStatusModel* Profile)
{
    const FColdSteelItem* Shield = Profile ? Profile->ActiveShield() : nullptr;
    if (!Shield) return 0.;
    return FMath::Clamp(Evaluate(*Shield, Profile).Modifiers.PhysicalDamageReduction, 0., 0.75);
}

double ActiveMagicDamageReduction(const UColdSteelStatusModel* Profile)
{
    const FColdSteelItem* Shield = Profile ? Profile->ActiveShield() : nullptr;
    if (!Shield) return 0.;
    return FMath::Clamp(Evaluate(*Shield, Profile).Modifiers.MagicDamageReduction, 0., 0.75);
}

double ActiveGuardRangedStaminaMultiplier(const UColdSteelStatusModel* Profile)
{
    const FColdSteelItem* Shield = Profile ? Profile->ActiveShield() : nullptr;
    if (!Shield) return 1.;
    return FMath::Clamp(Evaluate(*Shield, Profile).Modifiers.GuardRangedStamina, MinGuardStaminaMultiplier, MaxGuardStaminaMultiplier);
}

double ActiveGuardMagicStaminaMultiplier(const UColdSteelStatusModel* Profile)
{
    const FColdSteelItem* Shield = Profile ? Profile->ActiveShield() : nullptr;
    if (!Shield) return 1.;
    return FMath::Clamp(Evaluate(*Shield, Profile).Modifiers.GuardMagicStamina, MinGuardStaminaMultiplier, MaxGuardStaminaMultiplier);
}

double ActiveGuardMoveSpeedMultiplier(const UColdSteelStatusModel* Profile)
{
    const FColdSteelItem* Shield = Profile ? Profile->ActiveShield() : nullptr;
    if (!Shield) return 1.;
    return FMath::Clamp(Evaluate(*Shield, Profile).Modifiers.GuardMoveSpeed, 0.50, 2.00);
}

double ActiveGuardRaiseSpeedMultiplier(const UColdSteelStatusModel* Profile)
{
    const FColdSteelItem* Shield = Profile ? Profile->ActiveShield() : nullptr;
    if (!Shield) return 1.;
    return FMath::Clamp(Evaluate(*Shield, Profile).Modifiers.GuardRaiseSpeed, 0.50, 2.50);
}

double ActiveShieldThrowCooldownMultiplier(const UColdSteelStatusModel* Profile)
{
    const FColdSteelItem* Shield = Profile ? Profile->ActiveShield() : nullptr;
    if (!Shield) return 1.;
    return FMath::Clamp(Evaluate(*Shield, Profile).Modifiers.ShieldThrowCooldown, 0.25, 2.00);
}

double ActiveBlockReductionAdd(const UColdSteelStatusModel* Profile)
{
    const FColdSteelItem* Shield = Profile ? Profile->ActiveShield() : nullptr;
    if (!Shield) return 0.;
    return FMath::Clamp(Evaluate(*Shield, Profile).Modifiers.BlockReductionAdd, 0., 0.45);
}

double ActiveFirearmRecoilMultiplier(const UColdSteelStatusModel* Profile)
{
    const FColdSteelItem* Shield = Profile ? Profile->ActiveShield() : nullptr;
    if (!Shield) return 1.;
    return FMath::Clamp(Evaluate(*Shield, Profile).Modifiers.FirearmRecoil, 0.40, 2.00);
}

double ActiveFirearmStabilityBonus(const UColdSteelStatusModel* Profile)
{
    const FColdSteelItem* Shield = Profile ? Profile->ActiveShield() : nullptr;
    if (!Shield) return 0.;
    return FMath::Clamp(Evaluate(*Shield, Profile).Modifiers.FirearmStabilityBonus, -0.50, 1.00);
}

double ActiveFirearmReloadSpeedMultiplier(const UColdSteelStatusModel* Profile)
{
    const FColdSteelItem* Shield = Profile ? Profile->ActiveShield() : nullptr;
    if (!Shield) return 1.;
    return FMath::Clamp(Evaluate(*Shield, Profile).Modifiers.FirearmReloadSpeed, 0.50, 2.50);
}

double ActiveOffhandReloadLowerSpeedMultiplier(const UColdSteelStatusModel* Profile)
{
    const FColdSteelItem* Shield = Profile ? Profile->ActiveShield() : nullptr;
    if (!Shield) return 1.;
    const FShieldModifiers Mods = Evaluate(*Shield, Profile).Modifiers;
    // Pre-reload shield lowering accelerates tightly with guard raise speed, firearm reload speed,
    // and an extra notched-rim drop-handoff boost (0.55 s -> ~0.25 s) synchronized with client & server!
    const double Raise = FMath::Clamp(Mods.GuardRaiseSpeed, 0.50, 2.50);
    const double Reload = FMath::Clamp(Mods.FirearmReloadSpeed, 0.50, 2.50);
    const double NotchDrop = Mods.bNotchedRim ? 1.35 : 1.0;
    return FMath::Clamp(Raise * Reload * NotchDrop, 0.50, 3.25);
}

double ActiveOffhandReloadRaiseSpeedMultiplier(const UColdSteelStatusModel* Profile)
{
    const FColdSteelItem* Shield = Profile ? Profile->ActiveShield() : nullptr;
    if (!Shield) return 1.;
    const FShieldModifiers Mods = Evaluate(*Shield, Profile).Modifiers;
    const double Raise = FMath::Clamp(Mods.GuardRaiseSpeed, 0.50, 2.50);
    const double Reload = FMath::Clamp(Mods.FirearmReloadSpeed, 0.50, 2.50);
    return FMath::Clamp(Raise * Reload, 0.50, 2.80);
}

bool ActiveHasNotchedRim(const UColdSteelStatusModel* Profile)
{
    const FColdSteelItem* Shield = Profile ? Profile->ActiveShield() : nullptr;
    if (!Shield) return false;
    return Evaluate(*Shield, Profile).Modifiers.bNotchedRim;
}

bool IsGuardableActiveMagicAttack(const UDamageType* Type)
{
    if (!Type || !CombatFormulaRuntime::IsMagic(Type))
        return false;
    if (Type->IsA<UCorrosivePusDamage>())
        return false;
    // Allow Hanging Bell M09 active resonance shockwave (inherits UStatusMagicDamage),
    // while strictly rejecting status/ground DoTs (burn DoT, mine poison, hot oil, witch poison pool, M10 gas).
    if (Type->IsA<UStatusMagicDamage>() && !Type->IsA<UM09ResonanceDamage>())
        return false;
    return true;
}

bool IsRangedIncomingAttack(const UDamageType* Type, const AActor* Causer)
{
    if (Type && (Type->IsA<UCombatDirectDamage>()
        || Type->IsA<UFPSSurvivalDamage>()
        || Type->IsA<UMaggotPoisonDamage>()
        || Type->IsA<UCorrosivePusDamage>()
        || (Type->IsA<UStatusMagicDamage>() && !Type->IsA<UM09ResonanceDamage>())))
        return false;
    if (Causer && Causer->FindComponentByClass<UProjectileMovementComponent>())
        return true;
    if (Type && (Type->IsA<UEnemyRangedDamage>() || Type->IsA<UWildlifeGunDamage>()))
        return true;
    if (IsGuardableActiveMagicAttack(Type))
        return true;
    if (const auto* WeaponHit = CombatFormulaRuntime::ActiveWeaponHit; WeaponHit && !WeaponHit->bMelee)
        return true;
    return false;
}

bool IsPhysicalIncomingAttack(const UDamageType* Type, const AActor* Attacker, const AActor* Victim)
{
    if (Type && (Type->IsA<UCombatDirectDamage>()
        || Type->IsA<UFPSSurvivalDamage>()
        || Type->IsA<UMaggotPoisonDamage>()
        || Type->IsA<UCorrosivePusDamage>()
        || Type->IsA<UAbsoluteZeroShatterDamage>()))
        return false;
    if (CombatFormulaRuntime::IsMagic(Type))
        return false;
    if (Attacker && Attacker != Victim && UStarMarrowComponent::ChargesDamage(Attacker))
        return false;
    return true;
}

bool IsMagicIncomingAttack(const UDamageType* Type, const AActor* Attacker, const AActor* Victim)
{
    if (Type && (Type->IsA<UCombatDirectDamage>() || Type->IsA<UFPSSurvivalDamage>() || Type->IsA<UMaggotPoisonDamage>()))
        return false;
    if (CombatFormulaRuntime::IsMagic(Type))
        return true;
    if (Type && Type->IsA<UAbsoluteZeroShatterDamage>())
        return true;
    if (Attacker && Attacker != Victim && UStarMarrowComponent::ChargesDamage(Attacker))
        return true;
    return false;
}

const FColdSteelItem* PairedOffhandShield(const FColdSteelItem* Main, const UColdSteelStatusModel* Profile)
{
    if (!Main || !Profile || Profile->ActiveProductionTool()) return nullptr;
    const FColdSteelItem* Active = Profile->Equipped();
    if (!Active || Active->InstanceId != Main->InstanceId) return nullptr;
    if (ColdSteelInventory::Flag(*Main, TEXT("isTwoHanded"))) return nullptr;
    const FColdSteelItem* Shield = Profile->ActiveShield();
    return Shield && Shield->InstanceId != Main->InstanceId ? Shield : nullptr;
}

FString FormatPhysicalFormula(const FShieldStats& Stats)
{
    return FormatDefenseExpression(Stats.BasePhysicalDefense, Stats.PhysicalPerEnhance, Stats.PhysicalEnhanceCurve, Stats.CraftQualityMultiplier, Stats.EnhancedFormulaMultiplier);
}

FString FormatMagicFormula(const FShieldStats& Stats)
{
    if (Stats.BaseMagicDefense <= 0. && Stats.MagicPerEnhance <= 0. && Stats.MagicEnhanceCurve <= 0.)
        return TEXT("—");
    return FormatDefenseExpression(Stats.BaseMagicDefense, Stats.MagicPerEnhance, Stats.MagicEnhanceCurve, Stats.CraftQualityMultiplier, Stats.EnhancedFormulaMultiplier);
}
}

#if !UE_BUILD_SHIPPING
#include "ShieldValidation.inl"
#endif
