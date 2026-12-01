#include "ShieldStats.h"
#include "../Combat/CombatItemFormula.h"
#include "../UI/ColdSteelEnhancementSystem.h"
#include "../UI/ColdSteelStatusModel.h"
#include "Dom/JsonObject.h"
#include "Engine/GameInstance.h"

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

FString FormatDefenseExpression(double Base, double PerEnhance, double Curve)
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
    return TEXT("⌊") + Expr + TEXT("⌋");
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
    return EvaluateDefenseCurve(Base, Per, Curve, Level);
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
    return EvaluateDefenseCurve(Base, Per, Curve, Level);
}

FShieldStats Evaluate(const FColdSteelItem& Item, const UColdSteelStatusModel* Profile)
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

    const double StaminaMul = ReadNumber(Shield, TEXT("guardStaminaMultiplier"), 1.);
    const double ParryMul = ReadNumber(Shield, TEXT("parryWindowMultiplier"), 1.);
    Result.GuardStaminaMultiplier = FMath::Clamp(StaminaMul, MinGuardStaminaMultiplier, MaxGuardStaminaMultiplier);
    Result.ParryWindowMultiplier = FMath::Clamp(ParryMul, MinParryWindowMultiplier, MaxParryWindowMultiplier);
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
    return FormatDefenseExpression(Stats.BasePhysicalDefense, Stats.PhysicalPerEnhance, Stats.PhysicalEnhanceCurve);
}

FString FormatMagicFormula(const FShieldStats& Stats)
{
    if (Stats.BaseMagicDefense <= 0. && Stats.MagicPerEnhance <= 0. && Stats.MagicEnhanceCurve <= 0.)
        return TEXT("—");
    return FormatDefenseExpression(Stats.BaseMagicDefense, Stats.MagicPerEnhance, Stats.MagicEnhanceCurve);
}
}

#if !UE_BUILD_SHIPPING
#include "ShieldValidation.inl"
#endif
