#pragma once
#include "CoreMinimal.h"
#include "../Weapons/G18Feed.h"

class FSlateWindowElementList;
struct FGeometry;

// Geometry-local measurements. All heights are relative to the actual reticle,
// including the radius of a shotgun pattern. ADS leaves the sight centre clear.
namespace ColdSteelWeaponCue
{
    enum class EBar : uint8 { None, Solar, Accelerator, Astral, Marker };
    struct FDisplay
    {
        EBar Bar=EBar::None;
        float Fraction=0.f;
        FG18CarrierView Carriers[2];
        bool Paired=false;
        bool Blast=false;
        FString Mode;
        float Age=0.f;
    };
    inline float Top(float S,float Bottom)
    {
        return FMath::Max(34.f*S,Bottom+12.f*S);
    }
    int32 Paint(const FDisplay& Shown,const FGeometry& G,FSlateWindowElementList& Out,int32 Layer,
        float Scale,float Y,FLinearColor Tint);
    void PaintCrosshair(const FGeometry& Geometry,FSlateWindowElementList& Elements,int32 Layer,
        FVector2D Extent,float Opacity,FLinearColor Tint=FLinearColor::White);
    void PaintRing(const FGeometry& Geometry,FSlateWindowElementList& Elements,int32 Layer,
        FVector2D Extent,float Scale,bool Duckbill,FLinearColor Tint);
}
