#pragma once

#include "Widgets/SLeafWidget.h"
#include "Rendering/DrawElements.h"
#include "Styling/CoreStyle.h"
#include "ColdSteelUIStyle.h"

/**
 * Cold Steel 2026-11-28 glass chrome overlay:
 * - Centered subtle fading gold top accent line
 * - Four 7px pale-gold L-brackets inset inside the 10px panel corner
 * Pure hit-test-invisible overlay; shares parent glass blur with zero extra render passes.
 */
class SColdSteelRefitChrome : public SLeafWidget
{
public:
    SLATE_BEGIN_ARGS(SColdSteelRefitChrome)
        : _AccentColor(ColdSteelUI::HUDGold)
        , _TopGlowColor(ColdSteelUI::HUDGoldLight)
        , _CornerLen(7.f)
    {}
        SLATE_ARGUMENT(FLinearColor, AccentColor)
        SLATE_ARGUMENT(FLinearColor, TopGlowColor)
        SLATE_ARGUMENT(float, CornerLen)
    SLATE_END_ARGS()

    void Construct(const FArguments& Args)
    {
        AccentColor = Args._AccentColor;
        TopGlowColor = Args._TopGlowColor;
        CornerLen = Args._CornerLen;
        SetVisibility(EVisibility::HitTestInvisible);
    }

    virtual FVector2D ComputeDesiredSize(float) const override { return FVector2D::ZeroVector; }

    virtual int32 OnPaint(const FPaintArgs&, const FGeometry& G, const FSlateRect&,
        FSlateWindowElementList& Out, int32 Layer, const FWidgetStyle& Style, bool) const override
    {
        const FVector2D Size = G.GetLocalSize();
        if (Size.X < 28.f || Size.Y < 28.f) return Layer;

        const FLinearColor Tint = Style.GetColorAndOpacityTint();
        const FSlateBrush* White = FCoreStyle::Get().GetBrush("WhiteBrush");

        // Top centered fading accent line (3-segment soft gradient approximation)
        const float LineW = FMath::Clamp(Size.X * 0.30f, 44.f, 260.f);
        const float X0 = (Size.X - LineW) * 0.5f;
        const float SegW = LineW / 5.f;
        const float Alphas[5] = { 0.16f, 0.42f, 0.64f, 0.42f, 0.16f };
        for (int32 i = 0; i < 5; ++i)
        {
            FLinearColor C = TopGlowColor * Tint;
            C.A *= Alphas[i];
            FSlateDrawElement::MakeBox(
                Out, Layer,
                G.ToPaintGeometry(FVector2D(SegW + 0.5f, 1.f), FSlateLayoutTransform(FVector2D(X0 + i * SegW, 1.f))),
                White, ESlateDrawEffect::None, C);
        }

        // Subtle 4-corner pale-gold L-brackets
        FLinearColor Bracket = AccentColor * Tint;
        Bracket.A *= 0.52f;
        const float Pad = 3.f;
        const float L = CornerLen;
        auto DrawSeg = [&](FVector2D Pos, FVector2D Dim)
        {
            FSlateDrawElement::MakeBox(
                Out, Layer + 1,
                G.ToPaintGeometry(Dim, FSlateLayoutTransform(Pos)),
                White, ESlateDrawEffect::None, Bracket);
        };
        // Top-Left
        DrawSeg({ Pad, Pad }, { L, 1.f });
        DrawSeg({ Pad, Pad }, { 1.f, L });
        // Top-Right
        DrawSeg({ Size.X - Pad - L, Pad }, { L, 1.f });
        DrawSeg({ Size.X - Pad - 1.f, Pad }, { 1.f, L });
        // Bottom-Left
        DrawSeg({ Pad, Size.Y - Pad - 1.f }, { L, 1.f });
        DrawSeg({ Pad, Size.Y - Pad - L }, { 1.f, L });
        // Bottom-Right
        DrawSeg({ Size.X - Pad - L, Size.Y - Pad - 1.f }, { L, 1.f });
        DrawSeg({ Size.X - Pad - 1.f, Size.Y - Pad - L }, { 1.f, L });

        return Layer + 1;
    }

private:
    FLinearColor AccentColor = ColdSteelUI::HUDGold;
    FLinearColor TopGlowColor = ColdSteelUI::HUDGoldLight;
    float CornerLen = 7.f;
};
