#pragma once

#include "CoreMinimal.h"
#include "../Building/CookingTabletopTypes.h"

struct FColdSteelProfile;
class UColdSteelStatusModel;

namespace ChefApprenticeship
{
    enum class EStage : uint8
    {
        NotStarted   = 0, // 未拜师学艺
        ActiveBoth   = 1, // 已习得厨艺并领料，待完成爆炒 + 炖煮
        StirFryDone  = 2, // 已完成爆炒，待完成炖煮
        SimmerDone   = 3, // 已完成炖煮，待完成爆炒
        ReadyToClaim = 4, // 两道均已完成，回主厨处交差领取《主厨手记》
        Complete     = 5  // 已领取《主厨手记》，厨艺入门修炼完成
    };

    inline constexpr TCHAR TaskId[]        = TEXT("village.chef.apprenticeship");
    inline constexpr TCHAR StirFryRecipe[] = TEXT("cook_tomato_scrambled_eggs");
    inline constexpr TCHAR SimmerRecipe[]  = TEXT("cook_vegetable_meat_soup");
    inline constexpr TCHAR ManualItemId[]  = TEXT("cooking_manual");
    constexpr int32 MaxFreeRefills = 3;

    EStage Stage(const FColdSteelProfile& Profile);
    bool HasLearnedCookingSkill(const FColdSteelProfile& Profile);
    bool HasCompletedStirFry(EStage Value);
    bool HasCompletedSimmer(EStage Value);
    bool IsActiveQuest(EStage Value);
    int32 CompletedDishCount(EStage Value);
    int32 RemainingRefills(const FColdSteelProfile& Profile);
    bool NeedsRestock(const UColdSteelStatusModel* Model);
    bool CanInteractAction(const UColdSteelStatusModel* Model);

    bool Reset(FColdSteelProfile& Profile);
    void NormalizeImportedProfile(FColdSteelProfile& Profile);

    /** Called atomically on pending profile inside UColdSteelCookingSystem::ExecuteAuthoritativeCook before CommitState. */
    void RecordDishCooked(FColdSteelProfile& Profile, ECookingMethod Method, FName RecipeId);

    /** Server-authoritative accept (learn skill + grant starter pack), missing-ingredient restock, or manual reward claim. */
    bool Accept(UColdSteelStatusModel* Model, const FString& HostSlot, FString& Message);
}
