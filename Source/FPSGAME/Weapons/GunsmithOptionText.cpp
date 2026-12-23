#include "GunsmithOptionText.h"
#include "GunsmithSystem.h"
#include "../UI/ColdSteelWeaponText.h"

namespace ColdSteelGunsmithText
{
namespace
{
void AppendIfValid(TArray<TPair<FString, int32>>& Out, TPair<FString, int32> Entry)
{
    if (!Entry.Key.IsEmpty())
    {
        Out.Add(MoveTemp(Entry));
    }
}

FString NormalizeSpacingAndSigns(const FString& In)
{
    FString Text = In.TrimStartAndEnd();
    if (Text.IsEmpty()) return Text;

    // 统一全角加减号为标准 ASCII +/-
    Text.ReplaceInline(TEXT("＋"), TEXT("+"));
    Text.ReplaceInline(TEXT("−"), TEXT("-"));
    Text.ReplaceInline(TEXT("－"), TEXT("-"));

    // 在首个数值符号（+ / -）前插入单一半角空格，消除 "物理伤害+10%" 与 "物理伤害 +10%" 混杂
    int32 SignIdx = INDEX_NONE;
    for (int32 i = 1; i < Text.Len(); ++i)
    {
        const TCHAR Ch = Text[i];
        if ((Ch == TEXT('+') || Ch == TEXT('-')) && i + 1 < Text.Len() && FChar::IsDigit(Text[i + 1]))
        {
            SignIdx = i;
            break;
        }
    }
    if (SignIdx != INDEX_NONE)
    {
        FString Prefix = Text.Left(SignIdx).TrimEnd();
        FString Suffix = Text.Mid(SignIdx).TrimStartAndEnd();
        // 规范常见单位前空格（% / × / ° 紧贴数字；发 / ms / s / m / cm / 层 前留一格）
        auto EnsureUnitSpace = [&Suffix](const TCHAR* Unit)
        {
            const int32 ULen = FCString::Strlen(Unit);
            if (Suffix.EndsWith(Unit) && Suffix.Len() > ULen)
            {
                const TCHAR Before = Suffix[Suffix.Len() - ULen - 1];
                if (FChar::IsDigit(Before))
                {
                    Suffix = Suffix.Left(Suffix.Len() - ULen) + TEXT(" ") + Unit;
                }
            }
        };
        EnsureUnitSpace(TEXT("发"));
        EnsureUnitSpace(TEXT("ms"));
        EnsureUnitSpace(TEXT("cm"));
        EnsureUnitSpace(TEXT("m/s"));
        EnsureUnitSpace(TEXT("层"));
        if (Suffix.EndsWith(TEXT("s")) && !Suffix.EndsWith(TEXT("ms")) && !Suffix.EndsWith(TEXT("m/s")) && Suffix.Len() > 1)
        {
            if (FChar::IsDigit(Suffix[Suffix.Len() - 2]))
                Suffix = Suffix.Left(Suffix.Len() - 1) + TEXT(" s");
        }
        if (Suffix.EndsWith(TEXT("m")) && !Suffix.EndsWith(TEXT("cm")) && Suffix.Len() > 1)
        {
            if (FChar::IsDigit(Suffix[Suffix.Len() - 2]))
                Suffix = Suffix.Left(Suffix.Len() - 1) + TEXT(" m");
        }
        Text = Prefix + TEXT(" ") + Suffix;
    }
    return Text;
}
}

FString FormatCompactNumber(double Value, int32 MaxDecimals)
{
    const double RoundedInt = FMath::RoundToDouble(Value);
    if (MaxDecimals <= 0 || FMath::IsNearlyEqual(Value, RoundedInt, 0.005))
    {
        return FString::Printf(TEXT("%.0f"), RoundedInt);
    }
    FString Str = FString::Printf(TEXT("%.*f"), MaxDecimals, Value);
    while (Str.Contains(TEXT(".")) && Str.EndsWith(TEXT("0")))
    {
        Str.LeftChopInline(1);
    }
    if (Str.EndsWith(TEXT(".")))
    {
        Str.LeftChopInline(1);
    }
    return Str;
}

TPair<FString, int32> FormatPercent(const TCHAR* Label, double DeltaPercent, bool bLowerBetter)
{
    if (FMath::Abs(DeltaPercent) < 0.05) return {};
    const TCHAR* Sign = DeltaPercent > 0.0 ? TEXT("+") : TEXT("-");
    const int32 Benefit = ((DeltaPercent > 0.0) != bLowerBetter) ? 1 : -1;
    return { FString::Printf(TEXT("%s %s%s%%"), Label, Sign, *FormatCompactNumber(FMath::Abs(DeltaPercent), 1)), Benefit };
}

TPair<FString, int32> FormatMultiplier(const TCHAR* Label, double Multiplier, bool bLowerBetter)
{
    return FormatPercent(Label, (Multiplier - 1.0) * 100.0, bLowerBetter);
}

TPair<FString, int32> FormatFlat(const TCHAR* Label, double DeltaValue, const TCHAR* Unit, bool bLowerBetter, int32 MaxDecimals)
{
    if (FMath::Abs(DeltaValue) < 1e-4) return {};
    const TCHAR* Sign = DeltaValue > 0.0 ? TEXT("+") : TEXT("-");
    const int32 Benefit = ((DeltaValue > 0.0) != bLowerBetter) ? 1 : -1;
    const FString UnitStr(Unit ? Unit : TEXT(""));
    const FString Sep = (!UnitStr.IsEmpty() && !UnitStr.StartsWith(TEXT(" ")) &&
        UnitStr != TEXT("%") && UnitStr != TEXT("×") && UnitStr != TEXT("°"))
        ? TEXT(" ") : TEXT("");
    return { FString::Printf(TEXT("%s %s%s%s%s"), Label, Sign, *FormatCompactNumber(FMath::Abs(DeltaValue), MaxDecimals), *Sep, *UnitStr), Benefit };
}

void PopulateBowEffects(FGunsmithOption& Option)
{
    const auto& B = Option.Bow;
    TArray<TPair<FString, int32>> Out;
    AppendIfValid(Out, FormatMultiplier(ColdSteelWeaponText::BaseDamageModifier, B.Damage, false));
    AppendIfValid(Out, FormatMultiplier(ColdSteelWeaponText::SingleArrowDamage, B.ShotDamage, false));
    AppendIfValid(Out, FormatMultiplier(ColdSteelWeaponText::PhysicalDamage, B.PhysicalDamage, false));
    AppendIfValid(Out, FormatMultiplier(ColdSteelWeaponText::PiercingArrowDamage, B.PiercingDamage, false));
    AppendIfValid(Out, FormatMultiplier(ColdSteelWeaponText::MagicDamage, B.MagicDamage, false));
    AppendIfValid(Out, FormatPercent(ColdSteelWeaponText::CriticalBonus, B.CriticalDamageBonus * 100.0, false));
    AppendIfValid(Out, FormatMultiplier(ColdSteelWeaponText::EffectiveRange, B.Range, false));
    AppendIfValid(Out, FormatMultiplier(ColdSteelWeaponText::ProjectileSpeed, B.Speed, false));
    AppendIfValid(Out, FormatPercent(ColdSteelWeaponText::DrawSpeed, B.DrawSpeedBonus * 100.0, false));
    AppendIfValid(Out, FormatMultiplier(ColdSteelWeaponText::DrawTime, B.Draw, true));
    AppendIfValid(Out, FormatMultiplier(ColdSteelWeaponText::NockTime, B.Nock, true));
    AppendIfValid(Out, FormatPercent(ColdSteelWeaponText::RhythmWindow, B.RhythmWindowBonus * 100.0, false));
    AppendIfValid(Out, FormatMultiplier(ColdSteelWeaponText::StaminaCost, B.Stamina, true));
    AppendIfValid(Out, FormatMultiplier(ColdSteelWeaponText::BowChargeStamina, B.ChargeStamina, true));
    AppendIfValid(Out, FormatMultiplier(ColdSteelWeaponText::ManaCost, B.ManaCost, true));
    AppendIfValid(Out, FormatMultiplier(ColdSteelWeaponText::Sway, B.Sway, true));
    AppendIfValid(Out, FormatMultiplier(ColdSteelWeaponText::HipSpread, B.Spread, true));
    AppendIfValid(Out, FormatMultiplier(ColdSteelWeaponText::ADS, B.ADS, true));
    Option.Effects = MoveTemp(Out);
}

void PopulateMissingMeleeEffects(FGunsmithOption& Option)
{
    if (!Option.Effects.IsEmpty()) return;
    const auto& M = Option.Melee;
    TArray<TPair<FString, int32>> Out;
    AppendIfValid(Out, FormatMultiplier(ColdSteelWeaponText::BaseDamageModifier, M.Damage, false));
    AppendIfValid(Out, FormatMultiplier(ColdSteelWeaponText::PhysicalDamage, M.PhysicalDamage, false));
    AppendIfValid(Out, FormatMultiplier(ColdSteelWeaponText::PhysicalAttack, M.PhysicalAttackMultiplier, false));
    AppendIfValid(Out, FormatFlat(ColdSteelWeaponText::PhysicalAttack, M.PhysicalAttackAdd, TEXT(""), false, 0));
    AppendIfValid(Out, FormatMultiplier(ColdSteelWeaponText::AttackSpeed, M.AttackSpeed, false));
    AppendIfValid(Out, FormatMultiplier(ColdSteelWeaponText::AttackDistance, M.Range, false));
    AppendIfValid(Out, FormatMultiplier(ColdSteelWeaponText::StaminaCost, M.Stamina, true));
    AppendIfValid(Out, FormatMultiplier(ColdSteelWeaponText::ToughnessDamage, M.ToughnessDamage, false));
    AppendIfValid(Out, FormatPercent(ColdSteelWeaponText::ArmorPenetration, M.PhysicalArmorPenetration * 100.0, false));
    AppendIfValid(Out, FormatPercent(ColdSteelWeaponText::CriticalChance, M.CriticalChanceAdd + M.MeleeCriticalChanceAdd, false));
    AppendIfValid(Out, FormatPercent(ColdSteelWeaponText::CriticalBonus, M.MeleeCriticalDamageBonus * 100.0, false));
    AppendIfValid(Out, FormatPercent(ColdSteelWeaponText::HeavyChargeSpeed, M.HeavyChargeSpeedBonus * 100.0, false));
    AppendIfValid(Out, FormatMultiplier(TEXT("重击物理伤害"), M.OathHeavyPhysical, false));
    AppendIfValid(Out, FormatMultiplier(TEXT("重击蓄力耗体"), M.OathChargeStamina, true));
    if (M.JingangBonus > 0.0)
    {
        AppendIfValid(Out, FormatPercent(ColdSteelWeaponText::PhysicalDefense, M.JingangBonus * 100.0, false));
        AppendIfValid(Out, FormatPercent(ColdSteelWeaponText::MagicDefense, M.JingangBonus * 100.0, false));
    }
    AppendIfValid(Out, FormatMultiplier(TEXT("G 飞剑冷却"), M.RuneBladeCooldown, true));
    AppendIfValid(Out, FormatMultiplier(ColdSteelWeaponText::AllSkillCooldown, M.SkillCooldown, true));
    AppendIfValid(Out, FormatMultiplier(ColdSteelWeaponText::MartialCooldown, M.MartialCooldown, true));
    AppendIfValid(Out, FormatMultiplier(ColdSteelWeaponText::MagicCooldown, M.MagicCooldown, true));
    AppendIfValid(Out, FormatMultiplier(ColdSteelWeaponText::MagicDamage, M.MagicDamage, false));
    AppendIfValid(Out, FormatMultiplier(ColdSteelWeaponText::ManaCost, M.MagicCost, true));
    Option.Effects = MoveTemp(Out);
}

void NormalizeOption(FGunsmithOption& Option, EOptionDomain Domain)
{
    if (Domain == EOptionDomain::Bow && Option.Effects.IsEmpty())
    {
        PopulateBowEffects(Option);
    }
    else if (Domain == EOptionDomain::Melee && Option.Effects.IsEmpty())
    {
        PopulateMissingMeleeEffects(Option);
    }

    for (auto& Ef : Option.Effects)
    {
        Ef.Key = NormalizeSpacingAndSigns(Ef.Key);
    }
    Option.Effects.RemoveAll([](const TPair<FString, int32>& Ef) { return Ef.Key.IsEmpty(); });

    for (FString& Sp : Option.SpecialEffects)
    {
        Sp.TrimStartAndEndInline();
        FString Title, Body;
        if (!Sp.Contains(TEXT("｜")) && SplitSpecialEffect(Sp, Title, Body) && !Title.IsEmpty())
        {
            Sp = Title + TEXT("｜") + Body;
        }
    }
    Option.SpecialEffects.RemoveAll([](const FString& Sp) { return Sp.IsEmpty(); });
}

bool SplitEffectPair(const FString& EffectText, FString& OutLabel, FString& OutValue)
{
    const FString Trimmed = EffectText.TrimStartAndEnd();
    if (Trimmed.IsEmpty()) return false;

    // 优先定位 "<术语> <+/-数字...>"
    for (int32 i = 1; i < Trimmed.Len(); ++i)
    {
        const TCHAR Ch = Trimmed[i];
        if ((Ch == TEXT('+') || Ch == TEXT('-') || Ch == TEXT('＋') || Ch == TEXT('−')) &&
            i + 1 < Trimmed.Len() && FChar::IsDigit(Trimmed[i + 1]))
        {
            OutLabel = Trimmed.Left(i).TrimEnd();
            OutValue = Trimmed.Mid(i).TrimStartAndEnd();
            return !OutLabel.IsEmpty() && !OutValue.IsEmpty();
        }
    }

    // 其次定位 "<术语> <数字...>"（如 "基础射击间隔 430 ms" 或 "光学倍率 2×"）或 "<术语> <模式值>"
    int32 SpaceIdx = INDEX_NONE;
    if (Trimmed.FindChar(TEXT(' '), SpaceIdx) && SpaceIdx > 0 && SpaceIdx + 1 < Trimmed.Len())
    {
        const FString Left = Trimmed.Left(SpaceIdx).TrimEnd();
        const FString Right = Trimmed.Mid(SpaceIdx + 1).TrimStartAndEnd();
        if (!Left.IsEmpty() && !Right.IsEmpty() && Left.Len() <= 10 && Right.Len() <= 16)
        {
            OutLabel = Left;
            OutValue = Right;
            return true;
        }
    }
    return false;
}

bool SplitSpecialEffect(const FString& Raw, FString& OutTitle, FString& OutBody)
{
    const FString Trimmed = Raw.TrimStartAndEnd();
    if (Trimmed.IsEmpty()) return false;
    if (Trimmed.Split(TEXT("｜"), &OutTitle, &OutBody))
    {
        OutTitle.TrimStartAndEndInline();
        OutBody.TrimStartAndEndInline();
        return !OutTitle.IsEmpty() && !OutBody.IsEmpty();
    }
    if (Trimmed.Split(TEXT("|"), &OutTitle, &OutBody))
    {
        OutTitle.TrimStartAndEndInline();
        OutBody.TrimStartAndEndInline();
        return !OutTitle.IsEmpty() && !OutBody.IsEmpty();
    }
    int32 ColonIdx = INDEX_NONE;
    if (Trimmed.FindChar(TEXT('：'), ColonIdx) && ColonIdx > 0 && ColonIdx <= 12 && ColonIdx + 1 < Trimmed.Len())
    {
        OutTitle = Trimmed.Left(ColonIdx).TrimStartAndEnd();
        OutBody = Trimmed.Mid(ColonIdx + 1).TrimStartAndEnd();
        return !OutTitle.IsEmpty() && !OutBody.IsEmpty();
    }
    OutTitle.Empty();
    OutBody = Trimmed;
    return false;
}
}
