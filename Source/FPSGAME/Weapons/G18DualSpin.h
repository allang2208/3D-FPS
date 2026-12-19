#pragma once
#include "G18WeaponAssets.h"

// Only the striking G18 uses the 1911 R3 recovery. Its peer keeps the
// independent withdrawal, even when both slots contain the same model.
namespace G18DualSpin
{
    inline bool IsStrike(int32 Side,const FString& Clip)
    {
        return Clip.StartsWith(TEXT("quickcombat")) && (Clip.Contains(TEXT("_left"))==(Side==1));
    }

    inline FString ActionPath(int32 Side,const FString& Clip,bool Pair)
    {
        if(!Pair || !IsStrike(Side,Clip))return G18WeaponAssets::DualAnimationPath(Side,Clip);
        return FString::Printf(TEXT("/Game/Weapons/G18/DualSpinR3_20261218/%s/Animations/A_%s_%s"),
            Side?TEXT("l"):TEXT("r"),*G18WeaponAssets::DualStem(Side),*Clip);
    }
}
