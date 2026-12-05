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

TSharedRef<SWidget> MakeKeycapWidget(const FString& KeyText, const FSlateBrush* Brush, const FLinearColor& TextCol, float BoxHeight = 20.f)
{
    const bool bWide = KeyText.Len() > 1;
    return SNew(SBox)
        .MinDesiredWidth(bWide ? 32.f : 22.f)
        .HeightOverride(BoxHeight)
        [
            SNew(SBorder)
            .BorderImage(Brush)
            .HAlign(HAlign_Center)
            .VAlign(VAlign_Center)
            .Padding(FMargin(bWide ? 6.f : 4.f, 0.f))
            [
                SNew(STextBlock)
                .Text(FText::FromString(KeyText))
                .Font(ColdSteelNpcDialogueTheme::MonoFont(11.f, true))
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

    // 4-tier probability card fills (Low -> High = Red -> Yellow -> Blue -> Green)
    RateRedAction = ButtonStyle();
    RateRedAction.SetNormal(RoundedBrush(FLinearColor::FromSRGBColor(FColor(56, 22, 26, 234)), ButtonRadius,
        FLinearColor(CrimsonAccent.R, CrimsonAccent.G, CrimsonAccent.B, 0.80f), 1.2f));
    RateRedAction.SetHovered(RoundedBrush(FLinearColor::FromSRGBColor(FColor(78, 31, 37, 246)), ButtonRadius,
        CrimsonAccentLight, 1.4f));
    RateRedAction.SetPressed(RoundedBrush(FLinearColor::FromSRGBColor(FColor(40, 16, 19, 246)), ButtonRadius,
        CrimsonAccent, 1.3f));
    RateRedAction.SetDisabled(RoundedBrush(Gray(24, 165), ButtonRadius, Gray(120, 72), 1.f));
    RateRedAction.SetNormalPadding(0).SetPressedPadding(0);

    RateYellowAction = ButtonStyle();
    RateYellowAction.SetNormal(RoundedBrush(FLinearColor::FromSRGBColor(FColor(56, 45, 22, 234)), ButtonRadius,
        FLinearColor(HUDGoldLight.R, HUDGoldLight.G, HUDGoldLight.B, 0.80f), 1.2f));
    RateYellowAction.SetHovered(RoundedBrush(FLinearColor::FromSRGBColor(FColor(78, 63, 31, 246)), ButtonRadius,
        HUDGoldLight, 1.4f));
    RateYellowAction.SetPressed(RoundedBrush(FLinearColor::FromSRGBColor(FColor(40, 32, 16, 246)), ButtonRadius,
        HUDGold, 1.3f));
    RateYellowAction.SetDisabled(RoundedBrush(Gray(24, 165), ButtonRadius, HUDGoldDim, 1.f));
    RateYellowAction.SetNormalPadding(0).SetPressedPadding(0);

    RateBlueAction = ButtonStyle();
    RateBlueAction.SetNormal(RoundedBrush(FLinearColor::FromSRGBColor(FColor(21, 39, 58, 234)), ButtonRadius,
        FLinearColor(RateBlueAccent.R, RateBlueAccent.G, RateBlueAccent.B, 0.78f), 1.2f));
    RateBlueAction.SetHovered(RoundedBrush(FLinearColor::FromSRGBColor(FColor(30, 56, 84, 246)), ButtonRadius,
        RateBlueText, 1.4f));
    RateBlueAction.SetPressed(RoundedBrush(FLinearColor::FromSRGBColor(FColor(15, 28, 42, 246)), ButtonRadius,
        RateBlueAccent, 1.3f));
    RateBlueAction.SetDisabled(RoundedBrush(Gray(24, 165), ButtonRadius, Gray(90, 110), 1.f));
    RateBlueAction.SetNormalPadding(0).SetPressedPadding(0);

    RateGreenAction = ButtonStyle();
    RateGreenAction.SetNormal(RoundedBrush(FLinearColor::FromSRGBColor(FColor(18, 47, 37, 234)), ButtonRadius,
        FLinearColor(Success.R, Success.G, Success.B, 0.78f), 1.2f));
    RateGreenAction.SetHovered(RoundedBrush(FLinearColor::FromSRGBColor(FColor(26, 68, 53, 246)), ButtonRadius,
        RateGreenText, 1.4f));
    RateGreenAction.SetPressed(RoundedBrush(FLinearColor::FromSRGBColor(FColor(13, 34, 27, 246)), ButtonRadius,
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
}

const FDialogueStyle& Get()
{
    static FDialogueStyle Instance;
    Instance.Initialize();
    return Instance;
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

FDialogueShellMetrics ComputeShellMetrics(const FVector2D& ViewportSize, bool bTallPage)
{
    const float ViewW = ViewportSize.X > 100.f ? float(ViewportSize.X) : 1440.f;
    const float ViewH = ViewportSize.Y > 100.f ? float(ViewportSize.Y) : 900.f;

    FDialogueShellMetrics M;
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
    const float RawMinH = bTallPage
        ? FMath::Clamp(ViewH * 0.25f, 220.f, 300.f)
        : FMath::Clamp(ViewH * 0.20f, 184.f, 244.f);
    M.MinHeight = FMath::Min(RawMinH, M.MaxHeight);
    M.BottomPadding = (ViewH < 640.f) ? 12.f : 24.f;
    M.InnerContentWidth = FMath::Max(260.f, M.CardWidth - CardHorizontalPadding * 2.f);
    return M;
}

FDialogueShellMetrics ComputeShellMetricsFor(const UUserWidget* Widget, bool bTallPage)
{
    const FVector2D Size = Widget ? UWidgetLayoutLibrary::GetViewportSize(const_cast<UUserWidget*>(Widget)) : FVector2D(1920.f, 1080.f);
    return ComputeShellMetrics(Size, bTallPage);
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
            .Font(Font(20.f, true))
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
            .Padding(FMargin(CardHorizontalPadding, 9.f, 20.f, 8.f))
            [HeaderRow]
        ]
        + SVerticalBox::Slot().AutoHeight()
        [
            SNew(SBox).HeightOverride(1.f)
            [Rule(bCrimson ? FLinearColor(CrimsonAccent.R, CrimsonAccent.G, CrimsonAccent.B, 0.34f) : Border)]
        ]
        + SVerticalBox::Slot().FillHeight(1.f).Padding(FMargin(CardHorizontalPadding, 10.f, CardHorizontalPadding, 12.f))
        [
            SAssignNew(Out.ContentHost, SBox)
            .Clipping(EWidgetClipping::ClipToBounds)
            [Spec.Body ? Spec.Body.ToSharedRef() : SNullWidget::NullWidget]
        ];

    const TWeakObjectPtr<const UUserWidget> WeakOwner(OwnerWidget);
    const bool bTall = Spec.bTallPage;

    TSharedRef<SWidget> FloatingCard = SAssignNew(Out.CardAnimHost, SBox)
        .Clipping(EWidgetClipping::ClipToBounds)
        .WidthOverride_Lambda([WeakOwner, bTall]
        {
            return FOptionalSize(ComputeShellMetricsFor(WeakOwner.Get(), bTall).CardWidth);
        })
        .MinDesiredHeight_Lambda([WeakOwner, bTall]
        {
            return FOptionalSize(ComputeShellMetricsFor(WeakOwner.Get(), bTall).MinHeight);
        })
        .MaxDesiredHeight_Lambda([WeakOwner, bTall]
        {
            return FOptionalSize(ComputeShellMetricsFor(WeakOwner.Get(), bTall).MaxHeight);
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
        const float CompactScale = Size.X > 0.f && Size.Y > 0.f
            ? FMath::Min3(1.f, float(Size.X / 640.f), float(Size.Y / 420.f)) : 1.f;
        return CompactScale / FMath::Max(0.1f, PixelScale(Widget));
    })
    [
        SNew(SOverlay).Visibility(EVisibility::Visible)
        + SOverlay::Slot()[MakeBottomScrim()]
        + SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Bottom)
        .Padding(TAttribute<FMargin>::CreateLambda([WeakOwner, bTall]
        {
            const float BottomPad = ComputeShellMetricsFor(WeakOwner.Get(), bTall).BottomPadding;
            return FMargin(12.f, 0.f, 12.f, BottomPad);
        }))
        [FloatingCard]
    ];

    return Out;
}

TSharedRef<SWidget> MakeBoundedChoiceDeck(
    TSharedRef<SWidget> ChoiceContent,
    const UUserWidget* OwnerWidget,
    bool bTallPage,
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
        DeckCol->AddSlot().AutoHeight().Padding(0.f, 0.f, 0.f, 7.f)
        [
            SNew(SBox).HeightOverride(1.f)[Rule(Gray(222, 30))]
        ];
    }
    DeckCol->AddSlot().AutoHeight()
    [
        SNew(SBox)
        .Clipping(EWidgetClipping::ClipToBounds)
        .MaxDesiredHeight_Lambda([WeakOwner, bTallPage]
        {
            const FDialogueShellMetrics M = ComputeShellMetricsFor(WeakOwner.Get(), bTallPage);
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
        [MakeKeycapWidget(Shortcut, KeycapBrush, KeycapTextCol, 20.f)];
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
        [MakeKeycapWidget(Shortcut, KeycapBrush, KeycapTextCol, 20.f)];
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
        ButtonStylePtr = (RateTier == 3) ? &Style.RateGreenAction
            : (RateTier == 2 ? &Style.RateBlueAction
                : (RateTier == 1 ? &Style.RateYellowAction : &Style.RateRedAction));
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
        bAlwaysShowAccentBar = true;
        if (RateTier == 3)
        {
            KeycapBrush = &Style.KeycapGreenBrush;
            KeycapTextCol = Success;
            AccentBarCol = Success;
            StarColor = Success;
            TitleColor = RateGreenText;
        }
        else if (RateTier == 2)
        {
            KeycapBrush = &Style.KeycapBlueBrush;
            KeycapTextCol = RateBlueAccent;
            AccentBarCol = RateBlueAccent;
            StarColor = RateBlueAccent;
            TitleColor = RateBlueText;
        }
        else if (RateTier == 1)
        {
            KeycapBrush = &Style.KeycapGoldBrush;
            KeycapTextCol = HUDGoldLight;
            AccentBarCol = HUDGoldLight;
            StarColor = HUDGoldLight;
            TitleColor = HUDGoldLight;
        }
        else
        {
            KeycapBrush = &Style.KeycapCrimsonBrush;
            KeycapTextCol = CrimsonAccentLight;
            AccentBarCol = CrimsonAccentLight;
            StarColor = CrimsonAccentLight;
            TitleColor = FLinearColor::FromSRGBColor(FColor(246, 224, 224, 255));
        }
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
        Row->AddSlot().AutoWidth().VAlign(VAlign_Center).Padding(10.f, 0.f, 0.f, 0.f)
        [MakeKeycapWidget(Spec.Shortcut, KeycapBrush, KeycapTextCol, 22.f)];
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

    auto TextCol = SNew(SVerticalBox)
        + SVerticalBox::Slot().AutoHeight()
        [
            SNew(STextBlock)
            .Text(FText::FromString(Spec.Label))
            .Font(Spec.bIsLeave ? Font(14.f, false) : SemiBoldFont(15.f))
            .ColorAndOpacity(TitleColor)
            .AutoWrapText(true)
            .LineHeightPercentage(1.20f)
        ];

    if (bHasDetail)
    {
        TextCol->AddSlot().AutoHeight().Padding(0.f, 2.f, 0.f, 0.f)
        [
            SNew(STextBlock)
            .Text(FText::FromString(Spec.DetailHint))
            .Font(Font(12.5f, false))
            .ColorAndOpacity(TextSecondary)
            .AutoWrapText(true)
            .LineHeightPercentage(1.24f)
        ];
    }

    Row->AddSlot().FillWidth(1.f).VAlign(VAlign_Center)
        .Padding(10.f, bHasDetail ? 6.f : 5.f, 12.f, bHasDetail ? 6.f : 5.f)
    [
        SNew(SBox).Clipping(EWidgetClipping::ClipToBounds)[TextCol]
    ];

    if (!Spec.CheckBadge.IsEmpty())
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
            .HeightOverride(26.f)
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
        [MakeKeycapWidget(TEXT("Esc"), &Style.KeycapNeutralBrush, TextTertiary, 20.f)];
    }

    const float MinH = Spec.bIsLeave ? 36.f : (bHasDetail ? RichChoiceHeight : 42.f);
    Button->SetContent(SNew(SBox).MinDesiredHeight(MinH).Clipping(EWidgetClipping::ClipToBounds)[Row]);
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
