#pragma once
#include "CoreMinimal.h"

class UColdSteelStatusModel;
class APlayerController;
struct FColdSteelItem;
class FJsonObject;

namespace EquipmentPlans
{
    inline constexpr TCHAR Prefix[]=TEXT("craft_plan_");
    inline constexpr TCHAR Steel[]=TEXT("craft_plan_forge_forged_steel_greatsword");
    inline constexpr TCHAR Crystal[]=TEXT("craft_plan_forge_frost_crystal_sword");
    inline constexpr TCHAR ScrollIcon[]=TEXT("Icons/equipment_craft_plan.png");
    inline constexpr TCHAR Dye[]=TEXT("/Game/Items/MagicScroll/Woven/MI_CraftIvory.MI_CraftIvory");
    inline constexpr TCHAR MineReceipt[]=TEXT("MineCavern.R12.FirstClear.CrystalPlan.v1");
    inline constexpr TCHAR Locked[]=TEXT("尚未学习该装备的制作图纸");
    inline constexpr TCHAR NoneKnown[]=TEXT("暂无已学配方，请先使用制作图纸");
    inline bool IsPlan(const FString& Id){return Id.StartsWith(Prefix,ESearchCase::CaseSensitive);}
    bool IsDeferred(const FJsonObject& Row);
    inline FString Key(FName Recipe){return FString(Prefix)+Recipe.ToString().ToLower();}
    bool Knows(const UColdSteelStatusModel* Model,FName Recipe);
    // UI cache key only. Toggling temporary access does not change the saved list size.
    int32 PickerRevision(const UColdSteelStatusModel* Model);
    bool WorkbenchVisible(const UColdSteelStatusModel* Model,FName Recipe,const FString& Output);
    bool CanLearn(const UColdSteelStatusModel* Model,const FColdSteelItem& Scroll,FString& Reason);
    bool Use(UColdSteelStatusModel* Model,const FString& Instance,FString& Reason);
    void Claim(APlayerController* PC,UColdSteelStatusModel* Model);
    bool Execute(UColdSteelStatusModel* Model,APlayerController* PC,const FString& Instance,
        bool Chest,const FString& GuestSlot,FString& Reason,FString& LearnedId);
    void Notify(UColdSteelStatusModel* Model,const FString& Text);
    void NotifyUnlocked(UColdSteelStatusModel* Model,const FString& PlanId,const FString& Text);
}
