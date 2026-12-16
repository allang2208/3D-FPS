#pragma once

#include "CoreMinimal.h"
#include "Layout/Geometry.h"
#include "Rendering/DrawElements.h"

namespace DesignFolio
{
    // Draw once when a physical leaf is printed, never in the viewport's animation tick.
    void DrawSeal(FSlateWindowElementList& Out, int32 Layer, const FGeometry& G,
        int32 Chapter, float X, float Y, float Radius, bool bWatermark = false);
}
