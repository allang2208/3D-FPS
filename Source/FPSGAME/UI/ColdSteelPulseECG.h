#pragma once
#include "CoreMinimal.h"
class FSlateWindowElementList;
struct FGeometry;
struct FPulseDisplay;
class UMaterialInstanceDynamic;

namespace ColdSteelPulseECG
{
    int32 Paint(const FPulseDisplay& D,UMaterialInstanceDynamic* Monitor,UMaterialInstanceDynamic* Meter,const FGeometry& G,FSlateWindowElementList& Out,
        int32 Layer,float S,float& NextY,FLinearColor Tint);
}
