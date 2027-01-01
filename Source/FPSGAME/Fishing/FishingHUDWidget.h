#pragma once

#include "CoreMinimal.h"
#include "Widgets/SLeafWidget.h"
#include "Styling/SlateBrush.h"
#include "UObject/StrongObjectPtr.h"
#include "FishingTypes.h"

class UTexture2D;

/**
 * ColdSteel minimalist diegetic fishing HUD overlay (`SLeafWidget`, 100% HitTestInvisible).
 *
 * Mounted inside a 1:1 physical-pixel `SDPIScaler (1 / ViewportScale)` host (matching
 * `UColdSteelPhysicalScaleHost` & `ColdSteelInteractCard20261128`):
 *  - Strictly conforms to ColdSteel Design System typography tiers: `24 / 20 / 16 / 14 / 12 px`
 *    converted cleanly via `Points = Pixels * 0.75f` (ZERO off-table sizes, ZERO double-DPI scaling).
 *  - Uses official ColdSteel neutral glass tokens (`HUDGlassTint`, `HUDGlassBorder`, `HUDGold`,
 *    `HUDGoldLight`, `TextPrimary/Secondary/Tertiary`, `Success`, `Warning`, `Danger`), rounded
 *    `8px` frosted cards with top gold/neutral hairline & `6px` corner ticks, `20px` keycap badges,
 *    and sculpted beveled progress bars matching `ColdSteelHUDTargetBar`.
 *  - Positioned strictly clear of bottom Hotbar + Stamina (`Bottom 104px`), Bottom-Right Ammo Card,
 *    Right Nav Rail (`Right 76px`), and Top Compass (`Top 108px`).
 */
class FPSGAME_API SFishingHUDWidget : public SLeafWidget
{
public:
    SLATE_BEGIN_ARGS(SFishingHUDWidget) {}
    SLATE_END_ARGS()

    void Construct(const FArguments& InArgs);

    /** Push fresh 60fps HUD snapshot from UFishingComponent. */
    void UpdateState(const FFishingHUDState& InState, float InPulseTimeSec);

    virtual FVector2D ComputeDesiredSize(float LayoutScaleMultiplier) const override { return FVector2D(1920.f, 1080.f); }
    virtual int32 OnPaint(const FPaintArgs& Args, const FGeometry& AllottedGeometry, const FSlateRect& MyCullingRect,
        FSlateWindowElementList& OutDrawElements, int32 LayerId, const FWidgetStyle& InWidgetStyle, bool bParentEnabled) const override;

private:
    void EnsureCatchIconLoaded(const FString& IconRelPath);

    static void DrawArc(FSlateWindowElementList& Out, int32 Layer, const FGeometry& Geo,
        const FVector2D& Center, float Radius, float StartDeg, float EndDeg, int32 Segs,
        const FLinearColor& Color, float Thickness);

    static void DrawColdSteelCard(FSlateWindowElementList& Out, int32 Layer, const FGeometry& Geo,
        const FVector2D& Pos, const FVector2D& Size, const FLinearColor& AccentColor,
        float Alpha = 1.f, bool bCornerTicks = true, float Radius = 8.f);

    static void DrawSculptedBar(FSlateWindowElementList& Out, int32 Layer, const FGeometry& Geo,
        const FVector2D& Pos, const FVector2D& Size, float Ratio01,
        const FLinearColor& FillDeep, const FLinearColor& FillLight, float Alpha = 1.f);

    static float DrawKeycapHint(FSlateWindowElementList& Out, int32 Layer, const FGeometry& Geo,
        const FVector2D& TopLeft, const FString& KeyText, const FString& LabelText,
        const FLinearColor& LabelColor, float Alpha = 1.f);

    static void DrawTextWithShadow(FSlateWindowElementList& Out, int32 Layer, const FGeometry& Geo,
        const FVector2D& Pos, const FString& Text, const FSlateFontInfo& Font, const FLinearColor& Color,
        bool bCenterX = false, bool bCenterY = false);

    static void DrawChevronArrow(FSlateWindowElementList& Out, int32 Layer, const FGeometry& Geo,
        const FVector2D& Center, float DirSign, float Size, const FLinearColor& Color, float Thickness);

    static void DrawDirectionalChevron(FSlateWindowElementList& Out, int32 Layer, const FGeometry& Geo,
        const FVector2D& Center, float AngleDeg, float Size, const FLinearColor& Color, float Thickness);

    /** Vector-drawn ColdSteel ergonomic mouse icon (0=Animated LMB Click Pulse, 1=Animated LMB Hold Solid). */
    static void DrawMouseLMBPrompt(FSlateWindowElementList& Out, int32 Layer, const FGeometry& Geo,
        const FVector2D& Center, bool bHoldMode, bool bActiveHeld, float AnimTimeSec,
        const FLinearColor& AccentColor, float Alpha = 1.f);

    FFishingHUDState State;
    float PulseTimeSec = 0.f;

    FString CachedIconKey;
    TStrongObjectPtr<UTexture2D> CachedIconTex;
    FSlateBrush CachedIconBrush;
};
