#pragma once
#include "CoreMinimal.h"

class UColdSteelStatusModel;
class APlayerController;
struct FColdSteelItem;

namespace AlchemyPlans
{
    inline constexpr TCHAR Prefix[] = TEXT("alchemy_plan_");
    inline constexpr TCHAR CalmingIncense[] = TEXT("alchemy_plan_brew_calming_incense_oil");
    inline constexpr TCHAR ScrollIcon[] = TEXT("Icons/WovenScroll/alchemy_blueprint_green.png");
    inline constexpr TCHAR Dye[] = TEXT("/Game/Items/MagicScroll/Woven/MI_AlchemyGreen.MI_AlchemyGreen");
    inline constexpr TCHAR Locked[] = TEXT("尚未学习该药品的设计图");

    inline bool IsPlan(const FString& Id) { return Id.StartsWith(Prefix, ESearchCase::CaseSensitive); }
    inline FString Key(FName Recipe) { return FString(Prefix) + Recipe.ToString().ToLower(); }

    bool Knows(const UColdSteelStatusModel* Model, FName Recipe);
    int32 PickerRevision(const UColdSteelStatusModel* Model);
    bool CanLearn(const UColdSteelStatusModel* Model, const FColdSteelItem& Scroll, FString& Reason);
    bool Execute(UColdSteelStatusModel* Model, APlayerController* PC, const FString& Instance,
        const FString& GuestSlot, FString& Reason, FString& LearnedId);
    bool Use(UColdSteelStatusModel* Model, const FString& Instance, FString& Reason);
    void Notify(UColdSteelStatusModel* Model, const FString& Text);
    void NotifyUnlocked(UColdSteelStatusModel* Model, const FString& PlanId, const FString& Text);
}
