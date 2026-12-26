#include "ColdSteelNpcDialogueTheme.h"
#include "ColdSteelMarketCardStyle.h"
#include "ColdSteelScrollBar.h"
#include "ColdSteelUIStyle.h"
#include "Blueprint/UserWidget.h"
#include "Blueprint/WidgetLayoutLibrary.h"
#include "Layout/ArrangedChildren.h"
#include "Layout/Children.h"
#include "Rendering/DrawElements.h"
#include "Widgets/Input/SButton.h"
#include "Widgets/Layout/SBackgroundBlur.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/Layout/SDPIScaler.h"
#include "Widgets/Layout/SScrollBox.h"
#include "Widgets/Layout/SSpacer.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/SCompoundWidget.h"
#include "Widgets/SOverlay.h"
#include "Widgets/SPanel.h"
#include "Widgets/Text/SRichTextBlock.h"
#include "Widgets/Text/STextBlock.h"

namespace
{
using namespace ColdSteelUI;
using ColdSteelNpcDialogueTheme::EDialogueAccent;

static const FLinearColor CrimsonAccent = FLinearColor::FromSRGBColor(FColor(214, 78, 86, 255));
static const FLinearColor CrimsonAccentLight = FLinearColor::FromSRGBColor(FColor(244, 148, 152, 255));
static const FLinearColor RateBlueAccent = FLinearColor::FromSRGBColor(FColor(107, 180, 248, 255));
static const FLinearColor RateBlueText = FLinearColor::FromSRGBColor(FColor(198, 230, 255, 255));
static const FLinearColor RateGreenText = FLinearColor::FromSRGBColor(FColor(196, 244, 224, 255));

// The disabled button still owns input and focus. Its row already uses muted ink;
// avoid applying Slate's disabled tint a second time to the prerequisite text.
class SUnavailableChoiceContent final : public SBox
{
public:
    virtual int32 OnPaint(const FPaintArgs& Args, const FGeometry& Geometry, const FSlateRect& CullRect,
        FSlateWindowElementList& Elements, int32 Layer, const FWidgetStyle& Style, bool) const override
    {
        return SBox::OnPaint(Args, Geometry, CullRect, Elements, Layer, Style, true);
    }
};

/** Subtle vertical dark vignette covering the lower portion of the viewport behind the floating dialogue card. */
class SDialogueBottomScrim final : public SCompoundWidget
{
public:
    SLATE_BEGIN_ARGS(SDialogueBottomScrim) {}
    SLATE_END_ARGS()

    void Construct(const FArguments&)
    {
        SetVisibility(EVisibility::HitTestInvisible);
    }

    virtual int32 OnPaint(const FPaintArgs& Args, const FGeometry& AllottedGeometry, const FSlateRect& MyCullingRect,
        FSlateWindowElementList& OutDrawElements, int32 LayerId, const FWidgetStyle& InWidgetStyle, bool bParentEnabled) const override
    {
        const FVector2D Size = AllottedGeometry.GetLocalSize();
        if (Size.X <= 1.f || Size.Y <= 1.f) return LayerId;

        const float BandTop = Size.Y * 0.50f;
        const float BandHeight = Size.Y - BandTop;
        const TArray<FSlateGradientStop> Stops = {
            FSlateGradientStop(FVector2D(0.f, 0.f), FLinearColor(0.02f, 0.025f, 0.03f, 0.f)),
            FSlateGradientStop(FVector2D(0.f, BandHeight * 0.52f), FLinearColor(0.02f, 0.025f, 0.03f, 0.30f)),
            FSlateGradientStop(FVector2D(0.f, BandHeight), FLinearColor(0.015f, 0.018f, 0.022f, 0.56f))
        };
        FSlateDrawElement::MakeGradient(
            OutDrawElements,
            LayerId,
            AllottedGeometry.ToPaintGeometry(FVector2f(Size.X, BandHeight), FSlateLayoutTransform(FVector2f(0.f, BandTop))),
            Stops,
            Orient_Horizontal,
            ESlateDrawEffect::None);
        return LayerId + 1;
    }
};

/** Draws subtle Cold Steel top shimmer line and 4 corner brackets (Gold or High-Risk Crimson) over the glass card. */
class SDialogueCornerOrnament final : public SCompoundWidget
{
public:
    SLATE_BEGIN_ARGS(SDialogueCornerOrnament)
        : _Accent(EDialogueAccent::Gold)
    {}
        SLATE_ARGUMENT(EDialogueAccent, Accent)
    SLATE_END_ARGS()

    void Construct(const FArguments& InArgs)
    {
        Accent = InArgs._Accent;
        SetVisibility(EVisibility::HitTestInvisible);
    }

    virtual int32 OnPaint(const FPaintArgs& Args, const FGeometry& AllottedGeometry, const FSlateRect& MyCullingRect,
        FSlateWindowElementList& OutDrawElements, int32 LayerId, const FWidgetStyle& InWidgetStyle, bool bParentEnabled) const override
    {
        const FVector2D Size = AllottedGeometry.GetLocalSize();
        if (Size.X < 40.f || Size.Y < 40.f) return LayerId;

        const float W = float(Size.X);
        const float H = float(Size.Y);
        const float Inset = 1.f;
        const float CornerLen = 14.f;
        const float Alpha = InWidgetStyle.GetColorAndOpacityTint().A;
        const FLinearColor BaseCol = (Accent == EDialogueAccent::Crimson) ? CrimsonAccent : HUDGold;
        const FLinearColor SheenCol = (Accent == EDialogueAccent::Crimson) ? CrimsonAccentLight : HUDGoldLight;
        const FLinearColor CornerLine(BaseCol.R, BaseCol.G, BaseCol.B, 0.76f * Alpha);
        const FLinearColor TopSheen(SheenCol.R, SheenCol.G, SheenCol.B, 0.32f * Alpha);

        const float TopInset = FMath::Min(W * 0.14f, 68.f);
        FSlateDrawElement::MakeLines(
            OutDrawElements, LayerId, AllottedGeometry.ToPaintGeometry(),
            { FVector2D(TopInset, Inset), FVector2D(W - TopInset, Inset) },
            ESlateDrawEffect::None, TopSheen, true, 1.f);

        auto DrawCorner = [&](FVector2D A, FVector2D Corner, FVector2D B)
        {
            FSlateDrawElement::MakeLines(
                OutDrawElements, LayerId + 1, AllottedGeometry.ToPaintGeometry(),
                { A, Corner, B },
                ESlateDrawEffect::None, CornerLine, true, 1.5f);
        };

        const float C = 6.f;
        DrawCorner(FVector2D(C, C + CornerLen), FVector2D(C, C), FVector2D(C + CornerLen, C));
        DrawCorner(FVector2D(W - C - CornerLen, C), FVector2D(W - C, C), FVector2D(W - C, C + CornerLen));
        DrawCorner(FVector2D(C, H - C - CornerLen), FVector2D(C, H - C), FVector2D(C + CornerLen, H - C));
        DrawCorner(FVector2D(W - C - CornerLen, H - C), FVector2D(W - C, H - C), FVector2D(W - C, H - C - CornerLen));
        return LayerId + 2;
    }

private:
    EDialogueAccent Accent = EDialogueAccent::Gold;
};

/**
 * Responsive equal-column grid panel for compact NPC options.
 * Dynamically reduces columns based on live allotted width so buttons never overflow out of the card.
 */
class SColdSteelAdaptiveGrid final : public SPanel
{
public:
    struct FSlot : public TSlotBase<FSlot>
    {
        FSlot() : TSlotBase<FSlot>() {}
    };

    SLATE_BEGIN_ARGS(SColdSteelAdaptiveGrid)
        : _MinSlotWidth(192.f)
        , _MinSlotHeight(40.f)
        , _MaxColumns(4)
        , _SlotGap(FVector2D(8.f, 8.f))
        , _AvailableWidthHint(900.f)
        , _bStretchShortRow(true)
    {}
        SLATE_ARGUMENT(float, MinSlotWidth)
        SLATE_ARGUMENT(float, MinSlotHeight)
        SLATE_ARGUMENT(int32, MaxColumns)
        SLATE_ARGUMENT(FVector2D, SlotGap)
        SLATE_ATTRIBUTE(float, AvailableWidthHint)
        SLATE_ARGUMENT(bool, bStretchShortRow)
    SLATE_END_ARGS()

    SColdSteelAdaptiveGrid()
        : Children(this)
    {}

    void Construct(const FArguments& InArgs, const TArray<TSharedRef<SButton>>& InButtons)
    {
        MinSlotWidth = FMath::Max(120.f, InArgs._MinSlotWidth);
        MinSlotHeight = FMath::Max(28.f, InArgs._MinSlotHeight);
        MaxColumns = FMath::Max(1, InArgs._MaxColumns);
        SlotGap = InArgs._SlotGap;
        AvailableWidthHint = InArgs._AvailableWidthHint;
        bStretchShortRow = InArgs._bStretchShortRow;
        SetVisibility(EVisibility::SelfHitTestInvisible);
        SetClipping(EWidgetClipping::ClipToBounds);

        for (const TSharedRef<SButton>& Btn : InButtons)
        {
            FSlot::FSlotArguments SlotArgs(MakeUnique<FSlot>());
            SlotArgs.AttachWidget(Btn);
            Children.AddSlot(MoveTemp(SlotArgs));
        }
    }

    virtual FChildren* GetChildren() override { return &Children; }

    virtual void OnArrangeChildren(const FGeometry& AllottedGeometry, FArrangedChildren& ArrangedChildren) const override
    {
        const int32 Num = Children.Num();
        if (Num <= 0) return;

        const float AvailW = FMath::Max(1.f, float(AllottedGeometry.GetLocalSize().X));
        const int32 Cols = ComputeColumns(AvailW, Num);
        const int32 Rows = (Num + Cols - 1) / Cols;
        const float FullSlotW = FMath::Max(1.f, (AvailW - SlotGap.X * float(FMath::Max(0, Cols - 1))) / float(Cols));
        const float SlotW = (!bStretchShortRow && Num <= 2 && Cols == Num)
            ? FMath::Min(FullSlotW, FMath::Clamp(MinSlotWidth + 40.f, 200.f, 340.f))
            : FullSlotW;

        TArray<float> RowHeights;
        RowHeights.Init(MinSlotHeight, Rows);
        for (int32 i = 0; i < Num; ++i)
        {
            const TSharedRef<const SWidget> Child = Children[i].GetWidget();
            if (Child->GetVisibility() == EVisibility::Collapsed) continue;
            const int32 R = i / Cols;
            RowHeights[R] = FMath::Max(RowHeights[R], float(Child->GetDesiredSize().Y));
        }

        TArray<float> RowTop;
        RowTop.SetNum(Rows);
        float Y = 0.f;
        for (int32 r = 0; r < Rows; ++r)
        {
            RowTop[r] = Y;
            Y += RowHeights[r] + SlotGap.Y;
        }

        for (int32 i = 0; i < Num; ++i)
        {
            const TSharedRef<SWidget> Child = Children[i].GetWidget();
            const EVisibility Vis = Child->GetVisibility();
            if (!ArrangedChildren.Accepts(Vis)) continue;

            const int32 C = i % Cols;
            const int32 R = i / Cols;
            const FVector2D Pos(float(C) * (SlotW + SlotGap.X), RowTop[R]);
            const FVector2D Size(SlotW, RowHeights[R]);
            ArrangedChildren.AddWidget(Vis, AllottedGeometry.MakeChild(Child, Pos, Size));
        }
    }

protected:
    virtual FVector2D ComputeDesiredSize(float) const override
    {
        const int32 Num = Children.Num();
        if (Num <= 0) return FVector2D::ZeroVector;

        const float AvailW = FMath::Max(200.f, AvailableWidthHint.Get(860.f));
        const int32 Cols = ComputeColumns(AvailW, Num);
        const int32 Rows = (Num + Cols - 1) / Cols;

        TArray<float> RowHeights;
        RowHeights.Init(MinSlotHeight, Rows);
        for (int32 i = 0; i < Num; ++i)
        {
            const TSharedRef<const SWidget> Child = Children[i].GetWidget();
            if (Child->GetVisibility() == EVisibility::Collapsed) continue;
            const int32 R = i / Cols;
            RowHeights[R] = FMath::Max(RowHeights[R], float(Child->GetDesiredSize().Y));
        }

        float TotalH = 0.f;
        for (int32 r = 0; r < Rows; ++r)
        {
            TotalH += RowHeights[r];
            if (r + 1 < Rows) TotalH += SlotGap.Y;
        }

        float TotalW = AvailW;
        if (!bStretchShortRow && Num <= 2 && Cols == Num)
        {
            const float FullSlotW = FMath::Max(1.f, (AvailW - SlotGap.X * float(FMath::Max(0, Cols - 1))) / float(Cols));
            const float SlotW = FMath::Min(FullSlotW, FMath::Clamp(MinSlotWidth + 40.f, 200.f, 340.f));
            TotalW = SlotW * float(Cols) + SlotGap.X * float(FMath::Max(0, Cols - 1));
        }
        return FVector2D(TotalW, TotalH);
    }

private:
    int32 ComputeColumns(float AvailW, int32 Num) const
    {
        const int32 Fit = FMath::Max(1, FMath::FloorToInt((AvailW + SlotGap.X) / (MinSlotWidth + SlotGap.X)));
        int32 Cols = FMath::Clamp(Fit, 1, FMath::Min(MaxColumns, Num));
        // Avoid lopsided 3+1 orphan row when 4 choices can sit in a balanced 2x2 grid.
        if (Num == 4 && Cols == 3) Cols = 2;
        return Cols;
    }

    TPanelChildren<FSlot> Children;
    float MinSlotWidth = 192.f;
    float MinSlotHeight = 40.f;
    int32 MaxColumns = 4;
    FVector2D SlotGap = FVector2D(8.f, 8.f);
    TAttribute<float> AvailableWidthHint;
    bool bStretchShortRow = true;
};

/**
 * Luminous breathing-pulse readout widget for random-event success rate percentages.
 * Paints a soft multi-layer bloom halo + subtle underline bar behind the digits and pulses digit brightness/micro-scale
 * with zero layout shift and exact NotoSansSC baseline alignment.
 */
class SColdSteelPulsingRateText final : public SCompoundWidget
{
public:
    SLATE_BEGIN_ARGS(SColdSteelPulsingRateText)
        : _RatePct(50.f)
        , _FontPx(12.5f)
        , _bBold(true)
        , _PhaseOffsetSec(0.f)
    {}
        SLATE_ARGUMENT(float, RatePct)
        SLATE_ARGUMENT(float, FontPx)
        SLATE_ARGUMENT(bool, bBold)
        SLATE_ARGUMENT(float, PhaseOffsetSec)
    SLATE_END_ARGS()

    void Construct(const FArguments& InArgs)
    {
        RatePct = FMath::Clamp(InArgs._RatePct, 0.f, 100.f);
        BaseColor = ColdSteelNpcDialogueTheme::SuccessRateTierColor(RatePct);
        HotColor = FMath::Lerp(BaseColor, FLinearColor(1.f, 1.f, 1.f, 1.f), 0.36f);
        ElapsedSec = InArgs._PhaseOffsetSec;
        const FString TextStr = FString::Printf(TEXT("%d%%"), FMath::RoundToInt(RatePct));

        ChildSlot
        [
            SAssignNew(NumberText, STextBlock)
            .Text(FText::FromString(TextStr))
            .Font(ColdSteelNpcDialogueTheme::Font(InArgs._FontPx, InArgs._bBold))
            .ColorAndOpacity(BaseColor)
            .ShadowOffset(FVector2D(0.f, 1.f))
            .ShadowColorAndOpacity(FLinearColor(BaseColor.R * 0.45f, BaseColor.G * 0.45f, BaseColor.B * 0.45f, 0.55f))
            .AutoWrapText(false)
        ];

        if (NumberText)
        {
            NumberText->SetRenderTransformPivot(FVector2D(0.5f, 0.5f));
        }

        // Start slightly past mid-rise so static frames and initial open immediately display the luminous pulse.
        UpdateVisuals();
        RegisterActiveTimer(0.033f, FWidgetActiveTimerDelegate::CreateSP(this, &SColdSteelPulsingRateText::OnPulseTick));
    }

    virtual void Tick(const FGeometry& AllottedGeometry, const double InCurrentTime, const float InDeltaTime) override
    {
        SCompoundWidget::Tick(AllottedGeometry, InCurrentTime, InDeltaTime);
        if (InDeltaTime > 0.f && InDeltaTime < 0.25f)
        {
            ElapsedSec += InDeltaTime;
            UpdateVisuals();
        }
    }

    virtual int32 OnPaint(const FPaintArgs& Args, const FGeometry& AllottedGeometry, const FSlateRect& MyCullingRect,
        FSlateWindowElementList& OutDrawElements, int32 LayerId, const FWidgetStyle& InWidgetStyle, bool bParentEnabled) const override
    {
        const FVector2D Size = AllottedGeometry.GetLocalSize();
        if (Size.X > 4.f && Size.Y > 4.f)
        {
            const float AlphaMul = InWidgetStyle.GetColorAndOpacityTint().A;
            const float Peak = CachedPeak;

            // 1) Unboxed soft feathered horizontal light-flare behind the digits (fades smoothly to 0% at edges — zero harsh box!)
            const float FlareW = Size.X + 14.f;
            const float FlareH = Size.Y + 2.f;
            const FLinearColor TransparentCol(BaseColor.R, BaseColor.G, BaseColor.B, 0.f);
            const FLinearColor CenterGlowCol(BaseColor.R, BaseColor.G, BaseColor.B, (0.07f + 0.22f * Peak) * AlphaMul);
            const TArray<FSlateGradientStop> FlareStops = {
                FSlateGradientStop(FVector2D(0.f, 0.f), TransparentCol),
                FSlateGradientStop(FVector2D(FlareW * 0.5f, 0.f), CenterGlowCol),
                FSlateGradientStop(FVector2D(FlareW, 0.f), TransparentCol)
            };
            FSlateDrawElement::MakeGradient(
                OutDrawElements, LayerId,
                AllottedGeometry.ToPaintGeometry(
                    FVector2f(FlareW, FlareH),
                    FSlateLayoutTransform(FVector2f(-7.f, -1.f))),
                FlareStops, Orient_Vertical, ESlateDrawEffect::None);

            // 2) Delicate feathered 1.5px luminous pulse underline right beneath the digits (zero layout impact)
            const float BarW = Size.X * (0.72f + 0.36f * Peak);
            const float BarX = (Size.X - BarW) * 0.5f;
            const FLinearColor BarEdge(HotColor.R, HotColor.G, HotColor.B, 0.f);
            const FLinearColor BarMid(HotColor.R, HotColor.G, HotColor.B, (0.28f + 0.64f * Peak) * AlphaMul);
            const TArray<FSlateGradientStop> BarStops = {
                FSlateGradientStop(FVector2D(0.f, 0.f), BarEdge),
                FSlateGradientStop(FVector2D(BarW * 0.5f, 0.f), BarMid),
                FSlateGradientStop(FVector2D(BarW, 0.f), BarEdge)
            };
            FSlateDrawElement::MakeGradient(
                OutDrawElements, LayerId + 1,
                AllottedGeometry.ToPaintGeometry(
                    FVector2f(BarW, 1.5f),
                    FSlateLayoutTransform(FVector2f(BarX, Size.Y + 0.5f))),
                BarStops, Orient_Vertical, ESlateDrawEffect::None);
        }

        return SCompoundWidget::OnPaint(Args, AllottedGeometry, MyCullingRect, OutDrawElements, LayerId + 2, InWidgetStyle, bParentEnabled);
    }

private:
    EActiveTimerReturnType OnPulseTick(double, float)
    {
        Invalidate(EInvalidateWidgetReason::Paint);
        return EActiveTimerReturnType::Continue;
    }

    void UpdateVisuals()
    {
        // Smooth 1.8s breathing pulse wave (peak at 0.9s)
        const float Wave01 = 0.5f - 0.5f * FMath::Cos(ElapsedSec * (2.f * PI / 1.8f));
        CachedPeak = FMath::Pow(FMath::Clamp(Wave01, 0.f, 1.f), 1.3f);
        if (NumberText)
        {
            const FLinearColor CurCol = FMath::Lerp(BaseColor, HotColor, 0.58f * CachedPeak);
            NumberText->SetColorAndOpacity(CurCol);
            NumberText->SetShadowColorAndOpacity(FLinearColor(BaseColor.R, BaseColor.G, BaseColor.B, 0.32f + 0.42f * CachedPeak));
            const float Scale = 1.0f + 0.055f * CachedPeak;
            NumberText->SetRenderTransform(FSlateRenderTransform(FScale2D(Scale, Scale)));
        }
    }

    TSharedPtr<STextBlock> NumberText;
    FLinearColor BaseColor = FLinearColor::White;
    FLinearColor HotColor = FLinearColor::White;
    float RatePct = 50.f;
    float ElapsedSec = 0.f;
    float CachedPeak = 0.5f;
};

TSharedRef<SWidget> MakeKeycapWidget(const FString& KeyText, const FSlateBrush* Brush, const FLinearColor& TextCol, bool bEventKey = false)
{
    const bool bWide = KeyText.Len() > 1;
    return SNew(SBox)
        .MinDesiredWidth(bWide ? 32.f : (bEventKey ? 20.f : 22.f))
        .HeightOverride(20.f)
        [
            SNew(SBorder)
            .BorderImage(Brush)
            .HAlign(HAlign_Center)
            .VAlign(VAlign_Center)
            .Padding(FMargin(bWide ? 6.f : 4.f, 0.f))
            [
                SNew(STextBlock)
                .Text(FText::FromString(KeyText))
                .Font(ColdSteelNpcDialogueTheme::MonoFont(bEventKey ? 12.f : 11.f, true))
                .ColorAndOpacity(TextCol)
                .AutoWrapText(false)
            ]
        ];
}
}

namespace ColdSteelNpcDialogueTheme
{
using namespace ColdSteelUI;

void FDialogueStyle::Initialize()
{
    if (bInitialized) return;
    bInitialized = true;

    GlassBrush = RoundedBrush(GlassTint, PanelRadius, Border, 1.f);
    CrimsonGlassBrush = RoundedBrush(GlassTint, PanelRadius,
        FLinearColor(CrimsonAccent.R, CrimsonAccent.G, CrimsonAccent.B, 0.42f), 1.1f);
    FallbackBrush = RoundedBrush(GlassFallback, PanelRadius);
    HeaderBrush = RoundedBrushCorners(Gray(100, 14), FVector4(PanelRadius, PanelRadius, 0.f, 0.f));
    KeycapNeutralBrush = RoundedBrush(FLinearColor::FromSRGBColor(FColor(14, 15, 17, 198)), 4.f,
        FLinearColor(222.f / 255.f, 222.f / 255.f, 222.f / 255.f, 0.18f), 1.f);
    KeycapGoldBrush = RoundedBrush(FLinearColor::FromSRGBColor(FColor(24, 20, 14, 238)), 4.f,
        FLinearColor(HUDGold.R, HUDGold.G, HUDGold.B, 0.76f), 1.f);
    KeycapCrimsonBrush = RoundedBrush(FLinearColor::FromSRGBColor(FColor(34, 15, 18, 240)), 4.f,
        FLinearColor(CrimsonAccent.R, CrimsonAccent.G, CrimsonAccent.B, 0.78f), 1.f);
    KeycapBlueBrush = RoundedBrush(FLinearColor::FromSRGBColor(FColor(15, 26, 40, 240)), 4.f,
        FLinearColor(RateBlueAccent.R, RateBlueAccent.G, RateBlueAccent.B, 0.76f), 1.f);
    KeycapGreenBrush = RoundedBrush(FLinearColor::FromSRGBColor(FColor(13, 32, 25, 240)), 4.f,
        FLinearColor(Success.R, Success.G, Success.B, 0.76f), 1.f);

    BadgeSuccessBrush = RoundedBrush(FLinearColor::FromSRGBColor(FColor(14, 34, 28, 228)), 4.f,
        FLinearColor(Success.R, Success.G, Success.B, 0.72f), 1.f);
    BadgeBlueBrush = RoundedBrush(FLinearColor::FromSRGBColor(FColor(16, 30, 46, 228)), 4.f,
        FLinearColor(RateBlueAccent.R, RateBlueAccent.G, RateBlueAccent.B, 0.72f), 1.f);
    BadgeGoldBrush = RoundedBrush(FLinearColor::FromSRGBColor(FColor(34, 28, 17, 228)), 4.f,
        FLinearColor(HUDGold.R, HUDGold.G, HUDGold.B, 0.72f), 1.f);
    BadgeWarningBrush = RoundedBrush(FLinearColor::FromSRGBColor(FColor(40, 25, 14, 228)), 4.f,
        FLinearColor(Warning.R, Warning.G, Warning.B, 0.74f), 1.f);
    BadgeCrimsonBrush = RoundedBrush(FLinearColor::FromSRGBColor(FColor(46, 18, 23, 232)), 4.f,
        FLinearColor(LegendaryBorder.R, LegendaryBorder.G, LegendaryBorder.B, 0.78f), 1.f);
    BadgeNeutralBrush = RoundedBrush(FLinearColor::FromSRGBColor(FColor(22, 24, 28, 212)), 4.f,
        FLinearColor(222.f / 255.f, 222.f / 255.f, 222.f / 255.f, 0.22f), 1.f);

    const FLinearColor DarkPillFill = FLinearColor::FromSRGBColor(FColor(15, 17, 21, 238));
    BadgeDarkPillNeutralBorder = RoundedBrush(DarkPillFill, 4.f,
        FLinearColor(222.f / 255.f, 222.f / 255.f, 222.f / 255.f, 0.24f), 1.f);

    CheckBannerSuccessBrush = RoundedBrush(FLinearColor::FromSRGBColor(FColor(15, 25, 22, 230)), 5.f,
        FLinearColor(Success.R, Success.G, Success.B, 0.42f), 1.f);
    CheckBannerFailBrush = RoundedBrush(FLinearColor::FromSRGBColor(FColor(28, 15, 18, 232)), 5.f,
        FLinearColor(CrimsonAccent.R, CrimsonAccent.G, CrimsonAccent.B, 0.48f), 1.f);

    QuestAction = ButtonStyle();
    QuestAction.SetNormal(RoundedBrush(FLinearColor::FromSRGBColor(FColor(54, 45, 29, 236)), ButtonRadius, HUDGoldLight, 1.2f));
    QuestAction.SetHovered(RoundedBrush(FLinearColor::FromSRGBColor(FColor(74, 62, 39, 246)), ButtonRadius, HUDGoldLight, 1.4f));
    QuestAction.SetPressed(RoundedBrush(FLinearColor::FromSRGBColor(FColor(38, 32, 21, 246)), ButtonRadius, HUDGold, 1.3f));
    QuestAction.SetDisabled(RoundedBrush(Gray(24, 165), ButtonRadius, HUDGoldDim, 1.f));
    QuestAction.SetNormalPadding(0).SetPressedPadding(0);

    HighRiskAction = ButtonStyle();
    HighRiskAction.SetNormal(RoundedBrush(FLinearColor::FromSRGBColor(FColor(50, 24, 28, 234)), ButtonRadius,
        FLinearColor(CrimsonAccent.R, CrimsonAccent.G, CrimsonAccent.B, 0.78f), 1.2f));
    HighRiskAction.SetHovered(RoundedBrush(FLinearColor::FromSRGBColor(FColor(72, 32, 38, 246)), ButtonRadius,
        CrimsonAccentLight, 1.4f));
    HighRiskAction.SetPressed(RoundedBrush(FLinearColor::FromSRGBColor(FColor(36, 17, 20, 246)), ButtonRadius,
        CrimsonAccent, 1.3f));
    HighRiskAction.SetDisabled(RoundedBrush(Gray(24, 165), ButtonRadius, Gray(120, 72), 1.f));
    HighRiskAction.SetNormalPadding(0).SetPressedPadding(0);

    // 4-tier probability card fills (Low -> High = Red -> Yellow -> Blue -> Green), tuned dark enough for >= 6:1 contrast with all 6 attribute colors
    RateRedAction = ButtonStyle();
    RateRedAction.SetNormal(RoundedBrush(FLinearColor::FromSRGBColor(FColor(46, 20, 24, 234)), ButtonRadius,
        FLinearColor(CrimsonAccent.R, CrimsonAccent.G, CrimsonAccent.B, 0.80f), 1.2f));
    RateRedAction.SetHovered(RoundedBrush(FLinearColor::FromSRGBColor(FColor(66, 28, 34, 246)), ButtonRadius,
        CrimsonAccentLight, 1.4f));
    RateRedAction.SetPressed(RoundedBrush(FLinearColor::FromSRGBColor(FColor(34, 15, 18, 246)), ButtonRadius,
        CrimsonAccent, 1.3f));
    RateRedAction.SetDisabled(RoundedBrush(Gray(24, 165), ButtonRadius, Gray(120, 72), 1.f));
    RateRedAction.SetNormalPadding(0).SetPressedPadding(0);

    RateYellowAction = ButtonStyle();
    RateYellowAction.SetNormal(RoundedBrush(FLinearColor::FromSRGBColor(FColor(46, 37, 19, 234)), ButtonRadius,
        FLinearColor(HUDGoldLight.R, HUDGoldLight.G, HUDGoldLight.B, 0.80f), 1.2f));
    RateYellowAction.SetHovered(RoundedBrush(FLinearColor::FromSRGBColor(FColor(66, 53, 27, 246)), ButtonRadius,
        HUDGoldLight, 1.4f));
    RateYellowAction.SetPressed(RoundedBrush(FLinearColor::FromSRGBColor(FColor(34, 27, 14, 246)), ButtonRadius,
        HUDGold, 1.3f));
    RateYellowAction.SetDisabled(RoundedBrush(Gray(24, 165), ButtonRadius, HUDGoldDim, 1.f));
    RateYellowAction.SetNormalPadding(0).SetPressedPadding(0);

    RateBlueAction = ButtonStyle();
    RateBlueAction.SetNormal(RoundedBrush(FLinearColor::FromSRGBColor(FColor(19, 34, 51, 234)), ButtonRadius,
        FLinearColor(RateBlueAccent.R, RateBlueAccent.G, RateBlueAccent.B, 0.78f), 1.2f));
    RateBlueAction.SetHovered(RoundedBrush(FLinearColor::FromSRGBColor(FColor(28, 50, 76, 246)), ButtonRadius,
        RateBlueText, 1.4f));
    RateBlueAction.SetPressed(RoundedBrush(FLinearColor::FromSRGBColor(FColor(14, 25, 38, 246)), ButtonRadius,
        RateBlueAccent, 1.3f));
    RateBlueAction.SetDisabled(RoundedBrush(Gray(24, 165), ButtonRadius, Gray(90, 110), 1.f));
    RateBlueAction.SetNormalPadding(0).SetPressedPadding(0);

    RateGreenAction = ButtonStyle();
    RateGreenAction.SetNormal(RoundedBrush(FLinearColor::FromSRGBColor(FColor(16, 40, 32, 234)), ButtonRadius,
        FLinearColor(Success.R, Success.G, Success.B, 0.78f), 1.2f));
    RateGreenAction.SetHovered(RoundedBrush(FLinearColor::FromSRGBColor(FColor(24, 58, 46, 246)), ButtonRadius,
        RateGreenText, 1.4f));
    RateGreenAction.SetPressed(RoundedBrush(FLinearColor::FromSRGBColor(FColor(12, 30, 24, 246)), ButtonRadius,
        Success, 1.3f));
    RateGreenAction.SetDisabled(RoundedBrush(Gray(24, 165), ButtonRadius, Gray(80, 110), 1.f));
    RateGreenAction.SetNormalPadding(0).SetPressedPadding(0);

    StandardAction = ButtonStyle();
    StandardAction.SetNormal(RoundedBrush(FLinearColor::FromSRGBColor(FColor(34, 35, 38, 224)), ButtonRadius, Border, 1.f));
    StandardAction.SetHovered(RoundedBrush(FLinearColor::FromSRGBColor(FColor(48, 50, 55, 242)), ButtonRadius,
        FLinearColor(HUDGold.R, HUDGold.G, HUDGold.B, 0.64f), 1.15f));
    StandardAction.SetPressed(RoundedBrush(FLinearColor::FromSRGBColor(FColor(22, 23, 25, 244)), ButtonRadius, HUDGold, 1.15f));
    StandardAction.SetDisabled(RoundedBrush(ButtonDisabled, ButtonRadius, Gray(222, 22), 1.f));
    StandardAction.SetNormalPadding(0).SetPressedPadding(0);

    CompletedAction = ButtonStyle();
    CompletedAction.SetNormal(RoundedBrush(FLinearColor::FromSRGBColor(FColor(26, 27, 30, 184)), ButtonRadius, Gray(222, 28), 1.f));
    CompletedAction.SetHovered(RoundedBrush(FLinearColor::FromSRGBColor(FColor(38, 39, 44, 224)), ButtonRadius,
        FLinearColor(HUDGold.R, HUDGold.G, HUDGold.B, 0.42f), 1.f));
    CompletedAction.SetPressed(RoundedBrush(FLinearColor::FromSRGBColor(FColor(20, 21, 24, 236)), ButtonRadius, HUDGoldDim, 1.f));
    CompletedAction.SetDisabled(RoundedBrush(Gray(20, 130), ButtonRadius, Gray(222, 18), 1.f));
    CompletedAction.SetNormalPadding(0).SetPressedPadding(0);

    QuietAction = ColdSteelMarketCard::SecondaryActionStyle();

    HeaderExitButton = ButtonStyle();
    HeaderExitButton.SetNormal(RoundedBrush(FLinearColor::FromSRGBColor(FColor(30, 31, 34, 184)), 4.f, Gray(222, 36), 1.f));
    HeaderExitButton.SetHovered(RoundedBrush(FLinearColor::FromSRGBColor(FColor(44, 46, 50, 224)), 4.f,
        FLinearColor(HUDGold.R, HUDGold.G, HUDGold.B, 0.56f), 1.f));
    HeaderExitButton.SetPressed(RoundedBrush(FLinearColor::FromSRGBColor(FColor(20, 21, 24, 236)), 4.f, HUDGold, 1.f));
    HeaderExitButton.SetDisabled(RoundedBrush(Gray(20, 120), 4.f, Gray(222, 18), 1.f));
    HeaderExitButton.SetNormalPadding(0).SetPressedPadding(0);

    const FSlateBrush ClearBrush = RoundedBrush(FLinearColor::Transparent, 3.f, FLinearColor::Transparent, 0.f);
    PlainTextButton = ButtonStyle();
    PlainTextButton.SetNormal(ClearBrush);
    PlainTextButton.SetHovered(RoundedBrush(Gray(222, 18), 3.f, FLinearColor::Transparent, 0.f));
    PlainTextButton.SetPressed(RoundedBrush(Gray(222, 30), 3.f, FLinearColor::Transparent, 0.f));
    PlainTextButton.SetDisabled(ClearBrush);
    PlainTextButton.SetNormalPadding(0).SetPressedPadding(0);

    auto MakeTextStyle = [](const FSlateFontInfo& InFont, const FLinearColor& InColor) -> FTextBlockStyle
    {
        FTextBlockStyle S;
        S.SetFont(InFont);
        S.SetColorAndOpacity(InColor);
        return S;
    };

    static const FLinearColor AppearanceInk = FLinearColor::FromSRGBColor(FColor(224, 219, 208, 255));
    static const FLinearColor DangerInk = FLinearColor::FromSRGBColor(FColor(246, 116, 112, 255));
    static const FLinearColor NpcAllyInk = FLinearColor::FromSRGBColor(FColor(102, 224, 148, 255));
    static const FLinearColor EnemyNameInk = FLinearColor::FromSRGBColor(FColor(246, 108, 108, 255));
    static const FLinearColor RateGreenInk  = FLinearColor::FromSRGBColor(FColor(92, 224, 155, 255));
    static const FLinearColor RateBlueInk   = FLinearColor::FromSRGBColor(FColor(107, 180, 248, 255));
    static const FLinearColor RateYellowInk = FLinearColor::FromSRGBColor(FColor(242, 201, 76, 255));
    static const FLinearColor RateRedInk    = FLinearColor::FromSRGBColor(FColor(255, 115, 115, 255));
    static const FLinearColor ChoiceTitleInk = FLinearColor::FromSRGBColor(FColor(240, 242, 245, 255));

    SpeechDefaultTextStyle    = MakeTextStyle(Font(16.f, false), TextPrimary);
    SpeechAppearanceTextStyle = MakeTextStyle(Font(16.f, false), AppearanceInk);
    EventSpeechTextStyle      = MakeTextStyle(Font(14.f, false), TextPrimary);
    EventAppearanceTextStyle  = MakeTextStyle(Font(14.f, false), AppearanceInk);
    TitleDefaultTextStyle     = MakeTextStyle(SemiBoldFont(14.f), ChoiceTitleInk);
    DetailDefaultTextStyle    = MakeTextStyle(Font(12.f, false), TextSecondary);
    MetaDefaultTextStyle      = MakeTextStyle(SemiBoldFont(12.f), HUDGoldLight);
    PillDefaultTextStyle      = MakeTextStyle(Font(12.f, false), TextSecondary);
    BannerDefaultTextStyle    = MakeTextStyle(Font(13.f, false), TextSecondary);

    RichTextStyle = MakeUnique<FSlateStyleSet>(TEXT("ColdSteelDialogueRichText"));
    auto RegisterTier = [&](const TCHAR* Prefix, float Px, const FLinearColor& DefaultCol, bool bDefaultSemiBold, float AccentPx = 0.f)
    {
        const float UseAccentPx = (AccentPx > 0.f) ? AccentPx : Px;
        const FSlateFontInfo BaseFont = bDefaultSemiBold ? SemiBoldFont(Px) : Font(Px, false);
        const FSlateFontInfo AccentFont = SemiBoldFont(UseAccentPx);
        RichTextStyle->Set(FName(*FString::Printf(TEXT("%s.Default"), Prefix)), MakeTextStyle(BaseFont, DefaultCol));
        RichTextStyle->Set(FName(*FString::Printf(TEXT("%s.Str"),     Prefix)), MakeTextStyle(AccentFont, AttrStrength));
        RichTextStyle->Set(FName(*FString::Printf(TEXT("%s.Dex"),     Prefix)), MakeTextStyle(AccentFont, AttrAgility));
        RichTextStyle->Set(FName(*FString::Printf(TEXT("%s.Int"),     Prefix)), MakeTextStyle(AccentFont, AttrIntelligence));
        RichTextStyle->Set(FName(*FString::Printf(TEXT("%s.Con"),     Prefix)), MakeTextStyle(AccentFont, AttrConstitution));
        RichTextStyle->Set(FName(*FString::Printf(TEXT("%s.Wis"),     Prefix)), MakeTextStyle(AccentFont, AttrSpirit));
        RichTextStyle->Set(FName(*FString::Printf(TEXT("%s.Luck"),    Prefix)), MakeTextStyle(AccentFont, AttrLuck));
        RichTextStyle->Set(FName(*FString::Printf(TEXT("%s.Success"), Prefix)), MakeTextStyle(AccentFont, Success));
        RichTextStyle->Set(FName(*FString::Printf(TEXT("%s.Danger"),  Prefix)), MakeTextStyle(AccentFont, DangerInk));
        RichTextStyle->Set(FName(*FString::Printf(TEXT("%s.NpcAlly"), Prefix)), MakeTextStyle(AccentFont, NpcAllyInk));
        RichTextStyle->Set(FName(*FString::Printf(TEXT("%s.EnemyName"), Prefix)), MakeTextStyle(AccentFont, EnemyNameInk));
        RichTextStyle->Set(FName(*FString::Printf(TEXT("%s.Gold"),    Prefix)), MakeTextStyle(AccentFont, HUDGoldLight));
        RichTextStyle->Set(FName(*FString::Printf(TEXT("%s.Muted"),   Prefix)), MakeTextStyle(Font(UseAccentPx, false), TextTertiary));
        RichTextStyle->Set(FName(*FString::Printf(TEXT("%s.Label"),   Prefix)), MakeTextStyle(Font(UseAccentPx, false), TextSecondary));
        RichTextStyle->Set(FName(*FString::Printf(TEXT("%s.RateGreen"),  Prefix)), MakeTextStyle(Font(UseAccentPx, true), RateGreenInk));
        RichTextStyle->Set(FName(*FString::Printf(TEXT("%s.RateBlue"),   Prefix)), MakeTextStyle(Font(UseAccentPx, true), RateBlueInk));
        RichTextStyle->Set(FName(*FString::Printf(TEXT("%s.RateYellow"), Prefix)), MakeTextStyle(Font(UseAccentPx, true), RateYellowInk));
        RichTextStyle->Set(FName(*FString::Printf(TEXT("%s.RateRed"),    Prefix)), MakeTextStyle(Font(UseAccentPx, true), RateRedInk));
    };
    RegisterTier(TEXT("Title"),     14.f,  ChoiceTitleInk, true);
    RegisterTier(TEXT("Detail"),    12.f,  TextSecondary,  false);
    RegisterTier(TEXT("Speech"),    14.f,  TextPrimary,    false);
    RegisterTier(TEXT("NpcSpeech"), 16.f,  TextPrimary,    false);
    RegisterTier(TEXT("Meta"),      12.f,  HUDGoldLight,   true);
    RegisterTier(TEXT("Pill"),      12.f,  TextSecondary,  false, 12.5f);
    RegisterTier(TEXT("Banner"),    13.f,  TextSecondary,  false, 13.f);
}

const FDialogueStyle& Get()
{
    static FDialogueStyle Instance;
    Instance.Initialize();
    return Instance;
}

FLinearColor AttributeCheckColor(EDungeonCheckAttribute Attr)
{
    switch (Attr)
    {
    case EDungeonCheckAttribute::Strength:     return AttrStrength;
    case EDungeonCheckAttribute::Agility:      return AttrAgility;
    case EDungeonCheckAttribute::Intelligence: return AttrIntelligence;
    case EDungeonCheckAttribute::Constitution: return AttrConstitution;
    case EDungeonCheckAttribute::Spirit:       return AttrSpirit;
    case EDungeonCheckAttribute::Luck:         return AttrLuck;
    default:                                   return HUDGoldLight;
    }
}

FLinearColor SuccessRateTierColor(float RatePct)
{
    // Exact Event Timeline progression (Docs/UI/ui-cold-steel-design-system.md §事件进度条):
    // 0% #E5413E (Red) -> 33% #F1C13F (Yellow) -> 66% #418BE7 (Blue) -> 100% #3DC45B (Green),
    // with a clean chroma-preserving bridge across 48%-58% so 50% stays crisp warm gold instead of desaturated grey.
    struct FStop { float P; FColor C; };
    static const FStop Stops[] = {
        { 0.00f, FColor(229,  65,  62) }, // 0%   #E5413E 红
        { 0.33f, FColor(241, 193,  63) }, // 33%  #F1C13F 黄
        { 0.50f, FColor(235, 191,  72) }, // 50%  #EBBF48 暖金（避免黄蓝直插灰区）
        { 0.58f, FColor(116, 174, 240) }, // 58%  #74AEF0 天蓝过渡
        { 0.66f, FColor( 65, 139, 231) }, // 66%  #418BE7 蓝
        { 1.00f, FColor( 61, 196,  91) }  // 100% #3DC45B 绿
    };
    const float P = FMath::Clamp(RatePct / 100.f, 0.f, 1.f);
    for (int32 i = 0; i < UE_ARRAY_COUNT(Stops) - 1; ++i)
    {
        if (P <= Stops[i + 1].P || i == UE_ARRAY_COUNT(Stops) - 2)
        {
            const float Span = Stops[i + 1].P - Stops[i].P;
            const float T = (Span > KINDA_SMALL_NUMBER) ? FMath::Clamp((P - Stops[i].P) / Span, 0.f, 1.f) : 0.f;
            const FColor& A = Stops[i].C;
            const FColor& B = Stops[i + 1].C;
            return FLinearColor::FromSRGBColor(FColor(
                FMath::RoundToInt(FMath::Lerp(float(A.R), float(B.R), T)),
                FMath::RoundToInt(FMath::Lerp(float(A.G), float(B.G), T)),
                FMath::RoundToInt(FMath::Lerp(float(A.B), float(B.B), T)),
                255));
        }
    }
    return FLinearColor::FromSRGBColor(FColor(61, 196, 91, 255));
}

TSharedRef<SWidget> MakePulsingRateText(float RatePct, float FontPx, bool bBold, float PhaseOffsetSec)
{
    return SNew(SColdSteelPulsingRateText)
        .RatePct(RatePct)
        .FontPx(FontPx)
        .bBold(bBold)
        .PhaseOffsetSec(PhaseOffsetSec);
}

FString EscapeRichText(const FString& PlainText)
{
    FString Out;
    Out.Reserve(PlainText.Len() + 16);
    for (TCHAR Ch : PlainText)
    {
        if (Ch == TEXT('&'))       Out += TEXT("&amp;");
        else if (Ch == TEXT('<'))  Out += TEXT("&lt;");
        else if (Ch == TEXT('>'))  Out += TEXT("&gt;");
        else if (Ch == TEXT('"'))  Out += TEXT("&quot;");
        else                       Out.AppendChar(Ch);
    }
    return Out;
}

FString FormatAttributeRichMarkup(
    const FString& PlainText,
    const TCHAR* StylePrefix,
    EDungeonCheckAttribute ContextAttr,
    bool bColorAllAttributeNames)
{
    struct FAttrToken
    {
        EDungeonCheckAttribute Attr;
        const TCHAR* Name;
        const TCHAR* TagSuffix;
    };
    static constexpr FAttrToken Tokens[] = {
        { EDungeonCheckAttribute::Strength,     TEXT("力量"), TEXT("Str")  },
        { EDungeonCheckAttribute::Agility,      TEXT("敏捷"), TEXT("Dex")  },
        { EDungeonCheckAttribute::Intelligence, TEXT("智力"), TEXT("Int")  },
        { EDungeonCheckAttribute::Constitution, TEXT("体质"), TEXT("Con")  },
        { EDungeonCheckAttribute::Spirit,       TEXT("精神"), TEXT("Wis")  },
        { EDungeonCheckAttribute::Luck,         TEXT("幸运"), TEXT("Luck") }
    };

    const int32 Len = PlainText.Len();
    FString Out;
    Out.Reserve(Len + 64);

    auto MatchesAt = [&](int32 Pos, const TCHAR* Literal, int32 LitLen) -> bool
    {
        if (Pos + LitLen > Len) return false;
        return FCString::Strncmp(*PlainText + Pos, Literal, LitLen) == 0;
    };

    int32 i = 0;
    while (i < Len)
    {
        // 1) Explicit status tags
        if (MatchesAt(i, TEXT("【判定成功】"), 6) || MatchesAt(i, TEXT("【检定成功】"), 6))
        {
            const FString Span = PlainText.Mid(i, 6);
            Out += FString::Printf(TEXT("<%s.Success>%s</>"), StylePrefix, *Span);
            i += 6;
            continue;
        }
        if (MatchesAt(i, TEXT("【判定失败】"), 6) || MatchesAt(i, TEXT("【检定失败】"), 6))
        {
            const FString Span = PlainText.Mid(i, 6);
            Out += FString::Printf(TEXT("<%s.Danger>%s</>"), StylePrefix, *Span);
            i += 6;
            continue;
        }

        // 2) Attribute check phrases ("<属性>判定" / "<属性>检定") and context-scoped attribute words
        bool bMatchedAttr = false;
        for (const FAttrToken& Tok : Tokens)
        {
            if (MatchesAt(i, Tok.Name, 2))
            {
                const bool bExplicitCheckPhrase = MatchesAt(i + 2, TEXT("判定"), 2) || MatchesAt(i + 2, TEXT("检定"), 2);
                if (bExplicitCheckPhrase)
                {
                    const FString Span = PlainText.Mid(i, 4);
                    Out += FString::Printf(TEXT("<%s.%s>%s</>"), StylePrefix, Tok.TagSuffix, *Span);
                    i += 4;
                    bMatchedAttr = true;
                    break;
                }
                if (bColorAllAttributeNames || (ContextAttr != EDungeonCheckAttribute::None && ContextAttr == Tok.Attr))
                {
                    Out += FString::Printf(TEXT("<%s.%s>%s</>"), StylePrefix, Tok.TagSuffix, Tok.Name);
                    i += 2;
                    bMatchedAttr = true;
                    break;
                }
            }
        }
        if (bMatchedAttr) continue;

        const TCHAR Ch = PlainText[i++];
        if (Ch == TEXT('&'))       Out += TEXT("&amp;");
        else if (Ch == TEXT('<'))  Out += TEXT("&lt;");
        else if (Ch == TEXT('>'))  Out += TEXT("&gt;");
        else if (Ch == TEXT('"'))  Out += TEXT("&quot;");
        else                       Out.AppendChar(Ch);
    }
    return Out;
}

FString FormatDialogueSpeechMarkup(
    const FString& FullPlainText,
    int32 VisibleCodeUnits,
    const TCHAR* StylePrefix,
    bool bHighlightDungeonChecks)
{
    const int32 FullLen = FullPlainText.Len();
    const int32 Limit = (VisibleCodeUnits < 0 || VisibleCodeUnits > FullLen) ? FullLen : VisibleCodeUnits;
    if (Limit <= 0) return FString();

    struct FEntityToken
    {
        const TCHAR* Word;
        int32 WordLen;
        const TCHAR* TagSuffix;
        bool bSkipInsideQuotes;
    };

    // Ordered longest-first per semantic family so titled names match cleanly before short names,
    // and corrupted/enemy variants match before friendly names.
    static constexpr FEntityToken EntityTokens[] = {
        // Enemy monster names (Crimson Red)
        { TEXT("刚被侵蚀的研究员"), 8, TEXT("EnemyName"), false },
        { TEXT("发狂的提灯观者"),   7, TEXT("EnemyName"), false },
        { TEXT("枯枝兜帽剪刀怪"),   7, TEXT("EnemyName"), false },
        { TEXT("侵蚀魔法师·帕维尔"), 9, TEXT("EnemyName"), false },
        { TEXT("侵蚀骑士·安娜"),    7, TEXT("EnemyName"), false },
        { TEXT("魔眼菌丝树精"),     6, TEXT("EnemyName"), false },
        { TEXT("千唇聆渊者"),       5, TEXT("EnemyName"), false },
        { TEXT("祭师守卫"),         4, TEXT("EnemyName"), false },
        { TEXT("提灯观者"),         4, TEXT("EnemyName"), false },
        { TEXT("无眼观者"),         4, TEXT("EnemyName"), false },
        { TEXT("锁链观者"),         4, TEXT("EnemyName"), false },
        { TEXT("提灯畸偶"),         4, TEXT("EnemyName"), false },
        { TEXT("持烛魔偶"),         4, TEXT("EnemyName"), false },
        { TEXT("魔晶构造体"),       5, TEXT("EnemyName"), false },
        { TEXT("结晶构造体"),       5, TEXT("EnemyName"), false },
        { TEXT("魔晶方尖碑"),       5, TEXT("EnemyName"), false },
        { TEXT("十字镐矿工"),       5, TEXT("EnemyName"), false },
        { TEXT("发狂的矿工"),       5, TEXT("EnemyName"), false },
        { TEXT("伏击的矿工"),       5, TEXT("EnemyName"), false },
        { TEXT("侵蚀魔法师"),       5, TEXT("EnemyName"), false },
        { TEXT("深渊鸣母"),         4, TEXT("EnemyName"), false },
        { TEXT("拟态魔晶"),         4, TEXT("EnemyName"), false },
        { TEXT("绞骸铁魔"),         4, TEXT("EnemyName"), false },
        { TEXT("共生心脏"),         4, TEXT("EnemyName"), false },
        { TEXT("侵蚀骑士"),         4, TEXT("EnemyName"), false },
        { TEXT("提灯矿工"),         4, TEXT("EnemyName"), false },
        { TEXT("爆破专家"),         4, TEXT("EnemyName"), false },
        { TEXT("爆破矿工"),         4, TEXT("EnemyName"), false },
        { TEXT("晶蚀矿工"),         4, TEXT("EnemyName"), false },
        { TEXT("矿工工头"),         4, TEXT("EnemyName"), false },
        { TEXT("矿工僵尸"),         4, TEXT("EnemyName"), false },
        { TEXT("毒液僵尸"),         4, TEXT("EnemyName"), false },
        { TEXT("晶矿蜘蛛"),         4, TEXT("EnemyName"), false },
        { TEXT("矿石蜘蛛"),         4, TEXT("EnemyName"), false },
        { TEXT("魔晶学者"),         4, TEXT("EnemyName"), false },
        { TEXT("撑梁怪"),           3, TEXT("EnemyName"), false },
        { TEXT("锤矿工"),           3, TEXT("EnemyName"), false },
        { TEXT("宝箱蛇"),           3, TEXT("EnemyName"), false },
        { TEXT("感染犬"),           3, TEXT("EnemyName"), false },
        { TEXT("感染者"),           3, TEXT("EnemyName"), false },
        { TEXT("毒巫"),             2, TEXT("EnemyName"), false },
        { TEXT("巫婆"),             2, TEXT("EnemyName"), false },
        { TEXT("手脑"),             2, TEXT("EnemyName"), false },
        { TEXT("巨手"),             2, TEXT("EnemyName"), false },

        // Friendly NPC names (Emerald Green)
        { TEXT("马厩管理员·珀金斯"), 9, TEXT("NpcAlly"), false },
        { TEXT("工坊工匠·劳伦斯"),   8, TEXT("NpcAlly"), false },
        { TEXT("魔法师·帕维尔"),     7, TEXT("NpcAlly"), false },
        { TEXT("魔法师帕维尔"),      6, TEXT("NpcAlly"), false },
        { TEXT("铁匠·福克斯"),       6, TEXT("NpcAlly"), false },
        { TEXT("木匠·劳伦斯"),       6, TEXT("NpcAlly"), false },
        { TEXT("骑士·安娜"),         5, TEXT("NpcAlly"), false },
        { TEXT("精灵大法师"),        5, TEXT("NpcAlly"), false },
        { TEXT("天文台科学家"),      6, TEXT("NpcAlly"), true  },
        { TEXT("骑士安娜"),          4, TEXT("NpcAlly"), false },
        { TEXT("福克斯大叔"),        5, TEXT("NpcAlly"), false },
        { TEXT("教堂修女"),          4, TEXT("NpcAlly"), true  },
        { TEXT("精灵学徒"),          4, TEXT("NpcAlly"), true  },
        { TEXT("劳伦斯"),            3, TEXT("NpcAlly"), false },
        { TEXT("福克斯"),            3, TEXT("NpcAlly"), false },
        { TEXT("珀金斯"),            3, TEXT("NpcAlly"), false },
        { TEXT("帕维尔"),            3, TEXT("NpcAlly"), false },
        { TEXT("安娜"),              2, TEXT("NpcAlly"), false },
        { TEXT("修女"),              2, TEXT("NpcAlly"), true  }
    };

    struct FAttrToken
    {
        const TCHAR* Name;
        const TCHAR* TagSuffix;
    };
    static constexpr FAttrToken AttrTokens[] = {
        { TEXT("力量"), TEXT("Str")  },
        { TEXT("敏捷"), TEXT("Dex")  },
        { TEXT("智力"), TEXT("Int")  },
        { TEXT("体质"), TEXT("Con")  },
        { TEXT("精神"), TEXT("Wis")  },
        { TEXT("幸运"), TEXT("Luck") }
    };

    auto MatchesAt = [&](int32 Pos, const TCHAR* Literal, int32 LitLen) -> bool
    {
        if (Pos + LitLen > FullLen) return false;
        return FCString::Strncmp(*FullPlainText + Pos, Literal, LitLen) == 0;
    };

    auto AppendEscapedSlice = [](FString& Dst, const FString& Src, int32 Start, int32 Count)
    {
        for (int32 k = Start; k < Start + Count; ++k)
        {
            const TCHAR Ch = Src[k];
            if (Ch == TEXT('&'))       Dst += TEXT("&amp;");
            else if (Ch == TEXT('<'))  Dst += TEXT("&lt;");
            else if (Ch == TEXT('>'))  Dst += TEXT("&gt;");
            else if (Ch == TEXT('"'))  Dst += TEXT("&quot;");
            else                       Dst.AppendChar(Ch);
        }
    };

    FString Out;
    Out.Reserve(Limit + 96);

    int32 QuoteDepth = 0;
    int32 i = 0;
    while (i < Limit)
    {
        const TCHAR CurCh = FullPlainText[i];
        if (CurCh == TEXT('「') || CurCh == TEXT('《'))
        {
            ++QuoteDepth;
            Out.AppendChar(CurCh);
            ++i;
            continue;
        }
        if ((CurCh == TEXT('」') || CurCh == TEXT('》')) && QuoteDepth > 0)
        {
            --QuoteDepth;
            Out.AppendChar(CurCh);
            ++i;
            continue;
        }

        // 1) Optional dungeon attribute check tags when enabled
        if (bHighlightDungeonChecks)
        {
            if (MatchesAt(i, TEXT("【判定成功】"), 6) || MatchesAt(i, TEXT("【检定成功】"), 6))
            {
                const int32 VisLen = FMath::Min(6, Limit - i);
                Out += FString::Printf(TEXT("<%s.Success>"), StylePrefix);
                AppendEscapedSlice(Out, FullPlainText, i, VisLen);
                Out += TEXT("</>");
                i += VisLen;
                continue;
            }
            if (MatchesAt(i, TEXT("【判定失败】"), 6) || MatchesAt(i, TEXT("【检定失败】"), 6))
            {
                const int32 VisLen = FMath::Min(6, Limit - i);
                Out += FString::Printf(TEXT("<%s.Danger>"), StylePrefix);
                AppendEscapedSlice(Out, FullPlainText, i, VisLen);
                Out += TEXT("</>");
                i += VisLen;
                continue;
            }
            bool bMatchedAttr = false;
            for (const FAttrToken& Tok : AttrTokens)
            {
                if (MatchesAt(i, Tok.Name, 2) && (MatchesAt(i + 2, TEXT("判定"), 2) || MatchesAt(i + 2, TEXT("检定"), 2)))
                {
                    const int32 VisLen = FMath::Min(4, Limit - i);
                    Out += FString::Printf(TEXT("<%s.%s>"), StylePrefix, Tok.TagSuffix);
                    AppendEscapedSlice(Out, FullPlainText, i, VisLen);
                    Out += TEXT("</>");
                    i += VisLen;
                    bMatchedAttr = true;
                    break;
                }
            }
            if (bMatchedAttr) continue;
        }

        // 2) Friendly NPC (Green) & Enemy Monster (Red) semantic entity highlighting
        bool bMatchedEntity = false;
        for (const FEntityToken& Tok : EntityTokens)
        {
            if (Tok.bSkipInsideQuotes && QuoteDepth > 0) continue;
            if (!MatchesAt(i, Tok.Word, Tok.WordLen)) continue;
            // Guard place-name compounds like "巫婆小屋" so location names stay neutral.
            if (Tok.WordLen == 2 && FCString::Strncmp(Tok.Word, TEXT("巫婆"), 2) == 0 && MatchesAt(i + 2, TEXT("小屋"), 2))
            {
                continue;
            }
            const int32 VisLen = FMath::Min(Tok.WordLen, Limit - i);
            Out += FString::Printf(TEXT("<%s.%s>"), StylePrefix, Tok.TagSuffix);
            AppendEscapedSlice(Out, FullPlainText, i, VisLen);
            Out += TEXT("</>");
            i += VisLen;
            bMatchedEntity = true;
            break;
        }
        if (bMatchedEntity) continue;

        AppendEscapedSlice(Out, FullPlainText, i, 1);
        ++i;
    }
    return Out;
}

FString FormatMetaOutcomeMarkup(const FString& PlainText, bool bIsDanger)
{
    const FString Escaped = EscapeRichText(PlainText);
    if (PlainText.StartsWith(TEXT("判定成功")) || PlainText.StartsWith(TEXT("检定成功")))
    {
        const FString Lead = EscapeRichText(PlainText.Left(4));
        const FString Rest = EscapeRichText(PlainText.Mid(4));
        return FString::Printf(TEXT("<Meta.Success>%s</><Meta.Gold>%s</>"), *Lead, *Rest);
    }
    if (PlainText.StartsWith(TEXT("判定失败")) || PlainText.StartsWith(TEXT("检定失败")))
    {
        const FString Rest = EscapeRichText(PlainText.Mid(4));
        const FString Lead = EscapeRichText(PlainText.Left(4));
        return FString::Printf(TEXT("<Meta.Danger>%s%s</>"), *Lead, *Rest);
    }
    return FString::Printf(TEXT("<Meta.%s>%s</>"), bIsDanger ? TEXT("Danger") : TEXT("Gold"), *Escaped);
}

TSharedRef<SWidget> MakeCheckResultBanner(const FDungeonParsedCheckHeader& Header)
{
    const FDialogueStyle& Style = Get();
    const FLinearColor StatusAccent = Header.bSuccess ? Success : CrimsonAccent;
    const FLinearColor StatusTextCol = Header.bSuccess ? Success : FLinearColor::FromSRGBColor(FColor(255, 134, 130, 255));
    const FLinearColor AttrCol = AttributeCheckColor(Header.Attribute);
    const FString AttrName = Header.AttrName.IsEmpty()
        ? DungeonAttributeCheck::GetAttributeDisplayName(Header.Attribute)
        : Header.AttrName;

    auto AttrTagFor = [](EDungeonCheckAttribute Attr) -> const TCHAR*
    {
        switch (Attr)
        {
        case EDungeonCheckAttribute::Strength:     return TEXT("Str");
        case EDungeonCheckAttribute::Agility:      return TEXT("Dex");
        case EDungeonCheckAttribute::Intelligence: return TEXT("Int");
        case EDungeonCheckAttribute::Constitution: return TEXT("Con");
        case EDungeonCheckAttribute::Spirit:       return TEXT("Wis");
        case EDungeonCheckAttribute::Luck:         return TEXT("Luck");
        default:                                   return TEXT("Gold");
        }
    };

    // Plain-Chinese intuitive outcome phrasing instead of cryptic roll-under numbers (RollPct < FinalRatePct).
    const TCHAR* OutcomePhrase = TEXT("顺利通过");
    if (Header.bSuccess)
    {
        if (Header.RollPct <= Header.FinalRatePct * 0.35)
        {
            OutcomePhrase = TEXT("轻松通过");
        }
        else if (Header.RollPct >= Header.FinalRatePct - 8.0)
        {
            OutcomePhrase = TEXT("惊险通过");
        }
        else
        {
            OutcomePhrase = TEXT("顺利通过");
        }
    }
    else
    {
        OutcomePhrase = (Header.RollPct <= Header.FinalRatePct + 8.0) ? TEXT("仅差一线") : TEXT("未能通过");
    }

    const FString BonusPart = !Header.BonusNote.IsEmpty()
        ? FString::Printf(TEXT(" <Banner.Gold>(%s)</>"), *EscapeRichText(Header.BonusNote))
        : FString();
    const FString RightPrefixMarkup = FString::Printf(
        TEXT("<Banner.%s>%s %d</>%s<Banner.Muted>  ·  </><Banner.Label>成功率 </>"),
        AttrTagFor(Header.Attribute),
        *EscapeRichText(AttrName),
        Header.AttrPoints,
        *BonusPart);
    const FString RightSuffixMarkup = FString::Printf(
        TEXT("<Banner.Muted>  ·  </><Banner.%s>%s</>"),
        Header.bSuccess ? TEXT("Success") : TEXT("Danger"),
        OutcomePhrase);

    // Single uniform 36px bar height & single-family NotoSansSC 13px runs guarantee 0.0px horizontal baseline alignment.
    auto RightMetricsRow = SNew(SHorizontalBox)
        + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
        [
            SNew(SRichTextBlock)
            .Text(FText::FromString(RightPrefixMarkup))
            .TextStyle(&Style.BannerDefaultTextStyle)
            .DecoratorStyleSet(Style.RichTextStyle.Get())
            .AutoWrapText(false)
        ]
        + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(3.f, 0.f, 2.f, 0.f)
        [
            MakePulsingRateText(static_cast<float>(Header.FinalRatePct), 13.f, true, 0.55f)
        ]
        + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
        [
            SNew(SRichTextBlock)
            .Text(FText::FromString(RightSuffixMarkup))
            .TextStyle(&Style.BannerDefaultTextStyle)
            .DecoratorStyleSet(Style.RichTextStyle.Get())
            .AutoWrapText(false)
        ];

    auto BannerRow = SNew(SHorizontalBox)
        + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Fill)
        [
            SNew(SBox).WidthOverride(3.f)[Rule(StatusAccent)]
        ]
        + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(10.f, 0.f, 8.f, 0.f)
        [
            SNew(SBox).HeightOverride(22.f)
            [
                SNew(SBorder)
                .BorderImage(Header.bSuccess ? &Style.BadgeSuccessBrush : &Style.BadgeCrimsonBrush)
                .Padding(FMargin(8.f, 0.f))
                .HAlign(HAlign_Center)
                .VAlign(VAlign_Center)
                [
                    SNew(STextBlock)
                    .Text(FText::FromString(Header.bSuccess ? TEXT("判定成功") : TEXT("判定失败")))
                    .Font(SemiBoldFont(12.f))
                    .ColorAndOpacity(StatusTextCol)
                    .AutoWrapText(false)
                ]
            ]
        ]
        + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(2.f, 0.f, 10.f, 0.f)
        [
            SNew(STextBlock)
            .Text(FText::FromString(FString::Printf(TEXT("%s判定"), *AttrName)))
            .Font(SemiBoldFont(13.f))
            .ColorAndOpacity(AttrCol)
            .AutoWrapText(false)
        ]
        + SHorizontalBox::Slot().FillWidth(1.f)[SNew(SSpacer)]
        + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(8.f, 0.f, 12.f, 0.f)
        [
            RightMetricsRow
        ];

    return SNew(SBox)
        .HeightOverride(36.f)
        [
            SNew(SBorder)
            .BorderImage(Header.bSuccess ? &Style.CheckBannerSuccessBrush : &Style.CheckBannerFailBrush)
            .Clipping(EWidgetClipping::ClipToBounds)
            .Padding(0)
            [BannerRow]
        ];
}

FSlateFontInfo Font(float Px, bool bBold)
{
    return TextFont(Px * 0.75f, bBold ? ETextWeight::Bold : ETextWeight::Regular);
}

FSlateFontInfo SemiBoldFont(float Px)
{
    return TextFont(Px * 0.75f, ETextWeight::SemiBold);
}

FSlateFontInfo MonoFont(float Px, bool bBold)
{
    return NumberFont(Px * 0.75f, bBold);
}

TSharedRef<STextBlock> Label(const FString& Value, float Px, const FLinearColor& Color,
    bool bEmphasized, bool bWrap, float LineHeight)
{
    return SNew(STextBlock)
        .Text(FText::FromString(Value))
        .Font(bEmphasized ? SemiBoldFont(Px) : Font(Px, false))
        .ColorAndOpacity(Color)
        .AutoWrapText(bWrap)
        .LineHeightPercentage(bWrap ? LineHeight : 1.f);
}

TSharedRef<SWidget> Rule(const FLinearColor& Color)
{
    return SNew(SBorder)
        .BorderImage(FCoreStyle::Get().GetBrush("WhiteBrush"))
        .BorderBackgroundColor(Color)
        .Padding(0)
        .Visibility(EVisibility::HitTestInvisible);
}

static float GetCompactScale(const FVector2D& Size)
{
    return Size.X > 0.f && Size.Y > 0.f
        ? FMath::Min3(1.f, float(Size.X / 640.f), float(Size.Y / 420.f)) : 1.f;
}

FDialogueShellMetrics ComputeShellMetrics(const FVector2D& ViewportSize, EDialogueLayout Layout)
{
    const float ViewW = ViewportSize.X > 100.f ? float(ViewportSize.X) : 1440.f;
    const float ViewH = ViewportSize.Y > 100.f ? float(ViewportSize.Y) : 900.f;

    FDialogueShellMetrics M;
    if (Layout == EDialogueLayout::CompactEvent)
    {
        // Match the pre-expansion card. On tiny viewports SDPIScaler already scales the whole shell.
        const float Scale = GetCompactScale(FVector2D(ViewW, ViewH));
        const float W = ViewW / Scale;
        const float H = ViewH / Scale;
        M.CardWidth = FMath::Min(W - 24.f, FMath::Clamp(W * 0.54f, 680.f, 860.f));
        M.MinHeight = 0.f;
        M.MaxHeight = FMath::Clamp(H * 0.44f, 300.f, 410.f);
        M.BottomPadding = H < 640.f ? 12.f : 24.f;
        M.InnerContentWidth = M.CardWidth - EventHorizontalPadding * 2.f;
        return M;
    }

    if (ViewW < 880.f)
    {
        M.CardWidth = FMath::Max(320.f, ViewW - 24.f);
    }
    else
    {
        M.CardWidth = FMath::Min(ViewW - 32.f, FMath::Clamp(ViewW * 0.62f, 820.f, 1080.f));
    }

    const float RawMaxH = FMath::Clamp(ViewH * 0.64f, 360.f, 580.f);
    M.MaxHeight = FMath::Min(FMath::Max(260.f, ViewH - 44.f), RawMaxH);
    const float RawMinH = Layout == EDialogueLayout::TallNpc
        ? FMath::Clamp(ViewH * 0.25f, 220.f, 300.f)
        : FMath::Clamp(ViewH * 0.20f, 184.f, 244.f);
    M.MinHeight = FMath::Min(RawMinH, M.MaxHeight);
    M.BottomPadding = (ViewH < 640.f) ? 12.f : 24.f;
    M.InnerContentWidth = FMath::Max(260.f, M.CardWidth - CardHorizontalPadding * 2.f);
    return M;
}

FDialogueShellMetrics ComputeShellMetricsFor(const UUserWidget* Widget, EDialogueLayout Layout)
{
    const FVector2D Size = Widget ? UWidgetLayoutLibrary::GetViewportSize(const_cast<UUserWidget*>(Widget)) : FVector2D(1920.f, 1080.f);
    return ComputeShellMetrics(Size, Layout);
}

TSharedRef<SWidget> MakeBottomScrim()
{
    return SNew(SDialogueBottomScrim);
}

TSharedRef<SWidget> MakeCardChrome(TSharedRef<SWidget> InnerContent, EDialogueAccent CardAccent)
{
    const FDialogueStyle& Style = Get();
    const FSlateBrush* OuterBrush = (CardAccent == EDialogueAccent::Crimson) ? &Style.CrimsonGlassBrush : &Style.GlassBrush;
    return SNew(SOverlay)
        .Clipping(EWidgetClipping::ClipToBounds)
        + SOverlay::Slot()
        [
            SNew(SBackgroundBlur)
            .BlurStrength(GlassBlurStrength)
            .BlurRadius(GlassBlurRadius)
            .CornerRadius(FVector4(PanelRadius))
            .LowQualityFallbackBrush(&Style.FallbackBrush)
            [
                SNew(SBorder)
                .BorderImage(OuterBrush)
                .Clipping(EWidgetClipping::ClipToBounds)
                .Padding(0)
                [InnerContent]
            ]
        ]
        + SOverlay::Slot()
        [
            SNew(SDialogueCornerOrnament).Accent(CardAccent)
        ];
}

FDialogueShellHandles WrapDialogueShell(const UUserWidget* OwnerWidget, const FDialogueShellSpec& Spec)
{
    const FDialogueStyle& Style = Get();
    const EDialogueLayout Layout = Spec.Layout;
    const bool bEvent = Layout == EDialogueLayout::CompactEvent;
    const bool bCrimson = (Spec.Accent == EDialogueAccent::Crimson);
    const FLinearColor BarColor = bCrimson ? CrimsonAccent : HUDGold;
    const FLinearColor TitleColor = bCrimson ? CrimsonAccentLight : HUDGoldLight;

    FDialogueShellHandles Out;

    auto HeaderRow = SNew(SHorizontalBox)
        + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0.f, 0.f, 10.f, 0.f)
        [SNew(SBox).WidthOverride(3.f).HeightOverride(18.f)[Rule(BarColor)]]
        + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
        [
            SNew(STextBlock)
            .Text(FText::FromString(Spec.DisplayName))
            .Font(bEvent ? SemiBoldFont(16.f) : Font(20.f, true))
            .ColorAndOpacity(TitleColor)
            .AutoWrapText(false)
        ]
        + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(10.f, 2.f, 0.f, 0.f)
        [
            SNew(STextBlock)
            .Text(FText::FromString(Spec.RoleTag))
            .Font(Font(12.f, false))
            .ColorAndOpacity(bCrimson ? FLinearColor(CrimsonAccentLight.R, CrimsonAccentLight.G, CrimsonAccentLight.B, 0.78f) : TextTertiary)
            .AutoWrapText(false)
        ];

    if (!Spec.Breadcrumb.IsEmpty())
    {
        HeaderRow->AddSlot().FillWidth(1.f).VAlign(VAlign_Center).Padding(10.f, 2.f, 10.f, 0.f)
        [
            SNew(STextBlock)
            .Text(FText::FromString(Spec.Breadcrumb))
            .Font(Font(12.f, false))
            .ColorAndOpacity(FLinearColor(HUDGoldLight.R, HUDGoldLight.G, HUDGoldLight.B, 0.78f))
            .OverflowPolicy(ETextOverflowPolicy::Ellipsis)
        ];
    }
    else
    {
        HeaderRow->AddSlot().FillWidth(1.f)[SNew(SSpacer)];
    }

    HeaderRow->AddSlot().AutoWidth().VAlign(VAlign_Center).Padding(0.f, 2.f, Spec.bShowHeaderExit ? 12.f : 0.f, 0.f)
    [
        SAssignNew(Out.CounterText, STextBlock)
        .Font(MonoFont(12.f, false))
        .ColorAndOpacity(TextTertiary)
        .AutoWrapText(false)
        .Visibility(EVisibility::Collapsed)
    ];

    if (Spec.bShowHeaderExit)
    {
        HeaderRow->AddSlot().AutoWidth().VAlign(VAlign_Center)
        [
            MakeHeaderButton(TEXT("离开"), TEXT("Esc"), Spec.OnHeaderExit)
        ];
    }

    auto CardInner = SNew(SVerticalBox)
        + SVerticalBox::Slot().AutoHeight()
        [
            SNew(SBorder)
            .BorderImage(&Style.HeaderBrush)
            .Padding(bEvent ? FMargin(EventHorizontalPadding, 5.f) : FMargin(CardHorizontalPadding, 9.f, 20.f, 8.f))
            [HeaderRow]
        ]
        + SVerticalBox::Slot().AutoHeight()
        [
            SNew(SBox).HeightOverride(1.f)
            [Rule(bCrimson ? FLinearColor(CrimsonAccent.R, CrimsonAccent.G, CrimsonAccent.B, 0.34f) : Border)]
        ]
        + SVerticalBox::Slot().FillHeight(1.f)
        .Padding(bEvent ? FMargin(EventHorizontalPadding, 4.f, EventHorizontalPadding, 6.f)
                        : FMargin(CardHorizontalPadding, 10.f, CardHorizontalPadding, 12.f))
        [
            SAssignNew(Out.ContentHost, SBox)
            .Clipping(EWidgetClipping::ClipToBounds)
            [Spec.Body ? Spec.Body.ToSharedRef() : SNullWidget::NullWidget]
        ];

    const TWeakObjectPtr<const UUserWidget> WeakOwner(OwnerWidget);

    TSharedRef<SWidget> FloatingCard = SAssignNew(Out.CardAnimHost, SBox)
        .Clipping(EWidgetClipping::ClipToBounds)
        .WidthOverride_Lambda([WeakOwner, Layout]
        {
            return FOptionalSize(ComputeShellMetricsFor(WeakOwner.Get(), Layout).CardWidth);
        })
        .MinDesiredHeight_Lambda([WeakOwner, Layout]
        {
            return FOptionalSize(ComputeShellMetricsFor(WeakOwner.Get(), Layout).MinHeight);
        })
        .MaxDesiredHeight_Lambda([WeakOwner, Layout]
        {
            return FOptionalSize(ComputeShellMetricsFor(WeakOwner.Get(), Layout).MaxHeight);
        })
        [
            MakeCardChrome(CardInner, Spec.Accent)
        ];

    if (Spec.bAnimApplied && Spec.InitialOpenAnim >= 1.f)
    {
        Out.CardAnimHost->SetRenderOpacity(1.f);
        Out.CardAnimHost->SetRenderTransform(FSlateRenderTransform());
    }
    else
    {
        const float Ease = ColdSteelUI::EaseSmooth(Spec.InitialOpenAnim);
        Out.CardAnimHost->SetRenderOpacity(Ease);
        Out.CardAnimHost->SetRenderTransform(FSlateRenderTransform(FVector2D(0.f, (1.f - Ease) * 18.f)));
    }

    Out.Root = SNew(SDPIScaler).DPIScale_Lambda([WeakOwner]
    {
        const UUserWidget* Widget = WeakOwner.Get();
        if (!Widget) return 1.f;
        const FVector2D Size = UWidgetLayoutLibrary::GetViewportSize(const_cast<UUserWidget*>(Widget));
        return GetCompactScale(Size) / FMath::Max(0.1f, PixelScale(Widget));
    })
    [
        SNew(SOverlay).Visibility(EVisibility::Visible)
        + SOverlay::Slot()[MakeBottomScrim()]
        + SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Bottom)
        .Padding(TAttribute<FMargin>::CreateLambda([WeakOwner, Layout]
        {
            const float BottomPad = ComputeShellMetricsFor(WeakOwner.Get(), Layout).BottomPadding;
            return FMargin(12.f, 0.f, 12.f, BottomPad);
        }))
        [FloatingCard]
    ];

    return Out;
}

TSharedRef<SWidget> MakeBoundedChoiceDeck(
    TSharedRef<SWidget> ChoiceContent,
    const UUserWidget* OwnerWidget,
    EDialogueLayout Layout,
    bool bShowTopRule)
{
    const TWeakObjectPtr<const UUserWidget> WeakOwner(OwnerWidget);
    TSharedRef<SScrollBox> BoundedScroll = ColdSteelUI::ApplyGoldScroll(
        SNew(SScrollBox)
        .Style(&ColdSteelUI::GoldScrollBoxStyle())
        .AllowOverscroll(EAllowOverscroll::No)
        .ConsumeMouseWheel(EConsumeMouseWheel::WhenScrollingPossible)
        + SScrollBox::Slot().Padding(FMargin(0.f, 0.f, 2.f, 0.f))
        [ChoiceContent],
        FVector2D(5.f, 5.f), FMargin(4.f, 0.f, 0.f, 0.f), false);

    auto DeckCol = SNew(SVerticalBox);
    if (bShowTopRule)
    {
        DeckCol->AddSlot().AutoHeight().Padding(0.f, 0.f, 0.f, Layout == EDialogueLayout::CompactEvent ? EventChoiceGap : 7.f)
        [
            SNew(SBox).HeightOverride(1.f)[Rule(Gray(222, 30))]
        ];
    }
    DeckCol->AddSlot().AutoHeight()
    [
        SNew(SBox)
        .Clipping(EWidgetClipping::ClipToBounds)
        .MaxDesiredHeight_Lambda([WeakOwner, Layout]
        {
            if (Layout == EDialogueLayout::CompactEvent)
            {
                // Leave room for Slate's scroll panel insets so four full rows don't trigger a 1px scroll.
                return FOptionalSize(4.f * RichChoiceHeight + 3.f * EventChoiceGap + 2.f);
            }
            const FDialogueShellMetrics M = ComputeShellMetricsFor(WeakOwner.Get(), Layout);
            return FOptionalSize(FMath::Clamp(M.MaxHeight * 0.56f, 168.f, 324.f));
        })
        [BoundedScroll]
    ];
    return DeckCol;
}

float EstimateCompactChoiceMinWidth(const FString& LabelText, const FString& TrailingTag, bool bHasShortcut, bool bHasStar)
{
    auto MeasureApprox = [](const FString& Str, float CjkPx, float AsciiPx) -> float
    {
        float W = 0.f;
        for (TCHAR Ch : Str)
        {
            W += (Ch > 127) ? CjkPx : AsciiPx;
        }
        return W;
    };

    float Width = 28.f; // left bar + horizontal margins
    if (bHasShortcut) Width += 32.f;
    if (bHasStar) Width += 18.f;
    Width += MeasureApprox(LabelText, 14.5f, 8.f);
    if (!TrailingTag.IsEmpty())
    {
        Width += 18.f + FMath::Min(164.f, MeasureApprox(TrailingTag, 12.5f, 7.f));
    }
    return FMath::Clamp(Width, 164.f, 430.f);
}

TSharedRef<SWidget> MakeAdaptiveChoiceGrid(
    const TArray<TSharedRef<SButton>>& Buttons,
    float MinSlotWidth,
    int32 MaxColumns,
    TAttribute<float> AvailableWidthHint,
    float MinSlotHeight,
    FVector2D SlotGap,
    bool bStretchShortRow)
{
    if (Buttons.IsEmpty()) return SNew(SSpacer);

    return SNew(SColdSteelAdaptiveGrid, Buttons)
        .MinSlotWidth(MinSlotWidth)
        .MinSlotHeight(MinSlotHeight)
        .MaxColumns(MaxColumns)
        .SlotGap(SlotGap)
        .AvailableWidthHint(MoveTemp(AvailableWidthHint))
        .bStretchShortRow(bStretchShortRow);
}

TSharedRef<SButton> MakeChoiceButton(
    ColdSteelNpcDialogue::ENpcActionTone Tone,
    TSharedRef<STextBlock> Caption,
    const FString& Shortcut,
    TFunction<void()> OnClick,
    bool bShortcutLeft,
    bool bShowStarGlyph,
    const FString& TrailingTag,
    bool bTrailingTagGold)
{
    using ColdSteelNpcDialogue::ENpcActionTone;
    const FDialogueStyle& Style = Get();

    const FButtonStyle* ButtonStylePtr = &Style.StandardAction;
    if (Tone == ENpcActionTone::QuestHighlight) ButtonStylePtr = &Style.QuestAction;
    else if (Tone == ENpcActionTone::Completed) ButtonStylePtr = &Style.CompletedAction;
    else if (Tone == ENpcActionTone::Quiet) ButtonStylePtr = &Style.QuietAction;

    auto Button = SNew(SButton)
        .ButtonStyle(ButtonStylePtr)
        .Clipping(EWidgetClipping::ClipToBounds)
        .HAlign(HAlign_Fill)
        .VAlign(VAlign_Center)
        .ContentPadding(0)
        .OnClicked_Lambda([Click = MoveTemp(OnClick)]
        {
            if (Click) Click();
            return FReply::Handled();
        });

    Button->SetOnMouseDoubleClick(FPointerEventHandler::CreateLambda([](const FGeometry&, const FPointerEvent& Event)
    {
        return Event.GetEffectingButton() == EKeys::LeftMouseButton ? FReply::Handled() : FReply::Unhandled();
    }));

    const bool bQuestGold = Tone == ENpcActionTone::QuestHighlight;
    const bool bShowLeftBar = Tone != ENpcActionTone::Quiet;
    const FSlateBrush* KeycapBrush = bQuestGold ? &Style.KeycapGoldBrush : &Style.KeycapNeutralBrush;
    const FLinearColor KeycapTextCol = bQuestGold ? HUDGoldLight : TextSecondary;
    const TWeakPtr<SButton> WeakButton = Button;

    auto Row = SNew(SHorizontalBox);
    if (bShowLeftBar)
    {
        Row->AddSlot().AutoWidth().VAlign(VAlign_Fill).Padding(2.f, 7.f, 0.f, 7.f)
        [
            SNew(SBox).WidthOverride(2.f)
            .Visibility_Lambda([WeakButton, bQuestGold]
            {
                const auto Target = WeakButton.Pin();
                if (!Target || !Target->IsEnabled()) return EVisibility::Hidden;
                return (Target->HasAnyUserFocus() || Target->IsHovered() || bQuestGold)
                    ? EVisibility::HitTestInvisible : EVisibility::Hidden;
            })
            [Rule(bQuestGold ? HUDGoldLight : HUDGold)]
        ];
    }

    if (bShortcutLeft && !Shortcut.IsEmpty())
    {
        Row->AddSlot().AutoWidth().VAlign(VAlign_Center).Padding(8.f, 0.f, 0.f, 0.f)
        [MakeKeycapWidget(Shortcut, KeycapBrush, KeycapTextCol)];
    }

    if (bShowStarGlyph)
    {
        Row->AddSlot().AutoWidth().VAlign(VAlign_Center).Padding(7.f, 0.f, 0.f, 0.f)
        [
            SNew(STextBlock)
            .Text(FText::FromString(TEXT("✦")))
            .Font(Font(12.f, true))
            .ColorAndOpacity(HUDGoldLight)
            .AutoWrapText(false)
        ];
    }

    const float LeftTextPad = (bShortcutLeft && !Shortcut.IsEmpty()) ? (bShowStarGlyph ? 5.f : 8.f) : 13.f;
    const float RightTextPad = (!TrailingTag.IsEmpty() || (!bShortcutLeft && !Shortcut.IsEmpty())) ? 8.f : 12.f;
    Caption->SetOverflowPolicy(ETextOverflowPolicy::Ellipsis);
    Row->AddSlot().FillWidth(1.f).VAlign(VAlign_Center).Padding(LeftTextPad, 0.f, RightTextPad, 0.f)
    [
        SNew(SBox).Clipping(EWidgetClipping::ClipToBounds)[Caption]
    ];

    if (!TrailingTag.IsEmpty())
    {
        Row->AddSlot().AutoWidth().VAlign(VAlign_Center).Padding(0.f, 0.f, (!bShortcutLeft && !Shortcut.IsEmpty()) ? 8.f : 11.f, 0.f)
        [
            SNew(SBox)
            .MaxDesiredWidth(168.f)
            .Clipping(EWidgetClipping::ClipToBounds)
            [
                SNew(STextBlock)
                .Text(FText::FromString(TrailingTag))
                .Font(bTrailingTagGold ? SemiBoldFont(12.f) : Font(12.f, false))
                .ColorAndOpacity(bTrailingTagGold ? HUDGoldLight : TextTertiary)
                .AutoWrapText(false)
                .OverflowPolicy(ETextOverflowPolicy::Ellipsis)
            ]
        ];
    }

    if (!bShortcutLeft && !Shortcut.IsEmpty())
    {
        Row->AddSlot().AutoWidth().VAlign(VAlign_Center).Padding(0.f, 0.f, 9.f, 0.f)
        [MakeKeycapWidget(Shortcut, KeycapBrush, KeycapTextCol)];
    }

    Button->SetContent(SNew(SBox).MinDesiredHeight(ChoiceHeight).Clipping(EWidgetClipping::ClipToBounds)[Row]);
    return Button;
}

TSharedRef<SButton> MakeRichChoiceButton(const FRichChoiceSpec& Spec)
{
    using ColdSteelNpcDialogue::ENpcActionTone;
    const FDialogueStyle& Style = Get();

    const bool bHasRate = (!Spec.bIsLeave && Spec.SuccessRatePct >= 0.f);
    // 4-tier probability spectrum: Low -> High = Red (<40%) -> Yellow (40-59%) -> Blue (60-79%) -> Green (>=80%)
    const int32 RateTier = !bHasRate ? -1
        : (Spec.SuccessRatePct >= 80.f ? 3
            : (Spec.SuccessRatePct >= 60.f ? 2
                : (Spec.SuccessRatePct >= 40.f ? 1 : 0)));

    const bool bQuestGold = (!bHasRate && !Spec.bIsLeave && !Spec.bHighRisk && Spec.Tone == ENpcActionTone::QuestHighlight);
    const bool bCrimson = (!bHasRate && !Spec.bIsLeave && Spec.bHighRisk);
    const FButtonStyle* ButtonStylePtr = &Style.StandardAction;
    if (Spec.bIsLeave || Spec.Tone == ENpcActionTone::Quiet)
    {
        ButtonStylePtr = &Style.QuietAction;
    }
    else if (bHasRate)
    {
        // Unified calm Cold Steel dark slate surface for all attribute-check choice cards;
        // color coding is focused cleanly on the 6-attribute check label and the 4-tier success rate %.
        ButtonStylePtr = &Style.StandardAction;
    }
    else if (bCrimson) ButtonStylePtr = &Style.HighRiskAction;
    else if (bQuestGold) ButtonStylePtr = &Style.QuestAction;
    else if (Spec.Tone == ENpcActionTone::Completed) ButtonStylePtr = &Style.CompletedAction;

    auto Button = SNew(SButton)
        .ButtonStyle(ButtonStylePtr)
        .IsEnabled(Spec.bEnabled)
        .Clipping(EWidgetClipping::ClipToBounds)
        .HAlign(HAlign_Fill)
        .VAlign(VAlign_Center)
        .ContentPadding(0)
        .OnClicked_Lambda([Click = Spec.OnClick]
        {
            if (Click) Click();
            return FReply::Handled();
        });

    Button->SetOnMouseDoubleClick(FPointerEventHandler::CreateLambda([](const FGeometry&, const FPointerEvent& Event)
    {
        return Event.GetEffectingButton() == EKeys::LeftMouseButton ? FReply::Handled() : FReply::Unhandled();
    }));

    const FSlateBrush* KeycapBrush = &Style.KeycapNeutralBrush;
    FLinearColor KeycapTextCol = TextSecondary;
    FLinearColor AccentBarCol = HUDGold;
    FLinearColor StarColor = HUDGoldLight;
    FLinearColor TitleColor = Spec.bIsLeave ? TextSecondary : TextPrimary;
    bool bAlwaysShowAccentBar = false;

    if (bHasRate)
    {
        // Unified Cold Steel neutral chrome for attribute-check cards (no multi-color card/keycap clutter).
        bAlwaysShowAccentBar = false;
        KeycapBrush = &Style.KeycapNeutralBrush;
        KeycapTextCol = TextSecondary;
        AccentBarCol = HUDGold;
        StarColor = HUDGoldLight;
        TitleColor = FLinearColor::FromSRGBColor(FColor(240, 242, 245, 255));
    }
    else if (bCrimson)
    {
        bAlwaysShowAccentBar = true;
        KeycapBrush = &Style.KeycapCrimsonBrush;
        KeycapTextCol = CrimsonAccentLight;
        AccentBarCol = CrimsonAccentLight;
        StarColor = CrimsonAccentLight;
        TitleColor = FLinearColor::FromSRGBColor(FColor(246, 224, 224, 255));
    }
    else if (bQuestGold)
    {
        bAlwaysShowAccentBar = true;
        KeycapBrush = &Style.KeycapGoldBrush;
        KeycapTextCol = HUDGoldLight;
        AccentBarCol = HUDGoldLight;
        StarColor = HUDGoldLight;
        TitleColor = HUDGoldLight;
    }

    if (!Spec.bEnabled)
    {
        bAlwaysShowAccentBar = false;
        KeycapBrush = &Style.KeycapNeutralBrush;
        KeycapTextCol = TextTertiary;
        StarColor = TextTertiary;
        TitleColor = TextTertiary;
    }

    const TWeakPtr<SButton> WeakButton = Button;
    const bool bShowLeftBar = !Spec.bIsLeave && Spec.Tone != ENpcActionTone::Quiet;
    const bool bHasDetail = !Spec.DetailHint.IsEmpty();

    auto Row = SNew(SHorizontalBox);
    if (bShowLeftBar)
    {
        Row->AddSlot().AutoWidth().VAlign(VAlign_Fill).Padding(2.f, 6.f, 0.f, 6.f)
        [
            SNew(SBox).WidthOverride(2.5f)
            .Visibility_Lambda([WeakButton, bAlwaysShowAccentBar]
            {
                const auto Target = WeakButton.Pin();
                if (!Target || !Target->IsEnabled()) return EVisibility::Hidden;
                return (Target->HasAnyUserFocus() || Target->IsHovered() || bAlwaysShowAccentBar)
                    ? EVisibility::HitTestInvisible : EVisibility::Hidden;
            })
            [Rule(AccentBarCol)]
        ];
    }

    if (!Spec.Shortcut.IsEmpty())
    {
        Row->AddSlot().AutoWidth().VAlign(VAlign_Center).Padding(bShowLeftBar ? 7.5f : 12.f, 0.f, 0.f, 0.f)
        [MakeKeycapWidget(Spec.Shortcut, KeycapBrush, KeycapTextCol, /*bEventKey=*/true)];
    }

    if (Spec.bShowStarGlyph && !Spec.bIsLeave)
    {
        Row->AddSlot().AutoWidth().VAlign(VAlign_Center).Padding(8.f, 0.f, 0.f, 0.f)
        [
            SNew(STextBlock)
            .Text(FText::FromString(TEXT("✦")))
            .Font(Font(12.f, true))
            .ColorAndOpacity(StarColor)
            .AutoWrapText(false)
        ];
    }

    const bool bStructuredAttrCheck = (Spec.bEnabled && bHasRate && Spec.CheckAttribute != EDungeonCheckAttribute::None);
    auto AttrStyleSuffix = [](EDungeonCheckAttribute Attr) -> const TCHAR*
    {
        switch (Attr)
        {
        case EDungeonCheckAttribute::Strength:     return TEXT("Str");
        case EDungeonCheckAttribute::Agility:      return TEXT("Dex");
        case EDungeonCheckAttribute::Intelligence: return TEXT("Int");
        case EDungeonCheckAttribute::Constitution: return TEXT("Con");
        case EDungeonCheckAttribute::Spirit:       return TEXT("Wis");
        case EDungeonCheckAttribute::Luck:         return TEXT("Luck");
        default:                                   return TEXT("Gold");
        }
    };

    auto TextCol = SNew(SVerticalBox);
    if (bStructuredAttrCheck && Style.RichTextStyle.IsValid())
    {
        // Place colored "<属性>判定" directly after the main title on the exact same typographic baseline.
        const FString AttrCheckText = DungeonAttributeCheck::GetAttributeDisplayName(Spec.CheckAttribute) + TEXT("判定");
        const FString TitleMarkup = FString::Printf(
            TEXT("<Title.Default>%s</><Title.Muted>  ·  </><Title.%s>%s</>"),
            *EscapeRichText(Spec.Label),
            AttrStyleSuffix(Spec.CheckAttribute),
            *EscapeRichText(AttrCheckText));
        TextCol->AddSlot().AutoHeight()
        [
            SNew(SRichTextBlock)
            .Text(FText::FromString(TitleMarkup))
            .TextStyle(&Style.TitleDefaultTextStyle)
            .DecoratorStyleSet(Style.RichTextStyle.Get())
            .AutoWrapText(true)
        ];
    }
    else
    {
        TextCol->AddSlot().AutoHeight()
        [
            SNew(STextBlock)
            .Text(FText::FromString(Spec.Label))
            .Font(Spec.bIsLeave ? Font(14.f, false) : SemiBoldFont(14.f))
            .ColorAndOpacity(TitleColor)
            .AutoWrapText(true)
        ];
    }

    if (bHasDetail)
    {
        if (Spec.bEnabled && Style.RichTextStyle.IsValid())
        {
            const FString RichDetail = FormatAttributeRichMarkup(Spec.DetailHint, TEXT("Detail"), Spec.CheckAttribute, false);
            TextCol->AddSlot().AutoHeight()
            [
                SNew(SRichTextBlock)
                .Text(FText::FromString(RichDetail))
                .TextStyle(&Style.DetailDefaultTextStyle)
                .DecoratorStyleSet(Style.RichTextStyle.Get())
                .AutoWrapText(true)
            ];
        }
        else
        {
            TextCol->AddSlot().AutoHeight()
            [
                SNew(STextBlock)
                .Text(FText::FromString(Spec.DetailHint))
                .Font(Font(12.f, false))
                .ColorAndOpacity(Spec.bEnabled ? TextSecondary : TextTertiary)
                .AutoWrapText(true)
            ];
        }
    }

    Row->AddSlot().FillWidth(1.f).VAlign(VAlign_Center)
        .Padding(8.f, 2.f)
    [
        SNew(SBox).Clipping(EWidgetClipping::ClipToBounds)[TextCol]
    ];

    if (bStructuredAttrCheck)
    {
        // Right pill shows "成功率 " + pulsing percentage digits colored by the continuous Event Timeline ramp (0% Red -> 33% Yellow -> 66% Blue -> 100% Green).
        const float PhaseOffset = 0.55f + static_cast<float>(static_cast<uint8>(Spec.CheckAttribute)) * 0.12f;
        auto PillRow = SNew(SHorizontalBox)
            + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
            [
                SNew(STextBlock)
                .Text(FText::FromString(TEXT("成功率")))
                .Font(Font(12.f, false))
                .ColorAndOpacity(TextSecondary)
                .AutoWrapText(false)
            ]
            + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(6.f, 0.f, 1.f, 0.f)
            [
                MakePulsingRateText(Spec.SuccessRatePct, 12.f, true, PhaseOffset)
            ];

        if (Spec.CheckBonusPct > 0.5f)
        {
            PillRow->AddSlot().AutoWidth().VAlign(VAlign_Center).Padding(5.f, 0.f, 0.f, 0.f)
            [
                SNew(STextBlock)
                .Text(FText::FromString(FString::Printf(TEXT("(+%d%%)"), FMath::RoundToInt(Spec.CheckBonusPct))))
                .Font(SemiBoldFont(12.f))
                .ColorAndOpacity(HUDGoldLight)
                .AutoWrapText(false)
            ];
        }

        Row->AddSlot().AutoWidth().VAlign(VAlign_Center).Padding(0.f, 0.f, 12.f, 0.f)
        [
            SNew(SBox)
            .MaxDesiredWidth(212.f)
            .HeightOverride(24.f)
            .Clipping(EWidgetClipping::ClipToBounds)
            [
                SNew(SBorder)
                .BorderImage(&Style.BadgeDarkPillNeutralBorder)
                .HAlign(HAlign_Center)
                .VAlign(VAlign_Center)
                .Padding(FMargin(8.f, 0.f))
                [PillRow]
            ]
        ];
    }
    else if (!Spec.CheckBadge.IsEmpty())
    {
        const FSlateBrush* PillBrush = &Style.BadgeNeutralBrush;
        FLinearColor PillTextCol = TextSecondary;

        if (bHasRate)
        {
            if (RateTier == 3)
            {
                PillBrush = &Style.BadgeSuccessBrush;
                PillTextCol = Success;
            }
            else if (RateTier == 2)
            {
                PillBrush = &Style.BadgeBlueBrush;
                PillTextCol = RateBlueText;
            }
            else if (RateTier == 1)
            {
                PillBrush = &Style.BadgeGoldBrush;
                PillTextCol = HUDGoldLight;
            }
            else
            {
                PillBrush = &Style.BadgeCrimsonBrush;
                PillTextCol = CrimsonAccentLight;
            }
        }
        else if (bCrimson)
        {
            PillBrush = &Style.BadgeCrimsonBrush;
            PillTextCol = LegendaryText;
        }
        else if (bQuestGold)
        {
            PillBrush = &Style.BadgeGoldBrush;
            PillTextCol = HUDGoldLight;
        }
        if (!Spec.bEnabled)
        {
            PillBrush = &Style.BadgeCrimsonBrush;
            PillTextCol = CrimsonAccentLight;
        }

        Row->AddSlot().AutoWidth().VAlign(VAlign_Center).Padding(0.f, 0.f, 12.f, 0.f)
        [
            SNew(SBox)
            .MaxDesiredWidth(236.f)
            .HeightOverride(24.f)
            .Clipping(EWidgetClipping::ClipToBounds)
            [
                SNew(SBorder)
                .BorderImage(PillBrush)
                .HAlign(HAlign_Center)
                .VAlign(VAlign_Center)
                .Padding(FMargin(10.f, 0.f))
                [
                    SNew(STextBlock)
                    .Text(FText::FromString(Spec.CheckBadge))
                    .Font(SemiBoldFont(12.f))
                    .ColorAndOpacity(PillTextCol)
                    .AutoWrapText(false)
                    .OverflowPolicy(ETextOverflowPolicy::Ellipsis)
                ]
            ]
        ];
    }
    else if (Spec.bIsLeave)
    {
        Row->AddSlot().AutoWidth().VAlign(VAlign_Center).Padding(0.f, 0.f, 12.f, 0.f)
        [MakeKeycapWidget(TEXT("Esc"), &Style.KeycapNeutralBrush, TextTertiary, /*bEventKey=*/true)];
    }

    const float MinH = bHasDetail ? RichChoiceHeight : EventChoiceHeight;
    TSharedRef<SBox> ChoiceBox = Spec.bEnabled ? SNew(SBox) : StaticCastSharedRef<SBox>(SNew(SUnavailableChoiceContent));
    ChoiceBox->SetMinDesiredHeight(MinH);
    ChoiceBox->SetClipping(EWidgetClipping::ClipToBounds);
    ChoiceBox->SetContent(Row);
    Button->SetContent(ChoiceBox);
    return Button;
}

TSharedRef<SButton> MakeHeaderButton(
    const FString& Caption,
    const FString& Shortcut,
    TFunction<void()> OnClick)
{
    const FDialogueStyle& Style = Get();
    auto Row = SNew(SHorizontalBox)
        + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
        [
            SNew(STextBlock)
            .Text(FText::FromString(Caption))
            .Font(Font(12.f, false))
            .ColorAndOpacity(TextSecondary)
            .AutoWrapText(false)
        ];

    if (!Shortcut.IsEmpty())
    {
        Row->AddSlot().AutoWidth().VAlign(VAlign_Center).Padding(6.f, 0.f, 0.f, 0.f)
        [
            SNew(STextBlock)
            .Text(FText::FromString(Shortcut))
            .Font(MonoFont(11.f, true))
            .ColorAndOpacity(HUDGoldLight)
            .AutoWrapText(false)
        ];
    }

    return SNew(SButton)
        .ButtonStyle(&Style.HeaderExitButton)
        .VAlign(VAlign_Center)
        .ContentPadding(FMargin(9.f, 0.f))
        .OnClicked_Lambda([Click = MoveTemp(OnClick)]
        {
            if (Click) Click();
            return FReply::Handled();
        })
        [
            SNew(SBox).HeightOverride(26.f).VAlign(VAlign_Center)[Row]
        ];
}
}
