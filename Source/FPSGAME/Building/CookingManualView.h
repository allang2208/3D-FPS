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

class SWidget;

// Physical positions are independent of printed folio numbers. Each insert may
// carry links on either leaf, in the same 2048 x 1536 coordinates used by Slate.
struct FPrintedSpread
{
    struct FLink { FBox2f Bounds; int32 Destination; };
    TArray<FLink> Links;
    int32 FirstFolio = 0; // zero marks an unnumbered divider
    FSoftObjectPath DetailArt; // large print, requested only around the current spread
};


struct FPrintedManual
{
    FString Title;
    FSoftObjectPath OpenBinding; // Optional case only. Leaves and interactive ribbons keep their shared geometry.
    TArray<FPrintedSpread> Spreads;
    int32 TotalFolios = 0;
    TArray<FSoftObjectPath> Artwork;
    TFunction<TSharedRef<SWidget>(int32)> MakeSpread;
};

struct FCookingManualView
{
    TSharedPtr<const FPrintedManual> PrintedBook;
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
        return PrintedBook == Other.PrintedBook
            && bContents == Other.bContents
            && Spread == Other.Spread
            && FirstFolio == Other.FirstFolio
            && TotalFolios == Other.TotalFolios
            && bIncludeWarehouse == Other.bIncludeWarehouse
            && PantrySignature == Other.PantrySignature
            && (bContents ? (Chapters == Other.Chapters) : (Recipe.Id == Other.Recipe.Id && StatusTag == Other.StatusTag && bUnlocked == Other.bUnlocked && bCanCook == Other.bCanCook));
    }
};
