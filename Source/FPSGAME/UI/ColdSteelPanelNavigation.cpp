#include "ColdSteelHUDWidget.h"
#include "ColdSteelAmmoReadout.h"
#include "../Skills/ColdSteelSkillTree.h"
#include "../WorldGeneration/NewPlayerTutorialSubsystem.h"
#include "ColdSteelStatusModel.h"
#include "ColdSteelUIStyle.h"
#include "ColdSteelHUDGlass.h"
#include "Blueprint/WidgetBlueprintLibrary.h"
#include "Blueprint/WidgetTree.h"
#include "Components/Button.h"
#include "Components/ButtonSlot.h"
#include "Components/CanvasPanel.h"
#include "Components/CanvasPanelSlot.h"
#include "Components/NativeWidgetHost.h"
#include "Components/SizeBox.h"
#include "Components/VerticalBox.h"
#include "Components/VerticalBoxSlot.h"
#include "Engine/GameInstance.h"
#include "GameFramework/PlayerController.h"
#include "HAL/PlatformTime.h"
#include "Rendering/DrawElements.h"
#include "Widgets/Layout/SBackgroundBlur.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/SCompoundWidget.h"
#include "Widgets/SLeafWidget.h"
#include "Widgets/SOverlay.h"
#include "Widgets/Text/STextBlock.h"

namespace
{
constexpr float BaseCardWidth = 64.f;
constexpr float BaseCardHeight = 108.f;
constexpr float BaseCardGap = 8.f;
constexpr float HoverGlidePx = 6.f;

struct FNavCardDef
{
    const TCHAR* ZhTop;
    const TCHAR* ZhBot;
    const TCHAR* EnPrefix;
    const TCHAR* EnKey;
    const TCHAR* EnSuffix;
};

static constexpr FNavCardDef NavCards[] = {
    { TEXT("状"), TEXT("态"), TEXT(""),   TEXT("P"), TEXT("ROFILE") },
    { TEXT("背"), TEXT("包"), TEXT(""),   TEXT("I"), TEXT("TEMS")   },
    { TEXT("技"), TEXT("能"), TEXT(""),   TEXT("T"), TEXT("ALENT")  },
    { TEXT("图"), TEXT("鉴"), TEXT("I"),  TEXT("N"), TEXT("DEX")    },
    { TEXT("任"), TEXT("务"), TEXT(""),   TEXT("Q"), TEXT("UEST")   },
    { TEXT("马"), TEXT("匹"), TEXT("MO"), TEXT("U"), TEXT("NT")     }
};

void DrawBrassDiamond(FSlateWindowElementList& Out, int32 Layer, const FGeometry& G,
    float Cx, float Cy, float Radius, const FLinearColor& Color, float Stroke)
{
    const FVector2D Top(Cx, Cy - Radius);
    const FVector2D Right(Cx + Radius, Cy);
    const FVector2D Bottom(Cx, Cy + Radius);
    const FVector2D Left(Cx - Radius, Cy);
    FSlateDrawElement::MakeLines(Out, Layer, G.ToPaintGeometry(),
        { Top, Right, Bottom, Left, Top }, ESlateDrawEffect::None, Color, true, Stroke);
    if (Radius > 1.2f)
    {
        const float Inner = Radius * 0.45f;
        FSlateDrawElement::MakeLines(Out, Layer, G.ToPaintGeometry(),
            { FVector2D(Cx - Inner, Cy), FVector2D(Cx + Inner, Cy) }, ESlateDrawEffect::None, Color, true, Stroke);
        FSlateDrawElement::MakeLines(Out, Layer, G.ToPaintGeometry(),
            { FVector2D(Cx, Cy - Inner), FVector2D(Cx, Cy + Inner) }, ESlateDrawEffect::None, Color, true, Stroke);
    }
}

/**
 * Real layout-participating divider slot placed between upright Chinese and lower English so the
 * hairline never collides with font glyphs at any DPI or FitRatio.
 */
class SColdSteelNavDivider final : public SLeafWidget
{
public:
    SLATE_BEGIN_ARGS(SColdSteelNavDivider) {}
    SLATE_END_ARGS()

    void Construct(const FArguments&) { SetVisibility(EVisibility::HitTestInvisible); }

    float PixelUnit = 1.f;
    float CardSizeRatio = 1.f;
    float Accent = 0.f;

    virtual FVector2D ComputeDesiredSize(float) const override
    {
        const float U = PixelUnit * CardSizeRatio;
        return FVector2D(16.f * U, 9.f * U);
    }

    virtual int32 OnPaint(const FPaintArgs&, const FGeometry& G, const FSlateRect&,
        FSlateWindowElementList& Out, int32 Layer, const FWidgetStyle& Style, bool) const override
    {
        const FVector2D Sz = G.GetLocalSize();
        const float W = float(Sz.X);
        const float H = float(Sz.Y);
        if (W <= 12.f || H <= 2.f) return Layer;

        const float U = PixelUnit * CardSizeRatio;
        const float TintA = Style.GetColorAndOpacityTint().A;
        const float Inset = FMath::Lerp(10.f, 6.f, Accent) * U;
        const float DivW = W - Inset * 2.f;
        const float MidY = H * 0.5f;
        if (DivW > 8.f)
        {
            const FLinearColor GoldHot = FLinearColor::FromSRGBColor(FColor(255, 232, 163, 255));
            const FLinearColor LineCol = FMath::Lerp(ColdSteelUI::HUDGold, GoldHot, Accent)
                .CopyWithNewOpacity((0.46f + 0.38f * Accent) * TintA);
            TArray<FSlateGradientStop> Stops;
            Stops.Emplace(FVector2f(0.f, 0.f), FLinearColor(LineCol.R, LineCol.G, LineCol.B, 0.f));
            Stops.Emplace(FVector2f(DivW * 0.5f, 0.f), LineCol);
            Stops.Emplace(FVector2f(DivW, 0.f), FLinearColor(LineCol.R, LineCol.G, LineCol.B, 0.f));
            FSlateDrawElement::MakeGradient(Out, Layer,
                G.ToPaintGeometry(FVector2D(DivW, FMath::Max(1.f, 1.f * U)),
                    FSlateLayoutTransform(FVector2D(Inset, MidY - 0.5f * U))),
                Stops, Orient_Vertical, ESlateDrawEffect::None, FVector4f(0.f));

            const FLinearColor PipCol = FMath::Lerp(ColdSteelUI::HUDGold, GoldHot, Accent)
                .CopyWithNewOpacity((0.68f + 0.30f * Accent) * TintA);
            DrawBrassDiamond(Out, Layer + 1, G, W * 0.5f, MidY, 2.0f * U, PipCol, FMath::Max(1.f, 1.1f * U));
            return Layer + 1;
        }
        return Layer;
    }
};

/**
 * Pure vector surface layer rendered INSIDE SBackgroundBlur (below card text) so the 3D scene
 * is blurred cleanly while glass tint, 1px outline, 4 brass corners, and top diamond crest stay crisp.
 */
class SColdSteelNavCardSurface final : public SLeafWidget
{
public:
    SLATE_BEGIN_ARGS(SColdSteelNavCardSurface) {}
    SLATE_END_ARGS()

    void Construct(const FArguments&) { SetVisibility(EVisibility::HitTestInvisible); }

    float PixelUnit = 1.f;
    float CardSizeRatio = 1.f;
    float HoverT = 0.f;
    bool bActive = false;
    bool bNotify = false;
    bool bHasBadge = false;
    bool bNotifyDot = false;

    virtual FVector2D ComputeDesiredSize(float) const override { return FVector2D::ZeroVector; }

    virtual int32 OnPaint(const FPaintArgs&, const FGeometry& G, const FSlateRect&,
        FSlateWindowElementList& Out, int32 Layer, const FWidgetStyle& Style, bool) const override
    {
        const FVector2D Sz = G.GetLocalSize();
        const float W = float(Sz.X);
        const float H = float(Sz.Y);
        if (W <= 4.f || H <= 4.f) return Layer;

        const float U = PixelUnit * CardSizeRatio;
        const float TintA = Style.GetColorAndOpacityTint().A;
        const float Pulse = bNotify ? (0.5f + 0.5f * FMath::Sin(float(FPlatformTime::Seconds() * 5.2))) : 0.f;
        const float AccentT = FMath::Max(HoverT, bActive ? 1.f : 0.f);
        const float BarAccent = FMath::Max(AccentT, bNotify ? 0.85f : 0.f);
        const FLinearColor GoldHot = FLinearColor::FromSRGBColor(FColor(255, 232, 163, 255));

        // 1. Cold Steel frosted glass tint + crisp 1px rounded outline.
        const FLinearColor BaseFill = bNotify
            ? FLinearColor::FromSRGBColor(FColor(42, 35, 24, 224))
            : ColdSteelHUDGlass::SurfaceTint(true);
        const FLinearColor HoverFill = FLinearColor::FromSRGBColor(FColor(34, 38, 45, 238));
        const FLinearColor FillCol = FMath::Lerp(BaseFill, HoverFill, AccentT);

        const FLinearColor BaseEdge = bNotify
            ? FLinearColor(ColdSteelUI::HUDGoldLight.R, ColdSteelUI::HUDGoldLight.G, ColdSteelUI::HUDGoldLight.B, 0.50f + 0.34f * Pulse)
            : FLinearColor::FromSRGBColor(FColor(222, 222, 222, 48));
        const FLinearColor HoverEdge = FLinearColor(ColdSteelUI::HUDGold.R, ColdSteelUI::HUDGold.G, ColdSteelUI::HUDGold.B, 0.88f);
        const FLinearColor EdgeCol = FMath::Lerp(BaseEdge, HoverEdge, AccentT);

        const float Radius = 6.f * U;
        const FSlateBrush CardBrush = ColdSteelUI::RoundedBrush(FLinearColor::White, Radius,
            EdgeCol.CopyWithNewOpacity(EdgeCol.A * TintA), (bNotify || AccentT > 0.2f ? 1.25f : 1.f) * U);
        FSlateDrawElement::MakeBox(Out, Layer, G.ToPaintGeometry(), &CardBrush, ESlateDrawEffect::None,
            FillCol.CopyWithNewOpacity(FillCol.A * TintA));

        // 2. Subtle vertical glass depth gradient + lower warm brass key-zone sheen.
        {
            TArray<FSlateGradientStop> DepthStops;
            DepthStops.Emplace(FVector2f(0.f, 0.f), FLinearColor(1.f, 1.f, 1.f, (0.035f + 0.025f * AccentT) * TintA));
            DepthStops.Emplace(FVector2f(0.f, H * 0.65f), FLinearColor(0.f, 0.f, 0.f, 0.02f * TintA));
            DepthStops.Emplace(FVector2f(0.f, H), FLinearColor(
                ColdSteelUI::HUDGold.R, ColdSteelUI::HUDGold.G, ColdSteelUI::HUDGold.B,
                (0.055f + 0.085f * BarAccent) * TintA));
            FSlateDrawElement::MakeGradient(Out, Layer + 1,
                G.ToPaintGeometry(FVector2D(FMath::Max(1.f, W - 2.f * U), FMath::Max(1.f, H - 2.f * U)),
                    FSlateLayoutTransform(FVector2D(1.f * U, 1.f * U))),
                DepthStops, Orient_Horizontal, ESlateDrawEffect::None, FVector4f(FMath::Max(0.f, Radius - 1.f * U)));
        }

        // 3. Cold Steel 4-corner delicate antique-gold brackets.
        const float CornerInset = 3.f * U;
        const float CornerLen = 5.f * U;
        const float CornerStroke = FMath::Max(1.f, 1.15f * U);
        const FLinearColor CornerCol = FMath::Lerp(ColdSteelUI::HUDGold, GoldHot, AccentT)
            .CopyWithNewOpacity((0.40f + 0.48f * BarAccent) * TintA);
        auto PaintCorner = [&](FVector2D A, FVector2D Pivot, FVector2D B)
        {
            FSlateDrawElement::MakeLines(Out, Layer + 2, G.ToPaintGeometry(),
                { A, Pivot, B }, ESlateDrawEffect::None, CornerCol, true, CornerStroke);
        };
        if (W > CornerInset * 2.f + CornerLen * 2.f && H > CornerInset * 2.f + CornerLen * 2.f)
        {
            PaintCorner(FVector2D(CornerInset, CornerInset + CornerLen), FVector2D(CornerInset, CornerInset), FVector2D(CornerInset + CornerLen, CornerInset));
            PaintCorner(FVector2D(W - CornerInset - CornerLen, CornerInset), FVector2D(W - CornerInset, CornerInset), FVector2D(W - CornerInset, CornerInset + CornerLen));
            PaintCorner(FVector2D(CornerInset, H - CornerInset - CornerLen), FVector2D(CornerInset, H - CornerInset), FVector2D(CornerInset + CornerLen, H - CornerInset));
            PaintCorner(FVector2D(W - CornerInset - CornerLen, H - CornerInset), FVector2D(W - CornerInset, H - CornerInset), FVector2D(W - CornerInset, H - CornerInset - CornerLen));
        }

        // 4. Top-center brass diamond crest (hidden when +N attribute pill occupies the crest zone).
        if (!bHasBadge && H > 36.f * U)
        {
            const FLinearColor CrestCol = FMath::Lerp(ColdSteelUI::HUDGold, GoldHot, BarAccent)
                .CopyWithNewOpacity((0.46f + 0.50f * BarAccent) * TintA);
            DrawBrassDiamond(Out, Layer + 2, G, W * 0.5f, 10.5f * U, 2.4f * U, CrestCol, FMath::Max(1.f, 1.15f * U));
        }

        // 5. Optional luminous beacon dot at top-right corner when skills/spec points are ready.
        if (bNotifyDot)
        {
            const FVector2D DotCenter(W - 8.5f * U, 9.5f * U);
            const float OuterR = (4.2f + 1.4f * Pulse) * U;
            const float InnerR = 2.6f * U;
            const FSlateBrush OuterDot = ColdSteelUI::RoundedBrush(FLinearColor::White, OuterR, FLinearColor::Transparent, 0.f);
            const FSlateBrush InnerDot = ColdSteelUI::RoundedBrush(FLinearColor::White, InnerR, FLinearColor::Transparent, 0.f);
            FSlateDrawElement::MakeBox(Out, Layer + 3,
                G.ToPaintGeometry(FVector2D(OuterR * 2.f), FSlateLayoutTransform(DotCenter - FVector2D(OuterR))),
                &OuterDot, ESlateDrawEffect::None, GoldHot.CopyWithNewOpacity((0.28f + 0.28f * Pulse) * TintA));
            FSlateDrawElement::MakeBox(Out, Layer + 4,
                G.ToPaintGeometry(FVector2D(InnerR * 2.f), FSlateLayoutTransform(DotCenter - FVector2D(InnerR))),
                &InnerDot, ESlateDrawEffect::None, GoldHot.CopyWithNewOpacity(0.96f * TintA));
            return Layer + 4;
        }
        return Layer + 2;
    }
};

/**
 * Elongated Cold Steel vertical stele bilingual navigation card (64x108px, 1:1.69):
 * SBackgroundBlur -> vector glass/brass surface -> 4 real layout zones:
 * top brass crest headroom -> airy upright 2-char Chinese -> real divider slot -> English w/ gold shortcut key.
 */
class SColdSteelRightNavCard final : public SCompoundWidget
{
public:
    SLATE_BEGIN_ARGS(SColdSteelRightNavCard) {}
        SLATE_ARGUMENT(FNavCardDef, Def)
    SLATE_END_ARGS()

    void Construct(const FArguments& Args)
    {
        Def = Args._Def;
        SetVisibility(EVisibility::HitTestInvisible);

        auto EnRow = SNew(SHorizontalBox);
        if (Def.EnPrefix && *Def.EnPrefix)
        {
            EnRow->AddSlot().AutoWidth().VAlign(VAlign_Bottom).Padding(0.f, 0.f, 0.5f, 1.2f)
            [
                SAssignNew(EnPrefixText, STextBlock)
                .Text(FText::FromString(Def.EnPrefix))
                .ColorAndOpacity(FLinearColor::FromSRGBColor(FColor(154, 162, 172, 255)))
                .ShadowOffset(FVector2D(0.f, 1.f))
                .ShadowColorAndOpacity(FLinearColor(0.f, 0.f, 0.f, 0.88f))
                .AutoWrapText(false)
            ];
        }
        EnRow->AddSlot().AutoWidth().VAlign(VAlign_Bottom)
        [
            SAssignNew(EnKeyText, STextBlock)
            .Text(FText::FromString(Def.EnKey))
            .ColorAndOpacity(FLinearColor::FromSRGBColor(FColor(255, 232, 163, 255)))
            .ShadowOffset(FVector2D(0.f, 1.f))
            .ShadowColorAndOpacity(FLinearColor(0.f, 0.f, 0.f, 0.96f))
            .AutoWrapText(false)
        ];
        if (Def.EnSuffix && *Def.EnSuffix)
        {
            EnRow->AddSlot().AutoWidth().VAlign(VAlign_Bottom).Padding(0.5f, 0.f, 0.f, 1.2f)
            [
                SAssignNew(EnSuffixText, STextBlock)
                .Text(FText::FromString(Def.EnSuffix))
                .ColorAndOpacity(FLinearColor::FromSRGBColor(FColor(154, 162, 172, 255)))
                .ShadowOffset(FVector2D(0.f, 1.f))
                .ShadowColorAndOpacity(FLinearColor(0.f, 0.f, 0.f, 0.88f))
                .AutoWrapText(false)
            ];
        }

        auto Typography = SAssignNew(ContentPad, SBox)
            [
                SNew(SVerticalBox)
                + SVerticalBox::Slot().AutoHeight()
                [
                    SAssignNew(CrestSpacer, SBox).HeightOverride(17.f)
                ]
                + SVerticalBox::Slot().FillHeight(1.f).HAlign(HAlign_Center).VAlign(VAlign_Center)
                [
                    SNew(SVerticalBox)
                    + SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center)
                    [
                        SAssignNew(ZhTopText, STextBlock)
                        .Text(FText::FromString(Def.ZhTop))
                        .ColorAndOpacity(ColdSteelUI::TextPrimary)
                        .ShadowOffset(FVector2D(0.f, 1.f))
                        .ShadowColorAndOpacity(FLinearColor(0.f, 0.f, 0.f, 0.92f))
                        .AutoWrapText(false)
                    ]
                    + SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center)
                    [
                        SAssignNew(ZhBotPad, SBox)
                        [
                            SAssignNew(ZhBotText, STextBlock)
                            .Text(FText::FromString(Def.ZhBot))
                            .ColorAndOpacity(ColdSteelUI::TextPrimary)
                            .ShadowOffset(FVector2D(0.f, 1.f))
                            .ShadowColorAndOpacity(FLinearColor(0.f, 0.f, 0.f, 0.92f))
                            .AutoWrapText(false)
                        ]
                    ]
                ]
                + SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Fill)
                [
                    SAssignNew(DividerBox, SBox).HeightOverride(9.f)
                    [
                        SAssignNew(Divider, SColdSteelNavDivider)
                    ]
                ]
                + SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).VAlign(VAlign_Center)
                [
                    SAssignNew(EnWrapPad, SBox)
                    .HeightOverride(26.f)
                    .HAlign(HAlign_Center)
                    .VAlign(VAlign_Center)
                    [EnRow]
                ]
            ];

        BadgePillBrush = ColdSteelUI::RoundedBrush(
            FLinearColor::FromSRGBColor(FColor(116, 86, 30, 245)),
            4.5f,
            FLinearColor::FromSRGBColor(FColor(255, 232, 158, 245)),
            1.f);

        ChildSlot
        [
            SAssignNew(Blur, SBackgroundBlur)
            .BlurStrength(ColdSteelHUDGlass::BlurStrength(true))
            .BlurRadius(ColdSteelHUDGlass::BlurRadius(true))
            .CornerRadius(FVector4(6.f))
            [
                SNew(SOverlay)
                + SOverlay::Slot()
                [
                    SAssignNew(Surface, SColdSteelNavCardSurface)
                ]
                + SOverlay::Slot()
                [
                    Typography
                ]
                + SOverlay::Slot().HAlign(HAlign_Right).VAlign(VAlign_Top)
                [
                    SAssignNew(BadgePad, SBox)
                    .Visibility(EVisibility::Collapsed)
                    [
                        SAssignNew(BadgeBorder, SBorder)
                        .BorderImage(&BadgePillBrush)
                        [
                            SAssignNew(BadgeText, STextBlock)
                            .ColorAndOpacity(FLinearColor::FromSRGBColor(FColor(255, 244, 210, 255)))
                            .ShadowOffset(FVector2D(0.f, 1.f))
                            .ShadowColorAndOpacity(FLinearColor(0.f, 0.f, 0.f, 0.92f))
                            .AutoWrapText(false)
                        ]
                    ]
                ]
            ]
        ];
        ApplyScale(1.f, 1.f);
    }

    void ApplyScale(float DpiScale, float SizeRatio)
    {
        const float InvDpi = 1.f / FMath::Max(0.1f, DpiScale);
        const float K = SizeRatio * InvDpi;
        if (Surface)
        {
            Surface->PixelUnit = InvDpi;
            Surface->CardSizeRatio = SizeRatio;
        }
        if (Divider)
        {
            Divider->PixelUnit = InvDpi;
            Divider->CardSizeRatio = SizeRatio;
        }
        if (Blur) Blur->SetCornerRadius(FVector4(6.f * K));
        if (ContentPad) ContentPad->SetPadding(FMargin(3.f * K, 0.f, 3.f * K, 0.f));
        if (CrestSpacer) CrestSpacer->SetHeightOverride(17.f * K);
        if (ZhBotPad) ZhBotPad->SetPadding(FMargin(0.f, 4.f * K, 0.f, 0.f));
        if (DividerBox) DividerBox->SetHeightOverride(9.f * K);
        if (EnWrapPad)
        {
            EnWrapPad->SetHeightOverride(26.f * K);
            EnWrapPad->SetPadding(FMargin(0.f, 0.f, 0.f, 3.f * K));
        }
        if (BadgePad) BadgePad->SetPadding(FMargin(0.f, 4.f * K, 4.f * K, 0.f));

        BadgePillBrush = ColdSteelUI::RoundedBrush(
            FLinearColor::FromSRGBColor(FColor(116, 86, 30, 245)),
            4.5f * K,
            FLinearColor::FromSRGBColor(FColor(255, 232, 158, 245)),
            1.f * K);
        if (BadgeBorder)
        {
            BadgeBorder->SetBorderImage(&BadgePillBrush);
            BadgeBorder->SetPadding(FMargin(4.f * K, 0.5f * K));
        }

        const FSlateFontInfo ZhFont = ColdSteelUI::TextFont(16.f * 0.75f * K, ColdSteelUI::ETextWeight::SemiBold);
        const FSlateFontInfo EnSmallFont = ColdSteelUI::TextFont(9.4f * 0.75f * K, ColdSteelUI::ETextWeight::SemiBold);
        const FSlateFontInfo EnKeyFont = ColdSteelUI::NumberFont(15.5f * 0.75f * K, true);
        const FSlateFontInfo BadgeFont = ColdSteelUI::NumberFont(9.8f * 0.75f * K, true);

        if (ZhTopText) ZhTopText->SetFont(ZhFont);
        if (ZhBotText) ZhBotText->SetFont(ZhFont);
        if (EnPrefixText) EnPrefixText->SetFont(EnSmallFont);
        if (EnSuffixText) EnSuffixText->SetFont(EnSmallFont);
        if (EnKeyText) EnKeyText->SetFont(EnKeyFont);
        if (BadgeText) BadgeText->SetFont(BadgeFont);
    }

    void UpdateVisualState(float InHover, bool bInActive, int32 InNotifyCount, bool bInNotifyDot)
    {
        const float Hover = FMath::Clamp(InHover, 0.f, 1.f);
        const int32 Count = FMath::Max(0, InNotifyCount);
        const bool bDot = bInNotifyDot && Count <= 0;
        const bool bAnyNotify = Count > 0 || bDot;
        const int32 GlassMode = ColdSteelHUDGlass::BlurMode();
        const bool bGlassChanged = (GlassMode != LastGlassMode);
        const bool bStateChanged = bGlassChanged || !FMath::IsNearlyEqual(Hover, LastHover, 1e-3f)
            || bInActive != bLastActive || Count != LastNotifyCount || bDot != bLastNotifyDot;
        if (!bStateChanged)
        {
            if (bAnyNotify && Surface)
            {
                const double Now = FPlatformTime::Seconds();
                if (Now - LastPulsePaintAt >= (1.0 / 15.0))
                {
                    LastPulsePaintAt = Now;
                    Surface->Invalidate(EInvalidateWidgetReason::Paint);
                }
            }
            return;
        }
        LastHover = Hover; bLastActive = bInActive; LastNotifyCount = Count; bLastNotifyDot = bDot;
        if (bGlassChanged)
        {
            LastGlassMode = GlassMode;
            if (Blur) Blur->SetBlurStrength(ColdSteelHUDGlass::BlurStrength(true));
        }

        const float AccentT = FMath::Max(Hover, bInActive ? 1.f : 0.f);
        const float BarAccent = FMath::Max(AccentT, bAnyNotify ? 0.85f : 0.f);
        if (Surface)
        {
            Surface->HoverT = Hover; Surface->bActive = bInActive;
            Surface->bNotify = bAnyNotify; Surface->bHasBadge = Count > 0; Surface->bNotifyDot = bDot;
            Surface->Invalidate(EInvalidateWidgetReason::Paint);
            if (bAnyNotify) LastPulsePaintAt = FPlatformTime::Seconds();
        }
        if (Divider && !FMath::IsNearlyEqual(Divider->Accent, BarAccent, 1e-3f))
        {
            Divider->Accent = BarAccent;
            Divider->Invalidate(EInvalidateWidgetReason::Paint);
        }
        if (!FMath::IsNearlyEqual(AccentT, LastAccentT, 1e-3f))
        {
            LastAccentT = AccentT;
            const FLinearColor ZhCol = FMath::Lerp(ColdSteelUI::TextPrimary, ColdSteelUI::HUDGoldLight, AccentT);
            const FLinearColor EnCol = FMath::Lerp(
                FLinearColor::FromSRGBColor(FColor(154, 162, 172, 255)),
                FLinearColor::FromSRGBColor(FColor(214, 220, 228, 255)), AccentT);
            const FLinearColor KeyCol = FMath::Lerp(
                FLinearColor::FromSRGBColor(FColor(255, 232, 163, 255)),
                FLinearColor::FromSRGBColor(FColor(255, 243, 200, 255)), AccentT);
            if (ZhTopText) ZhTopText->SetColorAndOpacity(ZhCol);
            if (ZhBotText) ZhBotText->SetColorAndOpacity(ZhCol);
            if (EnPrefixText) EnPrefixText->SetColorAndOpacity(EnCol);
            if (EnSuffixText) EnSuffixText->SetColorAndOpacity(EnCol);
            if (EnKeyText) EnKeyText->SetColorAndOpacity(KeyCol);
        }
        if (BadgePad && BadgeText)
        {
            const bool bShowCount = Count > 0;
            if (bShowCount != bLastShowCount)
            {
                bLastShowCount = bShowCount;
                BadgePad->SetVisibility(bShowCount ? EVisibility::HitTestInvisible : EVisibility::Collapsed);
            }
            if (bShowCount && LastBadgeCount != Count)
            {
                LastBadgeCount = Count;
                BadgeText->SetText(FText::FromString(FString::Printf(TEXT("+%d"), Count)));
            }
        }
    }

private:
    FNavCardDef Def{};
    float LastHover = -1.f, LastAccentT = -1.f;
    double LastPulsePaintAt = -1.0;
    int32 LastNotifyCount = -1, LastBadgeCount = -1, LastGlassMode = -1;
    bool bLastActive = false, bLastNotifyDot = false, bLastShowCount = false;
    FSlateBrush BadgePillBrush;

    TSharedPtr<SBackgroundBlur> Blur;
    TSharedPtr<SColdSteelNavCardSurface> Surface;
    TSharedPtr<SColdSteelNavDivider> Divider;
    TSharedPtr<SBox> ContentPad;
    TSharedPtr<SBox> CrestSpacer;
    TSharedPtr<SBox> ZhBotPad;
    TSharedPtr<SBox> DividerBox;
    TSharedPtr<SBox> EnWrapPad;
    TSharedPtr<SBox> BadgePad;
    TSharedPtr<SBorder> BadgeBorder;
    TSharedPtr<STextBlock> ZhTopText;
    TSharedPtr<STextBlock> ZhBotText;
    TSharedPtr<STextBlock> EnPrefixText;
    TSharedPtr<STextBlock> EnKeyText;
    TSharedPtr<STextBlock> EnSuffixText;
    TSharedPtr<STextBlock> BadgeText;
};

// File-local weak registry maps each UButton to its Slate card without altering UColdSteelHUDWidget UPROPERTY layout.
TMap<TWeakObjectPtr<const UButton>, TWeakPtr<SColdSteelRightNavCard>> GNavCardRegistry;

bool HasAnySkillOrSpecPoint(UColdSteelStatusModel* Model)
{
    if (!Model) return false;
    for (const auto& Node : ColdSteelSkillTree::Get().Nodes)
    {
        if (!Model->IsSkillLearned(Node.Id) && Model->CanLearnSkill(Node.Id)) return true;
        if (ColdSteelSkillTree::FindSpec(Node.Id) && Model->SpecPointsFree(Node.Id) > 0) return true;
    }
    return false;
}
}

void UColdSteelHUDWidget::BuildPanelNavigation(UCanvasPanel* Root)
{
    for (auto It = GNavCardRegistry.CreateIterator(); It; ++It)
    {
        if (!It.Key().IsValid() || !It.Value().IsValid()) It.RemoveCurrent();
    }

    PanelNavigation = WidgetTree->ConstructWidget<UVerticalBox>();
    PanelNavigation->SetVisibility(ESlateVisibility::HitTestInvisible);
    PanelNavigationSlot = Root->AddChildToCanvas(PanelNavigation);
    PanelNavigationSlot->SetAnchors(FAnchors(1.f, 0.f));
    PanelNavigationSlot->SetAlignment(FVector2D(1.f, 0.f));
    PanelNavigationSlot->SetAutoSize(true);
    PanelNavigationSlot->SetZOrder(45);

    for (const FNavCardDef& Def : NavCards)
    {
        auto* Size = WidgetTree->ConstructWidget<USizeBox>();
        PanelNavigationSizes.Add(Size);
        PanelNavigation->AddChildToVerticalBox(Size);

        auto* Button = WidgetTree->ConstructWidget<UButton>();
        PRAGMA_DISABLE_DEPRECATION_WARNINGS
        Button->IsFocusable = false;
        PRAGMA_ENABLE_DEPRECATION_WARNINGS
        PanelNavigationButtons.Add(Button);
        Size->SetContent(Button);

        auto* Host = WidgetTree->ConstructWidget<UNativeWidgetHost>();
        Host->SetVisibility(ESlateVisibility::HitTestInvisible);
        TSharedRef<SColdSteelRightNavCard> Card = SNew(SColdSteelRightNavCard).Def(Def);
        Host->SetContent(Card);
        GNavCardRegistry.Add(Button, Card);

        Button->SetContent(Host);
        if (auto* BtnSlot = Cast<UButtonSlot>(Host->Slot))
        {
            BtnSlot->SetHorizontalAlignment(HAlign_Fill);
            BtnSlot->SetVerticalAlignment(VAlign_Fill);
            BtnSlot->SetPadding(FMargin(0.f));
        }
        PanelNavigationSubjects.Add(Host);
    }

    PanelNavigationButtons[0]->OnClicked.AddDynamic(this, &UColdSteelHUDWidget::HandleNavigationStatus);
    PanelNavigationButtons[1]->OnClicked.AddDynamic(this, &UColdSteelHUDWidget::HandleNavigationBackpack);
    PanelNavigationButtons[2]->OnClicked.AddDynamic(this, &UColdSteelHUDWidget::HandleNavigationSkills);
    PanelNavigationButtons[3]->OnClicked.AddDynamic(this, &UColdSteelHUDWidget::HandleNavigationCodex);
    PanelNavigationButtons[4]->OnClicked.AddDynamic(this, &UColdSteelHUDWidget::HandleNavigationTasks);
    PanelNavigationButtons[5]->OnClicked.AddDynamic(this, &UColdSteelHUDWidget::HandleNavigationMounts);

    PanelNavigationStates.Init(255, PanelNavigationButtons.Num());
    PanelNavigationHover.SetNum(PanelNavigationButtons.Num());
}

void UColdSteelHUDWidget::TickPanelNavigation(const FGeometry& Geometry, float Delta)
{
    if (!PanelNavigationSlot || !PanelNavigation) return;
    const float Scale = ColdSteelUI::PixelScale(this);
    const FVector2D View = Geometry.GetLocalSize() * Scale;
    if (View.X < 100.f || View.Y < 100.f) return;

    float Bottom = float(View.Y) - 16.f;
    if (AmmoReadout)
    {
        if (const auto* AmmoSlot = Cast<UCanvasPanelSlot>(AmmoReadout->Slot))
        {
            Bottom = FMath::Min(Bottom, float(View.Y) + (float(AmmoSlot->GetPosition().Y)
                - FMath::Max(118.f / Scale, float(AmmoReadout->GetDesiredSize().Y))) * Scale - 12.f);
        }
    }
    const float MinimumTop = TopHUDBottom * Scale + 12.f;
    const float Available = FMath::Max(1.f, Bottom - MinimumTop);
    const int32 Count = PanelNavigationButtons.Num();
    const int32 Gaps = FMath::Max(0, Count - 1);

    const float IdealTotal = Count * BaseCardHeight + Gaps * BaseCardGap;
    const float FitRatio = FMath::Clamp(Available / FMath::Max(1.f, IdealTotal), 0.64f, 1.f);
    const float CardH = BaseCardHeight * FitRatio;
    const float CardW = BaseCardWidth * FMath::Lerp(0.84f, 1.f, (FitRatio - 0.64f) / 0.36f);
    const float Gap = BaseCardGap * FitRatio;
    const float TotalHeight = Count * CardH + Gaps * Gap;

    const float LastTop = FMath::Max(MinimumTop, Bottom - TotalHeight);
    const float OpticalCenterY = (MinimumTop + Bottom) * 0.5f - 6.f * FitRatio;
    const float Top = FMath::Clamp(OpticalCenterY - TotalHeight * 0.5f, MinimumTop, LastTop);
    const FVector2D Position(-ColdSteelUI::HUDGap / Scale, Top / Scale);
    if (!PanelNavigationSlot->GetPosition().Equals(Position, 0.1f))
    {
        PanelNavigationSlot->SetPosition(Position);
    }

    auto* PC = GetOwningPlayer();
    const bool bInteractive = PC && PC->bShowMouseCursor;
    const bool bDrawerOut = bInventoryOpen || DrawerProgress > KINDA_SMALL_NUMBER || bExternalDrawerOpen || bMinigameHUDHidden;
    const ESlateVisibility NavVis = bDrawerOut
        ? ESlateVisibility::Collapsed
        : (bInteractive ? ESlateVisibility::SelfHitTestInvisible : ESlateVisibility::HitTestInvisible);
    if (PanelNavigation->GetVisibility() != NavVis)
    {
        PanelNavigation->SetVisibility(NavVis);
    }

    const bool bRescale = !FMath::IsNearlyEqual(Scale, PanelNavigationScale, 0.001f)
        || !FMath::IsNearlyEqual(CardH, PanelNavigationSize, 0.1f)
        || !FMath::IsNearlyEqual(Gap, PanelNavigationGap, 0.1f);

    static double LastNotifyPollAt = -1.0;
    static TWeakObjectPtr<UColdSteelStatusModel> LastPolledModel;
    static int32 CachedAttrNotify = 0;
    static bool bCachedSkillNotify = false;
    static bool bCachedTutorialBagDot = false;
    const double Now = FPlatformTime::Seconds();
    if (!StatusModel && GetGameInstance())
    {
        StatusModel = GetGameInstance()->GetSubsystem<UColdSteelStatusModel>();
    }
    if (Now - LastNotifyPollAt >= 0.25 || LastPolledModel.Get() != StatusModel.Get())
    {
        LastNotifyPollAt = Now;
        LastPolledModel = StatusModel;
        CachedAttrNotify = StatusModel ? FMath::Max(0, StatusModel->AttributePoints) : 0;
        bCachedSkillNotify = HasAnySkillOrSpecPoint(StatusModel);
        bCachedTutorialBagDot = UNewPlayerTutorialSubsystem::GetInventoryHighlightMode(GetWorld()) != NewPlayerTutorial::EInventoryHighlightMode::None;
    }

    const int32 Active = bInventoryOpen
        ? (bStatusTabActive ? 0 : bSkillsTabActive ? 2 : bCodexTabActive ? 3 : bQuestTabActive ? 4 : bMountTabActive ? 5 : 1)
        : (IsSkillTreeOpen() ? 2 : INDEX_NONE);

    constexpr float GlideDuration = 0.16f;
    for (int32 Index = 0; Index < Count; ++Index)
    {
        auto* Button = PanelNavigationButtons[Index].Get();
        auto* SizeBox = PanelNavigationSizes[Index].Get();
        auto* Host = PanelNavigationSubjects[Index].Get();
        if (!Button || !SizeBox || !Host) continue;

        const TSharedPtr<SColdSteelRightNavCard> Card = GNavCardRegistry.FindRef(Button).Pin();
        const bool bHover = bInteractive && (Button->IsHovered() || Button->HasKeyboardFocus());

        if (bRescale)
        {
            auto Style = ColdSteelUI::ButtonStyle(Scale);
            FSlateBrush Empty;
            Empty.DrawAs = ESlateBrushDrawType::NoDrawType;
            Style.SetNormal(Empty).SetHovered(Empty).SetPressed(Empty).SetDisabled(Empty);
            Style.SetNormalPadding(FMargin(0.f)).SetPressedPadding(FMargin(0.f));
            Button->SetStyle(Style);

            SizeBox->SetWidthOverride(CardW / Scale);
            SizeBox->SetHeightOverride(CardH / Scale);
            if (auto* VSlot = Cast<UVerticalBoxSlot>(SizeBox->Slot))
            {
                VSlot->SetPadding(FMargin(0.f, 0.f, 0.f, Index + 1 < Count ? Gap / Scale : 0.f));
            }
            if (Card) Card->ApplyScale(Scale, FitRatio);
        }

        auto& Motion = PanelNavigationHover[Index];
        if (Motion.Target != bHover)
        {
            Motion.Target = bHover;
            Motion.From = Motion.Value;
            Motion.Elapsed = 0.f;
        }
        if (Motion.Elapsed < GlideDuration)
        {
            Motion.Elapsed = FMath::Min(GlideDuration, Motion.Elapsed + Delta);
            const float Alpha = ColdSteelUI::EaseSmooth(Motion.Elapsed / GlideDuration);
            Motion.Value = FMath::Lerp(Motion.From, Motion.Target ? 1.f : 0.f, Alpha);
            Host->SetRenderTranslation(FVector2D((-HoverGlidePx * Motion.Value) / Scale, 0.f));
        }

        if (Card)
        {
            const int32 BadgeCount = (Index == 0) ? CachedAttrNotify : 0;
            const bool bDot = (Index == 2 && bCachedSkillNotify) || (Index == 1 && bCachedTutorialBagDot);
            Card->UpdateVisualState(Motion.Value, Index == Active, BadgeCount, bDot);
        }
    }

    PanelNavigationScale = Scale;
    PanelNavigationSize = CardH;
    PanelNavigationGap = Gap;
}

void UColdSteelHUDWidget::ActivatePanelNavigation(int32 Entry)
{
    if (Entry == 2) { HandleNavigationSkills(); return; }
    PlayButtonClick();
    if (IsQuickDragging()) { CancelQuickDrag(); return; }
    if (Entry == 5) { HandlePanelShortcut(EKeys::U); return; }
    if (Entry == 4) { HandlePanelShortcut(EKeys::Q); return; }
    const int32 Page = Entry == 3 ? 4 : Entry;
    const int32 Active = bStatusTabActive ? 0 : bSkillsTabActive ? 2 : bCodexTabActive ? 3 : bQuestTabActive ? 4 : bMountTabActive ? 5 : 1;
    if (bInventoryOpen && !bShopOpen && !bMountDetailsOpen && Active == Entry)
    {
        SetInventoryOpen(false);
        return;
    }
    UWidgetBlueprintLibrary::CancelDragDrop();
    if (Page != 1) { AbortDialogueReturn(); CloseWarehouse(); CloseShop(); }
    SetInventoryPage(Page);
    SetInventoryOpen(true);
    if (CloseButton) CloseButton->SetKeyboardFocus();
}

void UColdSteelHUDWidget::HandleNavigationMounts() { ActivatePanelNavigation(5); }
void UColdSteelHUDWidget::HandleNavigationTasks() { ActivatePanelNavigation(4); }
void UColdSteelHUDWidget::HandleNavigationStatus() { ActivatePanelNavigation(0); }
void UColdSteelHUDWidget::HandleNavigationBackpack() { ActivatePanelNavigation(1); }
void UColdSteelHUDWidget::HandleNavigationSkills()
{
    PlayButtonClick();
    if (IsSkillTreeOpen()) CloseSkillTree();
    else OpenSkillTree();
}
void UColdSteelHUDWidget::HandleNavigationCodex() { ActivatePanelNavigation(3); }

bool UColdSteelHUDWidget::HandlePanelNavigationClick(FVector2D Position)
{
    if (!PanelNavigation || !PanelNavigation->IsVisible()) return false;
    for (int32 Index = 0; Index < PanelNavigationButtons.Num(); ++Index)
    {
        if (PanelNavigationButtons[Index] && PanelNavigationButtons[Index]->GetCachedGeometry().IsUnderLocation(Position))
        {
            ActivatePanelNavigation(Index);
            return true;
        }
    }
    return false;
}
