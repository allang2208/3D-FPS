#pragma once

#include "CoreMinimal.h"
#include "Styling/SlateTypes.h"
#include "ColdSteelUIStyle.h"

namespace CookingManualLayout
{
// Exact verified safe margins inside expanded 3K T_CookingManual_Paper (2048x1536 logical, rasterized at 1.5x = 3072x2304):
// Left inner hairline : X in [162..858], Right inner hairline : X in [1208..1902], Y in [153..1366]
// Symmetric 16px breathing inset inside both frames -> ContentWidth = 664 px (+30 px wider), ContentHeight = 1180 px (+60 px taller)!
constexpr float PageWidth      = 1024.f;
constexpr float PageHeight     = 1536.f;
constexpr float LeftOuterPad   = 178.f;
constexpr float LeftInnerPad   = 182.f;
constexpr float RightInnerPad  = 200.f;
constexpr float RightOuterPad  = 160.f;
constexpr float TopPad         = 170.f;
constexpr float BottomPad      = 186.f;
constexpr float ContentWidth   = PageWidth - LeftOuterPad - LeftInnerPad; // 664 px (exact match on both Left & Right pages!)

// Table of Contents interactive hit-testing grid (right page of TOC spread!)
constexpr float ContentsHeading = 152.f;
constexpr float ContentsRow     = 172.f;
constexpr int32 ContentsRows    = 5; // 5 recipes per TOC page on right folio -> scales smoothly as recipes grow!

constexpr float BodyLineHeight    = 1.34f;
constexpr float HeadingLineHeight = 1.15f;
constexpr float MetaLineHeight    = 1.24f;

// High-contrast archival iron-gall sepia ink palette (deep velvety blacks under matte lighting!)
inline const FLinearColor Ink         = FLinearColor::FromSRGBColor(FColor(18, 11, 6));          // Deep iron-gall ink
inline const FLinearColor Title       = FLinearColor::FromSRGBColor(FColor(26, 13, 6));          // Rich calligraphic heading ink
inline const FLinearColor Muted       = FLinearColor::FromSRGBColor(FColor(52, 36, 22));         // Clear dark sepia marginalia
inline const FLinearColor Rust        = FLinearColor::FromSRGBColor(FColor(142, 34, 14));        // Hearth / Heat / Missing
inline const FLinearColor Herb        = FLinearColor::FromSRGBColor(FColor(22, 86, 44));         // Fresh / Ready / Buffs
inline const FLinearColor Ochre       = FLinearColor::FromSRGBColor(FColor(112, 68, 14));        // Technique / Accent
inline const FLinearColor Rule        = FLinearColor::FromSRGBColor(FColor(124, 90, 48, 210));   // Double-hairline ink rule
inline const FLinearColor SoftRule    = FLinearColor::FromSRGBColor(FColor(138, 104, 62, 145));  // Subtle step separator
inline const FLinearColor TintSurface = FLinearColor::FromSRGBColor(FColor(110, 78, 38, 34));    // Warm tea-wash card tint

/**
 * SIL OFL 1.1 LXGW WenKai (霞鹜文楷) handwritten calligraphic composite font with
 * NotoSansSC & NotoSansSymbols/Symbols2 fallback so zero glyphs ever render as tofu boxes.
 */
FSlateFontInfo Font(float Pixels, bool bMedium = false);
} // namespace CookingManualLayout
