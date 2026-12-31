#pragma once

#include "../UI/ColdSteelItemInstance.h"
#include "../UI/ColdSteelItemReadCache.h"

namespace ColdSteelMaintenance
{
    inline constexpr const TCHAR* EffectKey = TEXT("enhancedFormulaMultiplier");

    // The surviving prefix belongs to this instance. A comparison with
    // processing removed has no merged effects, even if it still has a name.
    inline double Multiplier(const TSharedPtr<const FJsonObject>& Data)
    {
        const TSharedPtr<FJsonObject>* Effects = nullptr;
        double Value = 1.;
        if (Data && Data->TryGetObjectField(TEXT("_enchantEffects"), Effects) && *Effects &&
            (*Effects)->TryGetNumberField(EffectKey, Value) && FMath::IsFinite(Value) &&
            Value >= 1. && Value <= 1.12)
            return Value;
        return 1.;
    }

    inline double Multiplier(const FColdSteelItem& Item)
    {
        return Multiplier(ColdSteelItemData::Read(Item.Data));
    }

    inline FString Format(double Value)
    {
        return FString::Printf(TEXT("×%.2f"), Value);
    }

    inline FString Append(const FString& Formula, double Value)
    {
        return Value > 1. ? TEXT("(") + Formula + TEXT(")") + Format(Value) : Formula;
    }
}
