#pragma once
#include "CoreMinimal.h"
#include "PistolFamilyR3.h"

// Single-rig actions only. The paired spin/yield clips keep their own routing.
namespace PistolFamilyMelee
{
    inline constexpr int32 Count=3;

    inline FString ClipPath(FName Definition,bool Left,int32 Take,bool Hit,bool Empty)
    {
        const FString Name=FString::Printf(TEXT("A_%s_melee_%s_%02d%s"),
            PistolFamilyR3::Stem(Definition),Hit?TEXT("hit"):TEXT("miss"),Take,Empty?TEXT("_empty"):TEXT(""));
        return FString::Printf(TEXT("/Game/Weapons/PistolFamily/R3/Melee_20261219/%s/%s/Animations/%s.%s"),
            PistolFamilyR3::Key(Definition),Left?TEXT("Left"):TEXT("Single"),*Name,*Name);
    }

    inline FString LeftKey(int32 Take,bool Hit,bool Empty)
    {
        // The prefix is consumed by IsQuickCombatClip for both sides of a contact cut.
        return FString::Printf(TEXT("quickcombat_lone_%s_%02d%s"),
            Hit?TEXT("hit"):TEXT("miss"),Take,Empty?TEXT("_empty"):TEXT(""));
    }
}
