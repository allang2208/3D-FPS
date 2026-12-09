#pragma once

#include "CoreMinimal.h"
#include "CookingSystem.h"

struct FCookingManualContentsEntry
{
    FName RecipeId;
    FString Title;
    FString MethodLabel;
    FString Meta;
    FString DishOutput;
    FString StatusTag;
    int32 RequiredChefLevel = 1;
    bool bUnlocked = true;
    bool bCanCook = false;
    int32 FirstFolio = 1;
    int32 TargetSpread = 0;

    bool operator==(const FCookingManualContentsEntry& Other) const
    {
        return RecipeId == Other.RecipeId
            && Title == Other.Title
            && StatusTag == Other.StatusTag
            && bUnlocked == Other.bUnlocked
            && bCanCook == Other.bCanCook
            && FirstFolio == Other.FirstFolio
            && TargetSpread == Other.TargetSpread;
    }
};

struct FCookingManualView
{
    FCookingRecipe Recipe;
    TArray<FCookingManualContentsEntry> Chapters;
    int32 Spread = 0;
    int32 FirstFolio = 1;
    int32 TotalFolios = 2;
    bool bContents = false;
    bool bUnlocked = true;
    bool bCanCook = false;
    bool bIncludeWarehouse = true;
    uint32 PantrySignature = 0;
    FString StatusTag;

    bool SamePage(const FCookingManualView& Other) const
    {
        return bContents == Other.bContents
            && Spread == Other.Spread
            && FirstFolio == Other.FirstFolio
            && TotalFolios == Other.TotalFolios
            && bIncludeWarehouse == Other.bIncludeWarehouse
            && PantrySignature == Other.PantrySignature
            && (bContents ? (Chapters == Other.Chapters) : (Recipe.Id == Other.Recipe.Id && StatusTag == Other.StatusTag && bUnlocked == Other.bUnlocked && bCanCook == Other.bCanCook));
    }
};
