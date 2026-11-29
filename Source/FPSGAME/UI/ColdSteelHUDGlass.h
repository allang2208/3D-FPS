#pragma once

#include "ColdSteelUIStyle.h"
#include "HAL/IConsoleManager.h"

namespace ColdSteelHUDGlass
{
    // Compact/narrow HUD pills drop backbuffer blur by default and use a slightly richer
    // translucent charcoal so legibility matches blurred major cards at zero GPU resolve cost.
    inline const FLinearColor CompactGlassTint = FLinearColor::FromSRGBColor(FColor(18, 20, 26, 214));

    // Console variable `fps.HUD.GlassBlur` (registered in ColdSteelUIStyle.cpp):
    //   0 = off (0 GPU resolves, all HUD cards use CompactGlassTint)
    //   1 = balanced default (5 major cards blurred with 2x-downsampled 5-tap kernel; 8 compact widgets unblurred)
    //   2 = full (all main HUD cards blurred with 2x-downsampled 5-tap kernel)
    inline int32 BlurMode()
    {
        static IConsoleVariable* Var = nullptr;
        if (!Var) Var = IConsoleManager::Get().FindConsoleVariable(TEXT("fps.HUD.GlassBlur"));
        return Var ? FMath::Clamp(Var->GetInt(), 0, 2) : 1;
    }

    inline float BlurStrength(bool bCompact)
    {
        const int32 Mode = BlurMode();
        if (Mode <= 0) return 0.f;
        if (bCompact) return Mode >= 2 ? 4.5f : 0.f;
        return 5.5f;
    }

    // UE SBackgroundBlur enables 2x downsample when BlurRadius > 9 (10 -> 1/4 pixels, 5-tap Gaussian).
    inline int32 BlurRadius(bool /*bCompact*/)
    {
        return 10;
    }

    inline FLinearColor SurfaceTint(bool bCompact)
    {
        return BlurStrength(bCompact) > 0.f ? ColdSteelUI::HUDGlassTint : CompactGlassTint;
    }
}
