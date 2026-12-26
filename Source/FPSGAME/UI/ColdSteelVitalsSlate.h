#pragma once

#include "CoreMinimal.h"
#include "ColdSteelMeterPresentation.h"
#include "ColdSteelUIStyle.h"
#include "HAL/PlatformTime.h"
#include "Rendering/DrawElements.h"
#include "Styling/CoreStyle.h"
#include "Widgets/SLeafWidget.h"

enum class EColdSteelVitalsGlyphKind : uint8
{
    Health,
    Mana,
    Food,
    Water,
    Sanity,
    Stamina,
    MountStamina,
    Experience,
    GunShield,
    ThermalHeat,
    KineticLance
};

/** Compact 12px Cold Steel vector glyph for bottom-left player vitals & survival labels. */
class SColdSteelVitalsGlyph : public SLeafWidget
{
public:
    SLATE_BEGIN_ARGS(SColdSteelVitalsGlyph) : _Kind(EColdSteelVitalsGlyphKind::Health) {}
        SLATE_ARGUMENT(EColdSteelVitalsGlyphKind, Kind)
    SLATE_END_ARGS()

    void Construct(const FArguments& Args)
    {
        Kind = Args._Kind;
    }

    void SetTintColor(const FLinearColor& InColor)
    {
        if (!CustomTint.Equals(InColor, 0.002f))
        {
            CustomTint = InColor;
            bHasCustomTint = true;
            Invalidate(EInvalidateWidgetReason::Paint);
        }
    }

    void SetKind(EColdSteelVitalsGlyphKind InKind)
    {
        if (Kind != InKind)
        {
            Kind = InKind;
            Invalidate(EInvalidateWidgetReason::Paint);
        }
    }

    virtual FVector2D ComputeDesiredSize(float) const override { return FVector2D(12.f, 12.f); }

    virtual int32 OnPaint(const FPaintArgs&, const FGeometry& G, const FSlateRect&,
        FSlateWindowElementList& Out, int32 Layer, const FWidgetStyle& Style, bool) const override
    {
        const FVector2D Size = G.GetLocalSize();
        const float S = FMath::Min(float(Size.X), float(Size.Y));
        if (S < 4.f) return Layer;

        const FVector2D Origin((Size.X - S) * 0.5, (Size.Y - S) * 0.5);
        const float Scale = S / 14.f;
        const float StrokeW = FMath::Max(1.f, 1.25f * Scale);
        const FLinearColor StyleTint = Style.GetColorAndOpacityTint();

        auto DefaultColor = [&]() -> FLinearColor
        {
            switch (Kind)
            {
            case EColdSteelVitalsGlyphKind::Health:       return FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("D97B87FF")));
            case EColdSteelVitalsGlyphKind::Mana:         return FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("88B5D4FF")));
            case EColdSteelVitalsGlyphKind::Food:         return FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("CCB07DFF")));
            case EColdSteelVitalsGlyphKind::Water:        return FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("95BEB7FF")));
            case EColdSteelVitalsGlyphKind::Stamina:      return FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("C9CE73FF")));
            case EColdSteelVitalsGlyphKind::MountStamina: return FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("7DC0F2FF")));
            case EColdSteelVitalsGlyphKind::Experience:   return ColdSteelUI::HUDGoldLight;
            case EColdSteelVitalsGlyphKind::GunShield:    return FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("5CCBFF")));
            case EColdSteelVitalsGlyphKind::ThermalHeat:  return FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("FF8A42FF")));
            case EColdSteelVitalsGlyphKind::KineticLance: return FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("FF6A38FF")));
            default:                                      return FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("BAABD0FF")));
            }
        };
        const FLinearColor Col = (bHasCustomTint ? CustomTint : DefaultColor()) * StyleTint;
        const bool bShadowed = (Kind == EColdSteelVitalsGlyphKind::Stamina
            || Kind == EColdSteelVitalsGlyphKind::MountStamina
            || Kind == EColdSteelVitalsGlyphKind::GunShield
            || Kind == EColdSteelVitalsGlyphKind::ThermalHeat
            || Kind == EColdSteelVitalsGlyphKind::KineticLance);

        auto DrawPoly = [&](std::initializer_list<FVector2D> Pts, float WScale = 1.f)
        {
            TArray<FVector2D> P;
            P.Reserve(int32(Pts.size()));
            for (const FVector2D& V : Pts) P.Add(Origin + V * Scale);
            if (bShadowed)
            {
                TArray<FVector2D> ShadowPts;
                ShadowPts.Reserve(P.Num());
                const FVector2D Drop(1.f, 1.f);
                for (const FVector2D& V : P) ShadowPts.Add(V + Drop);
                FSlateDrawElement::MakeLines(Out, Layer, G.ToPaintGeometry(), ShadowPts,
                    ESlateDrawEffect::None, FLinearColor(0.f, 0.f, 0.f, 0.80f * StyleTint.A), true, StrokeW * WScale + 0.6f);
            }
            FSlateDrawElement::MakeLines(Out, Layer + (bShadowed ? 1 : 0), G.ToPaintGeometry(), P,
                ESlateDrawEffect::None, Col, true, StrokeW * WScale);
        };

        switch (Kind)
        {
        case EColdSteelVitalsGlyphKind::Health:
            // Crisp heart silhouette
            DrawPoly({{7,12.2},{3.2,8.8},{2.0,5.4},{3.5,3.2},{5.5,3.2},{7,4.8},{8.5,3.2},{10.5,3.2},{12.0,5.4},{10.8,8.8},{7,12.2}});
            break;
        case EColdSteelVitalsGlyphKind::Mana:
            // Faceted arcane diamond
            DrawPoly({{7,1.6},{11.2,7.0},{7,12.4},{2.8,7.0},{7,1.6}});
            DrawPoly({{7,3.8},{9.1,7.0},{7,10.2}}, 0.75f);
            break;
        case EColdSteelVitalsGlyphKind::Food:
            // Fork & knife silhouette
            DrawPoly({{3.8,2.2},{3.8,6.2},{5.8,6.2},{5.8,2.2}});
            DrawPoly({{4.8,6.2},{4.8,11.8}});
            DrawPoly({{9.8,11.8},{9.8,2.2},{11.4,4.2},{11.2,7.0},{9.8,7.0}});
            break;
        case EColdSteelVitalsGlyphKind::Water:
            // Clean droplet
            DrawPoly({{7,1.8},{4.2,6.2},{3.3,8.8},{4.5,11.2},{7,12.2},{9.5,11.2},{10.7,8.8},{9.8,6.2},{7,1.8}});
            DrawPoly({{5.4,9.2},{6.4,10.4}}, 0.85f);
            break;
        case EColdSteelVitalsGlyphKind::Sanity:
            // Eye with centered pupil
            DrawPoly({{1.6,7.0},{4.2,4.2},{7.0,3.5},{9.8,4.2},{12.4,7.0},{9.8,9.8},{7.0,10.5},{4.2,9.8},{1.6,7.0}});
            {
                TArray<FVector2D> Ring;
                Ring.Reserve(13);
                for (int32 I = 0; I <= 12; ++I)
                {
                    const float A = float(I) * (2.f * PI / 12.f);
                    Ring.Add(Origin + FVector2D(7.0 + 1.6 * FMath::Cos(A), 7.0 + 1.6 * FMath::Sin(A)) * Scale);
                }
                FSlateDrawElement::MakeLines(Out, Layer + 1, G.ToPaintGeometry(), Ring,
                    ESlateDrawEffect::None, Col, true, StrokeW);
            }
            break;
        case EColdSteelVitalsGlyphKind::Stamina:
            // Crisp stamina lightning bolt (plate-less, shadowed for bright skies)
            DrawPoly({{8.4,1.3},{2.6,7.8},{6.9,7.8},{5.6,12.7},{11.4,6.2},{7.1,6.2},{8.4,1.3}}, 1.05f);
            break;
        case EColdSteelVitalsGlyphKind::MountStamina:
            // Sleek twin gallop chevrons (plate-less, shadowed)
            DrawPoly({{2.4,3.4},{6.6,7.0},{2.4,10.6}}, 1.1f);
            DrawPoly({{7.2,3.4},{11.4,7.0},{7.2,10.6}}, 1.1f);
            break;
        case EColdSteelVitalsGlyphKind::Experience:
            // Crisp Cold Steel 4-point brass star
            DrawPoly({{7.0,1.4},{8.5,5.5},{12.6,7.0},{8.5,8.5},{7.0,12.6},{5.5,8.5},{1.4,7.0},{5.5,5.5},{7.0,1.4}}, 1.0f);
            break;
        case EColdSteelVitalsGlyphKind::GunShield:
            // Sleek curved holographic visor shield crest with inner crystal core
            DrawPoly({{2.0,3.6},{4.8,2.2},{7.0,1.9},{9.2,2.2},{12.0,3.6},{11.5,8.2},{9.2,11.0},{7.0,12.5},{4.8,11.0},{2.5,8.2},{2.0,3.6}}, 1.05f);
            DrawPoly({{7.0,4.2},{9.0,6.8},{7.0,9.6},{5.0,6.8},{7.0,4.2}}, 0.85f);
            break;
        case EColdSteelVitalsGlyphKind::ThermalHeat:
            // Sleek tactical twin-tongue thermal flame emblem for QBZ-191 Spiral Overheat bar
            DrawPoly({{7.0,1.4},{10.2,5.6},{11.2,8.8},{9.4,11.8},{7.0,12.6},{4.6,11.8},{2.8,8.8},{3.8,5.6},{7.0,1.4}}, 1.05f);
            DrawPoly({{7.0,5.2},{8.6,8.2},{7.0,10.6},{5.4,8.2},{7.0,5.2}}, 0.85f);
            break;
        case EColdSteelVitalsGlyphKind::KineticLance:
            // Sharp knight-lance spearhead + swept Mach shock chevron for AKM FireLance Kinetic Speedometer
            DrawPoly({{12.2,1.8},{9.2,7.2},{6.8,4.8},{12.2,1.8}}, 1.1f);
            DrawPoly({{8.0,6.0},{2.0,12.0}}, 1.15f);
            DrawPoly({{4.2,2.2},{8.2,3.4},{9.6,7.4}}, 0.85f);
            break;
        }
        return Layer + 2;
    }

private:
    EColdSteelVitalsGlyphKind Kind = EColdSteelVitalsGlyphKind::Health;
    FLinearColor CustomTint = FLinearColor::White;
    bool bHasCustomTint = false;
};

/** Sculpted gold experience strip used both inside the level badge (4px) and along the screen bottom (6px). */
class SColdSteelExpStrip : public SLeafWidget
{
public:
    SLATE_BEGIN_ARGS(SColdSteelExpStrip) : _bFullWidthBottom(false) {}
        SLATE_ARGUMENT(bool, bFullWidthBottom)
    SLATE_END_ARGS()

    void Construct(const FArguments& Args)
    {
        bFullWidthBottom = Args._bFullWidthBottom;
    }

    void SetProgress(float Ratio, bool bLevelUp = false, bool bSnap = false)
    {
        const double Now = FPlatformTime::Seconds();
        Transition.SetTarget(Ratio, Now, bSnap, bLevelUp);
        Invalidate(EInvalidateWidgetReason::Paint);
        if (Transition.IsAnimating(Now) && !Timer.IsValid())
        {
            Timer = RegisterActiveTimer(0.f, FWidgetActiveTimerDelegate::CreateSP(this, &SColdSteelExpStrip::Animate));
        }
    }

    void ResetAnimation()
    {
        Transition = FColdSteelMeterTransition{};
        Invalidate(EInvalidateWidgetReason::Paint);
    }

    virtual FVector2D ComputeDesiredSize(float) const override
    {
        return bFullWidthBottom ? FVector2D(640.f, 6.f) : FVector2D(56.f, 4.f);
    }

    virtual int32 OnPaint(const FPaintArgs&, const FGeometry& G, const FSlateRect&,
        FSlateWindowElementList& Out, int32 Layer, const FWidgetStyle& Style, bool) const override
    {
        const FVector2D Size = G.GetLocalSize();
        if (Size.X <= 1.f || Size.Y <= 1.f) return Layer;

        const double Now = FPlatformTime::Seconds();
        const float Ratio = FMath::Clamp(Transition.ValueAt(Now), 0.f, 1.f);
        const FLinearColor Tint = Style.GetColorAndOpacityTint();
        const FSlateBrush* WhiteBrush = FCoreStyle::Get().GetBrush(TEXT("WhiteBrush"));
        const float Radius = bFullWidthBottom ? 0.f : FMath::Min(2.f, float(Size.Y) * 0.5f);

        // Dark track backdrop
        const auto TrackBrush = ColdSteelUI::RoundedBrush(FLinearColor::White, Radius, FLinearColor::Transparent, 0.f);
        FSlateDrawElement::MakeBox(Out, Layer,
            G.ToPaintGeometry(Size, FSlateLayoutTransform()),
            &TrackBrush, ESlateDrawEffect::None,
            (bFullWidthBottom ? FLinearColor(0.f, 0.f, 0.f, 0.68f) : FLinearColor(1.f, 1.f, 1.f, 0.11f)) * Tint);

        // Top subtle hairline for bottom edge strip
        if (bFullWidthBottom)
        {
            FSlateDrawElement::MakeBox(Out, Layer + 1,
                G.ToPaintGeometry(FVector2D(Size.X, 1.f), FSlateLayoutTransform()),
                WhiteBrush, ESlateDrawEffect::None, FLinearColor(0.87f, 0.87f, 0.87f, 0.16f) * Tint);
        }

        // Sculpted dark-gold gradient fill + top sheen + hot leading flare
        const float FillW = float(Size.X) * Ratio;
        if (FillW > 0.5f)
        {
            TArray<FSlateGradientStop> Stops;
            Stops.Emplace(FVector2f(0.f, 0.f), FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("7B6235FF"))) * Tint);
            Stops.Emplace(FVector2f(FillW * 0.65f, 0.f), ColdSteelUI::HUDGold * Tint);
            Stops.Emplace(FVector2f(FillW, 0.f), FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("F2DFAAFF"))) * Tint);
            FSlateDrawElement::MakeGradient(Out, Layer + 2,
                G.ToPaintGeometry(FVector2D(FillW, Size.Y), FSlateLayoutTransform()),
                Stops, Orient_Vertical, ESlateDrawEffect::None, FVector4f(Radius));

            // Specular upper sheen
            const float SheenH = FMath::Max(1.f, float(Size.Y) * 0.45f);
            TArray<FSlateGradientStop> Sheen;
            Sheen.Emplace(FVector2f(0.f, 0.f), FLinearColor(1.f, 1.f, 1.f, 0.32f) * Tint);
            Sheen.Emplace(FVector2f(0.f, SheenH), FLinearColor(1.f, 1.f, 1.f, 0.02f) * Tint);
            FSlateDrawElement::MakeGradient(Out, Layer + 3,
                G.ToPaintGeometry(FVector2D(FillW, SheenH), FSlateLayoutTransform()),
                Sheen, Orient_Horizontal, ESlateDrawEffect::None, FVector4f(Radius));

            // Hot right-edge flare glow on full-width strip
            if (bFullWidthBottom && Ratio > 0.01f && Ratio < 0.996f)
            {
                const float FlareW = FMath::Min(FillW, 5.f);
                TArray<FSlateGradientStop> Flare;
                Flare.Emplace(FVector2f(0.f, 0.f), FLinearColor(1.f, 0.96f, 0.85f, 0.f));
                Flare.Emplace(FVector2f(FlareW, 0.f), FLinearColor(1.f, 0.97f, 0.88f, 0.94f) * Tint);
                FSlateDrawElement::MakeGradient(Out, Layer + 4,
                    G.ToPaintGeometry(FVector2D(FlareW, Size.Y), FSlateLayoutTransform(FVector2D(FillW - FlareW, 0.f))),
                    Flare, Orient_Vertical, ESlateDrawEffect::None, FVector4f(0.f));
            }
        }

        // 10% subtle dividers on bottom full-width EXP bar
        if (bFullWidthBottom && Size.X >= 120.f)
        {
            const FLinearColor DivCol = FLinearColor(0.f, 0.f, 0.f, 0.46f) * Tint;
            for (int32 I = 1; I < 10; ++I)
            {
                const float X = float(Size.X) * (float(I) * 0.1f);
                FSlateDrawElement::MakeBox(Out, Layer + 5,
                    G.ToPaintGeometry(FVector2D(1.f, Size.Y), FSlateLayoutTransform(FVector2D(X, 0.f))),
                    WhiteBrush, ESlateDrawEffect::None, DivCol);
            }
        }
        return Layer + 6;
    }

private:
    bool bFullWidthBottom = false;
    FColdSteelMeterTransition Transition;
    TWeakPtr<FActiveTimerHandle> Timer;

    EActiveTimerReturnType Animate(double, float)
    {
        Invalidate(EInvalidateWidgetReason::Paint);
        if (Transition.IsAnimating(FPlatformTime::Seconds())) return EActiveTimerReturnType::Continue;
        Timer.Reset();
        return EActiveTimerReturnType::Stop;
    }
};

/** Lightweight HitTestInvisible Cold Steel top gold hairline + 4 subtle corner ticks (2026-11-28 chrome). */
class SColdSteelStatusChrome : public SLeafWidget
{
public:
    SLATE_BEGIN_ARGS(SColdSteelStatusChrome)
        : _CornerLength(7.f)
        , _bDrawBottomCorners(true)
        , _AccentColor(ColdSteelUI::HUDGold)
    {}
        SLATE_ARGUMENT(float, CornerLength)
        SLATE_ARGUMENT(bool, bDrawBottomCorners)
        SLATE_ARGUMENT(FLinearColor, AccentColor)
    SLATE_END_ARGS()

    void Construct(const FArguments& Args)
    {
        SetVisibility(EVisibility::HitTestInvisible);
        CornerLength = Args._CornerLength;
        bDrawBottomCorners = Args._bDrawBottomCorners;
        AccentColor = Args._AccentColor;
    }

    void SetAccentColor(const FLinearColor& InColor)
    {
        if (!AccentColor.Equals(InColor, 0.004f))
        {
            AccentColor = InColor;
            Invalidate(EInvalidateWidgetReason::Paint);
        }
    }

    virtual FVector2D ComputeDesiredSize(float) const override { return FVector2D::ZeroVector; }

    virtual int32 OnPaint(const FPaintArgs&, const FGeometry& G, const FSlateRect&,
        FSlateWindowElementList& Out, int32 Layer, const FWidgetStyle& Style, bool) const override
    {
        const FVector2D Sz = G.GetLocalSize();
        const float W = float(Sz.X), H = float(Sz.Y);
        if (W < 24.f || H < 20.f) return Layer;

        const float TintA = Style.GetColorAndOpacityTint().A;
        const FLinearColor Rim = AccentColor.CopyWithNewOpacity(0.78f * TintA);
        const FLinearColor LineMid = AccentColor.CopyWithNewOpacity(0.58f * TintA);
        const FLinearColor LineEdge = AccentColor.CopyWithNewOpacity(0.f);

        // Top-center fading micro hairline
        const float LineX = W * 0.15f;
        const float LineW = W * 0.70f;
        if (LineW > 12.f)
        {
            TArray<FSlateGradientStop> Stops;
            Stops.Emplace(FVector2f(0.f, 0.f), LineEdge);
            Stops.Emplace(FVector2f(LineW * 0.5f, 0.f), LineMid);
            Stops.Emplace(FVector2f(LineW, 0.f), LineEdge);
            FSlateDrawElement::MakeGradient(Out, Layer,
                G.ToPaintGeometry(FVector2D(LineW, 1.f), FSlateLayoutTransform(FVector2D(LineX, 0.5f))),
                Stops, Orient_Vertical, ESlateDrawEffect::None, FVector4f(0.f));
        }

        const float L = FMath::Min(CornerLength, FMath::Min(W, H) * 0.25f);
        const float O = 0.75f;
        const float Stroke = 1.4f;
        // Top-Left & Top-Right
        FSlateDrawElement::MakeLines(Out, Layer + 1, G.ToPaintGeometry(),
            { FVector2D(O, O + L), FVector2D(O, O), FVector2D(O + L, O) },
            ESlateDrawEffect::None, Rim, true, Stroke);
        FSlateDrawElement::MakeLines(Out, Layer + 1, G.ToPaintGeometry(),
            { FVector2D(W - O - L, O), FVector2D(W - O, O), FVector2D(W - O, O + L) },
            ESlateDrawEffect::None, Rim, true, Stroke);
        if (bDrawBottomCorners)
        {
            FSlateDrawElement::MakeLines(Out, Layer + 1, G.ToPaintGeometry(),
                { FVector2D(O, H - O - L), FVector2D(O, H - O), FVector2D(O + L, H - O) },
                ESlateDrawEffect::None, Rim, true, Stroke);
            FSlateDrawElement::MakeLines(Out, Layer + 1, G.ToPaintGeometry(),
                { FVector2D(W - O - L, H - O), FVector2D(W - O, H - O), FVector2D(W - O, H - O - L) },
                ESlateDrawEffect::None, Rim, true, Stroke);
        }
        return Layer + 2;
    }

private:
    float CornerLength = 7.f;
    bool bDrawBottomCorners = true;
    FLinearColor AccentColor = ColdSteelUI::HUDGold;
};

/** Crisp 6px rotated Cold Steel brass diamond pip for section headers. */
class SColdSteelDiamondPip : public SLeafWidget
{
public:
    SLATE_BEGIN_ARGS(SColdSteelDiamondPip) : _Color(ColdSteelUI::HUDGold) {}
        SLATE_ARGUMENT(FLinearColor, Color)
    SLATE_END_ARGS()

    void Construct(const FArguments& Args)
    {
        SetVisibility(EVisibility::HitTestInvisible);
        Color = Args._Color;
    }

    virtual FVector2D ComputeDesiredSize(float) const override { return FVector2D(8.f, 8.f); }

    virtual int32 OnPaint(const FPaintArgs&, const FGeometry& G, const FSlateRect&,
        FSlateWindowElementList& Out, int32 Layer, const FWidgetStyle& Style, bool) const override
    {
        const FVector2D Sz = G.GetLocalSize();
        const float Cx = float(Sz.X) * 0.5f, Cy = float(Sz.Y) * 0.5f;
        const float R = FMath::Max(2.2f, FMath::Min(Cx, Cy) * 0.78f);
        const FLinearColor Col = Color * Style.GetColorAndOpacityTint();
        FSlateDrawElement::MakeLines(Out, Layer, G.ToPaintGeometry(),
            { FVector2D(Cx, Cy - R), FVector2D(Cx + R, Cy), FVector2D(Cx, Cy + R),
              FVector2D(Cx - R, Cy), FVector2D(Cx, Cy - R) },
            ESlateDrawEffect::None, Col, true, 1.4f);
        const float Inner = R * 0.45f;
        FSlateDrawElement::MakeLines(Out, Layer + 1, G.ToPaintGeometry(),
            { FVector2D(Cx - Inner, Cy), FVector2D(Cx + Inner, Cy) },
            ESlateDrawEffect::None, ColdSteelUI::HUDGoldLight * Style.GetColorAndOpacityTint(), true, 1.2f);
        return Layer + 2;
    }

private:
    FLinearColor Color = ColdSteelUI::HUDGold;
};
