#pragma once
#include "CoreMinimal.h"
#include "ColdSteelUIStyle.h"
#include "Rendering/DrawElements.h"

// Shared drawing primitives from the live acquisition rail. Coordinates are physical pixels.
namespace ColdSteelToastFrame
{
    void Plate(FSlateWindowElementList& Out,int32 Layer,const FGeometry& Geo,
        FVector2D Pos,FVector2D Size,FLinearColor Accent,float Alpha);
    void Well(FSlateWindowElementList& Out,int32 Layer,const FGeometry& Geo,
        FVector2D Pos,FVector2D Size,FLinearColor Accent,float Alpha);
    void Label(FSlateWindowElementList& Out,int32 Layer,const FGeometry& Geo,
        FVector2D Pos,const FString& Text,float Width,float Px,ColdSteelUI::ETextWeight Weight,
        FLinearColor Tint,bool Center=false,bool Number=false);
}
