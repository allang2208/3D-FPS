#include "ColdSteelNpcDialogueTheme.h"
#include "ColdSteelMarketCardStyle.h"
#include "ColdSteelUIStyle.h"
#include "Rendering/DrawElements.h"
#include "Widgets/Input/SButton.h"
#include "Widgets/Layout/SBackgroundBlur.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/SCompoundWidget.h"
#include "Widgets/SOverlay.h"
#include "Widgets/Text/STextBlock.h"

namespace
{
using namespace ColdSteelUI;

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

        const float BandTop = Size.Y * 0.58f;
        const float BandHeight = Size.Y - BandTop;
        const TArray<FSlateGradientStop> Stops = {
            FSlateGradientStop(FVector2D(0.f, 0.f), FLinearColor(0.02f, 0.025f, 0.03f, 0.f)),
            FSlateGradientStop(FVector2D(0.f, BandHeight * 0.55f), FLinearColor(0.02f, 0.025f, 0.03f, 0.28f)),
            FSlateGradientStop(FVector2D(0.f, BandHeight), FLinearColor(0.015f, 0.018f, 0.022f, 0.52f))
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

/** Draws subtle Cold Steel top gold shimmer line and 4 corner brackets over the blurred glass card. */
class SDialogueGoldCornerOrnament final : public SCompoundWidget
{
public:
    SLATE_BEGIN_ARGS(SDialogueGoldCornerOrnament) {}
    SLATE_END_ARGS()

    void Construct(const FArguments&)
    {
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
        const float CornerLen = 13.f;
        const float Alpha = InWidgetStyle.GetColorAndOpacityTint().A;
        const FLinearColor GoldLine(HUDGold.R, HUDGold.G, HUDGold.B, 0.72f * Alpha);
        const FLinearColor TopSheen(HUDGoldLight.R, HUDGoldLight.G, HUDGoldLight.B, 0.26f * Alpha);

        const float TopInset = FMath::Min(W * 0.14f, 64.f);
        FSlateDrawElement::MakeLines(
            OutDrawElements, LayerId, AllottedGeometry.ToPaintGeometry(),
            { FVector2D(TopInset, Inset), FVector2D(W - TopInset, Inset) },
            ESlateDrawEffect::None, TopSheen, true, 1.f);

        auto DrawCorner = [&](FVector2D A, FVector2D Corner, FVector2D B)
        {
            FSlateDrawElement::MakeLines(
                OutDrawElements, LayerId + 1, AllottedGeometry.ToPaintGeometry(),
                { A, Corner, B },
                ESlateDrawEffect::None, GoldLine, true, 1.5f);
        };

        const float C = 6.f;
        DrawCorner(FVector2D(C, C + CornerLen), FVector2D(C, C), FVector2D(C + CornerLen, C));
        DrawCorner(FVector2D(W - C - CornerLen, C), FVector2D(W - C, C), FVector2D(W - C, C + CornerLen));
        DrawCorner(FVector2D(C, H - C - CornerLen), FVector2D(C, H - C), FVector2D(C + CornerLen, H - C));
        DrawCorner(FVector2D(W - C - CornerLen, H - C), FVector2D(W - C, H - C), FVector2D(W - C, H - C - CornerLen));
        return LayerId + 2;
    }
};
}

namespace ColdSteelNpcDialogueTheme
{
using namespace ColdSteelUI;

void FDialogueStyle::Initialize()
{
    if (bInitialized) return;
    bInitialized = true;

    GlassBrush = RoundedBrush(GlassTint, PanelRadius, Border, 1.f);
    FallbackBrush = RoundedBrush(GlassFallback, PanelRadius);
    HeaderBrush = RoundedBrushCorners(Gray(100, 14), FVector4(PanelRadius, PanelRadius, 0.f, 0.f));
    KeycapNeutralBrush = RoundedBrush(FLinearColor::FromSRGBColor(FColor(14, 15, 17, 188)), 4.f,
        FLinearColor(222.f / 255.f, 222.f / 255.f, 222.f / 255.f, 0.16f), 1.f);
    KeycapGoldBrush = RoundedBrush(FLinearColor::FromSRGBColor(FColor(24, 20, 14, 236)), 4.f,
        FLinearColor(HUDGold.R, HUDGold.G, HUDGold.B, 0.72f), 1.f);

    QuestAction = ButtonStyle();
    QuestAction.SetNormal(RoundedBrush(FLinearColor::FromSRGBColor(FColor(54, 45, 29, 236)), ButtonRadius, HUDGoldLight, 1.2f));
    QuestAction.SetHovered(RoundedBrush(FLinearColor::FromSRGBColor(FColor(74, 62, 39, 246)), ButtonRadius, HUDGoldLight, 1.4f));
    QuestAction.SetPressed(RoundedBrush(FLinearColor::FromSRGBColor(FColor(38, 32, 21, 246)), ButtonRadius, HUDGold, 1.3f));
    QuestAction.SetDisabled(RoundedBrush(Gray(24, 165), ButtonRadius, HUDGoldDim, 1.f));
    QuestAction.SetNormalPadding(0).SetPressedPadding(0);

    StandardAction = ButtonStyle();
    StandardAction.SetNormal(RoundedBrush(FLinearColor::FromSRGBColor(FColor(34, 35, 38, 220)), ButtonRadius, Border, 1.f));
    StandardAction.SetHovered(RoundedBrush(FLinearColor::FromSRGBColor(FColor(48, 50, 55, 240)), ButtonRadius,
        FLinearColor(HUDGold.R, HUDGold.G, HUDGold.B, 0.62f), 1.15f));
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

TSharedRef<SWidget> MakeBottomScrim()
{
    return SNew(SDialogueBottomScrim);
}

TSharedRef<SWidget> MakeCardChrome(TSharedRef<SWidget> InnerContent)
{
    const FDialogueStyle& Style = Get();
    return SNew(SOverlay)
        + SOverlay::Slot()
        [
            SNew(SBackgroundBlur)
            .BlurStrength(GlassBlurStrength)
            .BlurRadius(GlassBlurRadius)
            .CornerRadius(FVector4(PanelRadius))
            .LowQualityFallbackBrush(&Style.FallbackBrush)
            [
                SNew(SBorder)
                .BorderImage(&Style.GlassBrush)
                .Padding(0)
                [InnerContent]
            ]
        ]
        + SOverlay::Slot()
        [
            SNew(SDialogueGoldCornerOrnament)
        ];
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

    // Restrained Cold Steel hierarchy: only actionable QuestHighlight carries gold fill;
    // PrimaryService and Standard share clean charcoal chrome and illuminate on hover/focus.
    const FButtonStyle* ButtonStylePtr = &Style.StandardAction;
    if (Tone == ENpcActionTone::QuestHighlight) ButtonStylePtr = &Style.QuestAction;
    else if (Tone == ENpcActionTone::Completed) ButtonStylePtr = &Style.CompletedAction;
    else if (Tone == ENpcActionTone::Quiet) ButtonStylePtr = &Style.QuietAction;

    auto Button = SNew(SButton)
        .ButtonStyle(ButtonStylePtr)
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

    auto MakeKeycap = [&](const FString& KeyText) -> TSharedRef<SWidget>
    {
        const bool bWide = KeyText.Len() > 1;
        return SNew(SBox)
            .MinDesiredWidth(bWide ? 30.f : 20.f)
            .HeightOverride(20.f)
            [
                SNew(SBorder)
                .BorderImage(KeycapBrush)
                .HAlign(HAlign_Center)
                .VAlign(VAlign_Center)
                .Padding(FMargin(bWide ? 5.f : 3.f, 0.f))
                [
                    SNew(STextBlock)
                    .Text(FText::FromString(KeyText))
                    .Font(MonoFont(11.f, true))
                    .ColorAndOpacity(KeycapTextCol)
                    .AutoWrapText(false)
                ]
            ];
    };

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
        Row->AddSlot().AutoWidth().VAlign(VAlign_Center).Padding(8.f, 0.f, 0.f, 0.f)[MakeKeycap(Shortcut)];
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
        Caption
    ];

    if (!TrailingTag.IsEmpty())
    {
        Row->AddSlot().AutoWidth().VAlign(VAlign_Center).Padding(0.f, 0.f, (!bShortcutLeft && !Shortcut.IsEmpty()) ? 8.f : 11.f, 0.f)
        [
            SNew(STextBlock)
            .Text(FText::FromString(TrailingTag))
            .Font(bTrailingTagGold ? SemiBoldFont(12.f) : Font(12.f, false))
            .ColorAndOpacity(bTrailingTagGold ? HUDGoldLight : TextTertiary)
            .AutoWrapText(false)
        ];
    }

    if (!bShortcutLeft && !Shortcut.IsEmpty())
    {
        Row->AddSlot().AutoWidth().VAlign(VAlign_Center).Padding(0.f, 0.f, 9.f, 0.f)[MakeKeycap(Shortcut)];
    }

    Button->SetContent(SNew(SBox).MinDesiredHeight(ChoiceHeight)[Row]);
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
