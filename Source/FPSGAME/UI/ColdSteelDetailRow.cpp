#include "ColdSteelDetailRow.h"
#include "ColdSteelResourceMeter.h"
#include "ColdSteelTextToolTip.h"
#include "ColdSteelUIStyle.h"
#include "ColdSteelVitalsSlate.h"
#include "Blueprint/WidgetTree.h"
#include "Components/Border.h"
#include "Components/Button.h"
#include "Components/ButtonSlot.h"
#include "Components/HorizontalBox.h"
#include "Components/HorizontalBoxSlot.h"
#include "Components/NativeWidgetHost.h"
#include "Components/ProgressBar.h"
#include "Components/SizeBox.h"
#include "Components/TextBlock.h"
#include "Components/VerticalBox.h"
#include "Components/VerticalBoxSlot.h"
#include "HAL/PlatformTime.h"

void UColdSteelDetailRow::Configure(const FString& Label, float Scale, bool bNumeric)
{
    SetIsFocusable(true);
    bNumericValue = bNumeric;
    bVitalTile = false;
    bThinVital = false;
    Surface = WidgetTree->ConstructWidget<UBorder>();
    WidgetTree->RootWidget = Surface;
    auto* Height = WidgetTree->ConstructWidget<USizeBox>();
    Surface->SetContent(Height);
    auto* Row = WidgetTree->ConstructWidget<UHorizontalBox>();
    Line = Row;
    Height->SetContent(Row);

    NameText = WidgetTree->ConstructWidget<UTextBlock>();
    NameText->SetText(FText::FromString(Label));
    NameText->SetColorAndOpacity(ColdSteelUI::TextSecondary);
    NameText->SetAutoWrapText(false);
    NameText->SetVisibility(ESlateVisibility::HitTestInvisible);
    auto* NameSlot = Row->AddChildToHorizontalBox(NameText);
    NameSlot->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
    NameSlot->SetVerticalAlignment(VAlign_Center);

    BadgeText = WidgetTree->ConstructWidget<UTextBlock>();
    BadgeText->SetAutoWrapText(false);
    BadgeText->SetJustification(ETextJustify::Right);
    BadgeText->SetVisibility(ESlateVisibility::Collapsed);
    Row->AddChildToHorizontalBox(BadgeText)->SetVerticalAlignment(VAlign_Center);

    ValueText = WidgetTree->ConstructWidget<UTextBlock>();
    ValueText->SetJustification(ETextJustify::Right);
    ValueText->SetAutoWrapText(!bNumericValue);
    ValueText->SetVisibility(ESlateVisibility::HitTestInvisible);
    auto* ValueSlot = Row->AddChildToHorizontalBox(ValueText);
    if (!bNumericValue)
    {
        auto Fill = FSlateChildSize(ESlateSizeRule::Fill);
        Fill.Value = 1.6f;
        ValueSlot->SetSize(Fill);
    }
    ValueSlot->SetVerticalAlignment(VAlign_Center);

    PlusButton = WidgetTree->ConstructWidget<UButton>();
    PlusText = WidgetTree->ConstructWidget<UTextBlock>();
    PlusText->SetText(FText::FromString(TEXT("+")));
    PlusText->SetColorAndOpacity(ColdSteelUI::HUDGoldLight);
    PlusText->SetJustification(ETextJustify::Center);
    PlusButton->SetContent(PlusText);
    Cast<UButtonSlot>(PlusText->Slot)->SetPadding(FMargin(0));
    ColdSteelToolTip::Set(*PlusButton, FText::FromString(TEXT("分配 1 点") + Label));
    PlusButton->OnClicked.AddDynamic(this, &ThisClass::HandleAllocate);
    PlusSize = WidgetTree->ConstructWidget<USizeBox>();
    PlusSize->SetContent(PlusButton);
    Row->AddChildToHorizontalBox(PlusSize)->SetVerticalAlignment(VAlign_Center);
    SetCanAllocate(false);
    SetValue(TEXT("—"), false);
    UpdateScale(Scale);
}

UColdSteelResourceMeter* UColdSteelDetailRow::ConfigureVitalTile(
    const FString& Label, EColdSteelVitalsGlyphKind GlyphKind, float Scale, bool bThin)
{
    SetIsFocusable(true);
    bNumericValue = true;
    bVitalTile = true;
    bThinVital = bThin;

    Surface = WidgetTree->ConstructWidget<UBorder>();
    WidgetTree->RootWidget = Surface;
    auto* Column = WidgetTree->ConstructWidget<UVerticalBox>();
    Surface->SetContent(Column);

    auto* Row = WidgetTree->ConstructWidget<UHorizontalBox>();
    Line = Row;
    Column->AddChildToVerticalBox(Row);

    GlyphSize = WidgetTree->ConstructWidget<USizeBox>();
    auto* GlyphHost = WidgetTree->ConstructWidget<UNativeWidgetHost>();
    GlyphHost->SetContent(SNew(SColdSteelVitalsGlyph).Kind(GlyphKind));
    GlyphSize->SetContent(GlyphHost);
    Row->AddChildToHorizontalBox(GlyphSize)->SetVerticalAlignment(VAlign_Center);

    NameText = WidgetTree->ConstructWidget<UTextBlock>();
    NameText->SetText(FText::FromString(Label));
    NameText->SetColorAndOpacity(bThin ? ColdSteelUI::TextSecondary : ColdSteelUI::TextPrimary);
    NameText->SetAutoWrapText(false);
    NameText->SetVisibility(ESlateVisibility::HitTestInvisible);
    auto* NameSlot = Row->AddChildToHorizontalBox(NameText);
    NameSlot->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
    NameSlot->SetVerticalAlignment(VAlign_Center);

    ValueText = WidgetTree->ConstructWidget<UTextBlock>();
    ValueText->SetJustification(ETextJustify::Right);
    ValueText->SetAutoWrapText(false);
    ValueText->SetVisibility(ESlateVisibility::HitTestInvisible);
    Row->AddChildToHorizontalBox(ValueText)->SetVerticalAlignment(VAlign_Center);

    BadgeText = WidgetTree->ConstructWidget<UTextBlock>();
    BadgeText->SetAutoWrapText(false);
    BadgeText->SetJustification(ETextJustify::Right);
    BadgeText->SetVisibility(ESlateVisibility::Collapsed);
    Row->AddChildToHorizontalBox(BadgeText)->SetVerticalAlignment(VAlign_Center);

    MeterTrack = WidgetTree->ConstructWidget<USizeBox>();
    ResourceMeter = WidgetTree->ConstructWidget<UColdSteelResourceMeter>();
    MeterTrack->SetContent(ResourceMeter);
    Column->AddChildToVerticalBox(MeterTrack);

    SetValue(TEXT("—"), false);
    UpdateScale(Scale);
    return ResourceMeter;
}

void UColdSteelDetailRow::UpdateScale(float Scale)
{
    VisualScale = Scale;
    if (bVitalTile)
    {
        const float NamePts = (bThinVital ? 12.f : 13.f) * 0.75f / Scale;
        const float ValPts = (bThinVital ? 12.f : 13.5f) * 0.75f / Scale;
        const float BadgePts = 11.f * 0.75f / Scale;
        if (GlyphSize)
        {
            const float GS = (bThinVital ? 11.f : 13.f) / Scale;
            GlyphSize->SetWidthOverride(GS);
            GlyphSize->SetHeightOverride(GS);
            if (auto* GSlot = Cast<UHorizontalBoxSlot>(GlyphSize->Slot))
            {
                GSlot->SetPadding(FMargin(0, 0, (bThinVital ? 5.f : 6.f) / Scale, 0));
            }
        }
        if (NameText) NameText->SetFont(ColdSteelUI::TextFont(NamePts, !bThinVital));
        if (ValueText) ValueText->SetFont(ColdSteelUI::NumberFont(ValPts, true));
        if (BadgeText)
        {
            BadgeText->SetFont(ColdSteelUI::NumberFont(BadgePts, false));
            if (auto* BSlot = Cast<UHorizontalBoxSlot>(BadgeText->Slot))
            {
                BSlot->SetPadding(FMargin(6.f / Scale, 0, 0, 0));
            }
        }
        if (MeterTrack)
        {
            MeterTrack->SetHeightOverride((bThinVital ? 7.f : 11.f) / Scale);
            if (auto* MSlot = Cast<UVerticalBoxSlot>(MeterTrack->Slot))
            {
                MSlot->SetPadding(FMargin(0, (bThinVital ? 4.f : 5.f) / Scale, 0, 0));
            }
        }
        if (Surface)
        {
            Surface->SetPadding(bThinVital
                ? FMargin(4.f / Scale, 3.f / Scale)
                : FMargin(10.f / Scale, 7.f / Scale, 10.f / Scale, 8.f / Scale));
        }
        RefreshHighlight();
        return;
    }

    const float Points = 13.5f * 0.75f / Scale;
    const float BadgePts = 11.5f * 0.75f / Scale;
    if (NameText) NameText->SetFont(ColdSteelUI::TextFont(Points));
    if (ValueText) ValueText->SetFont(bNumericValue ? ColdSteelUI::NumberFont(Points, true) : ColdSteelUI::TextFont(Points, true));
    if (BadgeText)
    {
        BadgeText->SetFont(ColdSteelUI::NumberFont(BadgePts, false));
        if (auto* BSlot = Cast<UHorizontalBoxSlot>(BadgeText->Slot))
        {
            BSlot->SetPadding(FMargin(6.f / Scale, 0, 0, 0));
        }
    }
    if (PlusText) PlusText->SetFont(ColdSteelUI::NumberFont(14.5f * 0.75f / Scale, true));
    if (Surface)
    {
        Surface->SetPadding(FMargin(9.f / Scale, 5.5f / Scale));
        if (auto* Height = Cast<USizeBox>(Surface->GetContent()))
        {
            Height->SetMinDesiredHeight(26.f / Scale);
        }
    }
    if (PlusSize)
    {
        PlusSize->SetWidthOverride(26.f / Scale);
        PlusSize->SetHeightOverride(26.f / Scale);
        if (auto* PSlot = Cast<UHorizontalBoxSlot>(PlusSize->Slot))
        {
            PSlot->SetPadding(FMargin(8.f / Scale, 0, 0, 0));
        }
    }
    if (ValueText && ValueText->Slot)
    {
        Cast<UHorizontalBoxSlot>(ValueText->Slot)->SetPadding(FMargin(Meter ? 0.f : 8.f / Scale, 0, 0, 0));
    }
    ApplyPlusStyle(0.5f);
    if (Meter)
    {
        NameText->SetMinDesiredWidth(44.f / Scale);
        ValueText->SetMinDesiredWidth(100.f / Scale);
        MeterTrack->SetHeightOverride(8.f / Scale);
        Cast<UHorizontalBoxSlot>(MeterTrack->Slot)->SetPadding(FMargin(8.f / Scale, 0, 12.f / Scale, 0));
        FProgressBarStyle Style;
        Style.SetBackgroundImage(ColdSteelUI::RoundedBrush(ColdSteelUI::Content, 4.f / Scale, ColdSteelUI::Border, 1.f / Scale));
        Style.SetFillImage(ColdSteelUI::RoundedBrush(FLinearColor::White, 3.f / Scale, FLinearColor::Transparent, 0));
        Meter->SetWidgetStyle(Style);
    }
    RefreshHighlight();
}

void UColdSteelDetailRow::SetLabel(const FString& Label)
{
    if (!NameText) return;
    if (NameText->GetText().ToString() != Label)
    {
        NameText->SetText(FText::FromString(Label));
        if (PlusButton)
        {
            ColdSteelToolTip::Set(*PlusButton, FText::FromString(TEXT("分配 1 点") + Label));
        }
    }
}

void UColdSteelDetailRow::SetValue(const FString& Value, bool bAvailable)
{
    if (!ValueText) return;
    bValueAvailable = bAvailable;
    if (ValueText->GetText().ToString() != Value) ValueText->SetText(FText::FromString(Value));
    ValueText->SetColorAndOpacity(bHasCustomValueColor ? CustomValueColor : (bAvailable ? ColdSteelUI::TextPrimary : ColdSteelUI::TextTertiary));
}

void UColdSteelDetailRow::SetValueColor(const FLinearColor& Color)
{
    bHasCustomValueColor = true;
    CustomValueColor = Color;
    if (ValueText) ValueText->SetColorAndOpacity(Color);
}

void UColdSteelDetailRow::ClearValueColor()
{
    if (!bHasCustomValueColor) return;
    bHasCustomValueColor = false;
    if (ValueText) ValueText->SetColorAndOpacity(bValueAvailable ? ColdSteelUI::TextPrimary : ColdSteelUI::TextTertiary);
}

void UColdSteelDetailRow::SetBadge(const FString& Badge, const FLinearColor& Color)
{
    if (!BadgeText) return;
    if (Badge.IsEmpty())
    {
        if (BadgeText->GetVisibility() != ESlateVisibility::Collapsed)
        {
            BadgeText->SetVisibility(ESlateVisibility::Collapsed);
        }
        return;
    }
    if (BadgeText->GetVisibility() != ESlateVisibility::HitTestInvisible)
    {
        BadgeText->SetVisibility(ESlateVisibility::HitTestInvisible);
    }
    if (BadgeText->GetText().ToString() != Badge)
    {
        BadgeText->SetText(FText::FromString(Badge));
    }
    BadgeText->SetColorAndOpacity(Color);
}

FString UColdSteelDetailRow::GetValue() const { return ValueText ? ValueText->GetText().ToString() : FString(); }

void UColdSteelDetailRow::SetCanAllocate(bool bCanAllocate)
{
    if (PlusSize) PlusSize->SetVisibility(bCanAllocate ? ESlateVisibility::Visible : ESlateVisibility::Collapsed);
    ApplyPlusStyle(0.5f);
    RefreshHighlight();
}

void UColdSteelDetailRow::SetTutorialHighlight(bool bHighlight)
{
    if (bTutorialHighlight == bHighlight) return;
    bTutorialHighlight = bHighlight;
    TutorialPulseTime = 0.f;
    ApplyPlusStyle(0.5f);
    RefreshHighlight();
}

void UColdSteelDetailRow::ApplyPlusStyle(float Pulse01)
{
    if (!PlusButton || !PlusText) return;
    const bool bVisible = PlusSize && PlusSize->GetVisibility() == ESlateVisibility::Visible;
    if (!bVisible)
    {
        PlusButton->SetStyle(ColdSteelUI::ButtonStyle(VisualScale));
        PlusText->SetColorAndOpacity(ColdSteelUI::Accent);
        return;
    }
    const float Radius = ColdSteelUI::ButtonRadius / VisualScale;
    const float OutlineW = (bTutorialHighlight ? 1.6f : 1.15f) / VisualScale;
    const FLinearColor NormalFill = bTutorialHighlight
        ? FMath::Lerp(FLinearColor::FromSRGBColor(FColor(74, 57, 26, 226)),
            FLinearColor::FromSRGBColor(FColor(112, 86, 36, 244)), Pulse01)
        : FLinearColor::FromSRGBColor(FColor(74, 57, 26, 210));
    const FLinearColor HoverFill = FLinearColor::FromSRGBColor(FColor(118, 90, 38, 245));
    const FLinearColor PressFill = FLinearColor::FromSRGBColor(FColor(52, 39, 17, 245));
    const FLinearColor RimColor = bTutorialHighlight
        ? FMath::Lerp(ColdSteelUI::HUDGold, ColdSteelUI::HUDGoldLight, Pulse01)
        : ColdSteelUI::HUDGold.CopyWithNewOpacity(0.86f);
    FButtonStyle Style = ColdSteelUI::ButtonStyle(VisualScale);
    Style.SetNormal(ColdSteelUI::RoundedBrush(NormalFill, Radius, RimColor, OutlineW));
    Style.SetHovered(ColdSteelUI::RoundedBrush(HoverFill, Radius, ColdSteelUI::HUDGoldLight, OutlineW));
    Style.SetPressed(ColdSteelUI::RoundedBrush(PressFill, Radius, ColdSteelUI::HUDGold, OutlineW));
    PlusButton->SetStyle(Style);
    PlusText->SetColorAndOpacity(bTutorialHighlight ? ColdSteelUI::HUDGoldLight : FLinearColor::FromSRGBColor(FColor(255, 240, 194, 255)));
}

void UColdSteelDetailRow::NativeTick(const FGeometry& MyGeometry, float InDeltaTime)
{
    Super::NativeTick(MyGeometry, InDeltaTime);
    if (!bTutorialHighlight || !PlusSize || PlusSize->GetVisibility() != ESlateVisibility::Visible) return;
    TutorialPulseTime += InDeltaTime;
    if (TutorialPulseTime < 0.045f) return;
    TutorialPulseTime = 0.f;
    const float Pulse01 = 0.5f + 0.5f * FMath::Sin(float(FPlatformTime::Seconds() * 4.5));
    ApplyPlusStyle(Pulse01);
    RefreshHighlight();
}

void UColdSteelDetailRow::HandleAllocate() { Allocate.ExecuteIfBound(); }

UProgressBar* UColdSteelDetailRow::AddMeter(const FLinearColor& Color, float Scale)
{
    Cast<UHorizontalBoxSlot>(NameText->Slot)->SetSize(FSlateChildSize(ESlateSizeRule::Automatic));
    Line->RemoveChild(BadgeText);
    Line->RemoveChild(ValueText);
    Line->RemoveChild(PlusSize);
    Meter = WidgetTree->ConstructWidget<UProgressBar>();
    Meter->SetFillColorAndOpacity(Color);
    Meter->SetPercent(0);
    MeterTrack = WidgetTree->ConstructWidget<USizeBox>();
    MeterTrack->SetContent(Meter);
    auto* TrackSlot = Line->AddChildToHorizontalBox(MeterTrack);
    TrackSlot->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
    TrackSlot->SetVerticalAlignment(VAlign_Center);
    Line->AddChildToHorizontalBox(BadgeText)->SetVerticalAlignment(VAlign_Center);
    Line->AddChildToHorizontalBox(ValueText)->SetVerticalAlignment(VAlign_Center);
    Line->AddChildToHorizontalBox(PlusSize)->SetVerticalAlignment(VAlign_Center);
    UpdateScale(Scale);
    return Meter;
}

void UColdSteelDetailRow::RefreshHighlight()
{
    if (!Surface) return;
    const bool Active = bPointerInside || HasKeyboardFocus();
    const bool bTutGoldRow = !bVitalTile && bTutorialHighlight && PlusSize && PlusSize->GetVisibility() == ESlateVisibility::Visible;
    if (bTutGoldRow)
    {
        const float Pulse01 = 0.5f + 0.5f * FMath::Sin(float(FPlatformTime::Seconds() * 4.5));
        const FLinearColor GoldHot = FLinearColor::FromSRGBColor(FColor(255, 232, 163, 255));
        const FLinearColor Fill = Active
            ? FLinearColor::FromSRGBColor(FColor(68, 55, 30, 236))
            : FMath::Lerp(FLinearColor::FromSRGBColor(FColor(34, 30, 21, 188)),
                FLinearColor::FromSRGBColor(FColor(52, 43, 25, 216)), Pulse01);
        const FLinearColor Rim = Active
            ? GoldHot
            : FMath::Lerp(ColdSteelUI::HUDGold.CopyWithNewOpacity(0.45f), GoldHot.CopyWithNewOpacity(0.88f), Pulse01);
        Surface->SetBrush(ColdSteelUI::RoundedBrush(
            Fill,
            ColdSteelUI::ButtonRadius / VisualScale,
            Rim,
            (Active ? 1.5f : 1.25f) / VisualScale));
        return;
    }
    const FLinearColor BaseFill = bVitalTile
        ? (bThinVital ? FLinearColor::Transparent : FLinearColor::FromSRGBColor(FColor(18, 19, 23, 196)))
        : ColdSteelUI::AttributeRow;
    const FLinearColor BaseOutline = bVitalTile && !bThinVital
        ? FLinearColor::FromSRGBColor(FColor(222, 222, 222, 26))
        : FLinearColor::FromSRGBColor(FColor(222, 222, 222, 16));
    const FLinearColor HoverFill = bVitalTile
        ? FLinearColor::FromSRGBColor(FColor(38, 40, 46, 228))
        : ColdSteelUI::ButtonHover;
    const FLinearColor HoverOutline = ColdSteelUI::HUDGold.CopyWithNewOpacity(0.76f);
    Surface->SetBrush(ColdSteelUI::RoundedBrush(
        Active ? HoverFill : BaseFill,
        ColdSteelUI::ButtonRadius / VisualScale,
        Active ? HoverOutline : (bThinVital ? FLinearColor::Transparent : BaseOutline),
        Active ? (1.15f / VisualScale) : (bThinVital ? 0.f : 1.f / VisualScale)));
}

void UColdSteelDetailRow::NativeOnMouseEnter(const FGeometry& G, const FPointerEvent& E)
{
    Super::NativeOnMouseEnter(G, E);
    bPointerInside = true;
    RefreshHighlight();
    ShowDetail.ExecuteIfBound();
}

void UColdSteelDetailRow::NativeOnMouseLeave(const FPointerEvent& E)
{
    Super::NativeOnMouseLeave(E);
    bPointerInside = false;
    RefreshHighlight();
    if (!HasKeyboardFocus()) HideDetail.ExecuteIfBound();
}

FReply UColdSteelDetailRow::NativeOnFocusReceived(const FGeometry& G, const FFocusEvent& E)
{
    Super::NativeOnFocusReceived(G, E);
    RefreshHighlight();
    ShowDetail.ExecuteIfBound();
    return FReply::Handled();
}

void UColdSteelDetailRow::NativeOnFocusLost(const FFocusEvent& E)
{
    Super::NativeOnFocusLost(E);
    RefreshHighlight();
    if (!bPointerInside) HideDetail.ExecuteIfBound();
}
