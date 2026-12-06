#pragma once
#include "CoreMinimal.h"

class UColdSteelStatusModel;

namespace ColdSteelStatusTooltip
{
    enum class ERowTone : uint8 { Neutral, Positive, Negative, Gold };

    struct FBreakdownRow
    {
        FString Label;
        FString Value;
        ERowTone Tone = ERowTone::Neutral;
    };

    struct FImpactTile
    {
        FString Label;
        FString Value;
    };

    struct FSpec
    {
        FString Kicker;
        FString Title;
        FString Value;
        FString Badge;
        bool bBadgeDanger = false;
        bool bDangerTheme = false;
        TArray<FBreakdownRow> Breakdown;
        TArray<FImpactTile> Impacts;
        FString Conclusion;
        TArray<FString> Formulas;

        FString BuildSignature() const
        {
            FString Sig = Kicker + TEXT("|") + Title + TEXT("|") + Value + TEXT("|") + Badge + TEXT("|") + Conclusion;
            Sig += bDangerTheme ? TEXT("|D1") : TEXT("|D0");
            for (const auto& R : Breakdown) Sig += TEXT("|") + R.Label + TEXT("=") + R.Value;
            for (const auto& I : Impacts) Sig += TEXT("|") + I.Label + TEXT(":") + I.Value;
            for (const auto& F : Formulas) Sig += TEXT("|") + F;
            return Sig;
        }
    };

    void BuildSpec(
        const FString& Key,
        const FString& DisplayTitle,
        const FString& DisplayValue,
        const UColdSteelStatusModel* Model,
        const TMap<FString, FString>& DynamicContexts,
        FSpec& Out);
}
