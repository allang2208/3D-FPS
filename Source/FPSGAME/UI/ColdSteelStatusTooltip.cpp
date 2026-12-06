#include "ColdSteelHUDWidget.h"
#include "ColdSteelDetailRow.h"
#include "ColdSteelHUDLayout.h"
#include "ColdSteelStatusModel.h"
#include "ColdSteelStatusTooltipSpec.h"
#include "ColdSteelUIStyle.h"
#include "ColdSteelVitalsSlate.h"
#include "../WorldGeneration/NewPlayerTutorialSubsystem.h"
#include "Blueprint/WidgetLayoutLibrary.h"
#include "Blueprint/WidgetTree.h"
#include "Components/BackgroundBlur.h"
#include "Components/Border.h"
#include "Components/CanvasPanel.h"
#include "Components/CanvasPanelSlot.h"
#include "Components/HorizontalBox.h"
#include "Components/HorizontalBoxSlot.h"
#include "Components/NativeWidgetHost.h"
#include "Components/Overlay.h"
#include "Components/OverlaySlot.h"
#include "Components/SizeBox.h"
#include "Components/TextBlock.h"
#include "Components/UniformGridPanel.h"
#include "Components/UniformGridSlot.h"
#include "Components/VerticalBox.h"
#include "Components/VerticalBoxSlot.h"

namespace
{
    struct FStatusTooltipPlaceCache
    {
        TWeakObjectPtr<const UColdSteelHUDWidget> Owner;
        FString Key;
        FString DetailSig;
        FIntPoint RowXY = FIntPoint(MIN_int32, MIN_int32);
        FIntPoint DrawerXY = FIntPoint(MIN_int32, MIN_int32);
        FIntPoint ViewPx = FIntPoint::ZeroValue;
        bool bStatusTutorial = false;
    };
    FStatusTooltipPlaceCache GStatusTooltipPlaceCache;

    FLinearColor ToneToColor(ColdSteelStatusTooltip::ERowTone Tone)
    {
        switch (Tone)
        {
        case ColdSteelStatusTooltip::ERowTone::Positive: return ColdSteelUI::Success;
        case ColdSteelStatusTooltip::ERowTone::Negative: return ColdSteelUI::Danger;
        case ColdSteelStatusTooltip::ERowTone::Gold:     return ColdSteelUI::HUDGoldLight;
        default:                                         return ColdSteelUI::TextPrimary;
        }
    }
}

void UColdSteelHUDWidget::BuildStatusTooltip(UCanvasPanel* Root)
{
    StatusTooltip = MakeSurface(FLinearColor::Transparent, ReferenceUnits(ColdSteelUI::PanelRadius),
        ColdSteelUI::HUDGold.CopyWithNewOpacity(0.45f), ReferenceUnits(1));
    StatusTooltip->SetPadding(FMargin(ReferenceUnits(1)));
    StatusTooltip->SetVisibility(ESlateVisibility::Collapsed);
    StatusTooltipCanvasSlot = Root->AddChildToCanvas(StatusTooltip);
    StatusTooltipCanvasSlot->SetAnchors(FAnchors(0.f, 0.f));
    StatusTooltipCanvasSlot->SetPosition(FVector2D(0.f, 0.f));
    StatusTooltipCanvasSlot->SetSize(FVector2D(ReferenceUnits(384.f), ReferenceUnits(180.f)));
    StatusTooltipCanvasSlot->SetZOrder(60);

    auto* Overlay = WidgetTree->ConstructWidget<UOverlay>();
    StatusTooltip->SetContent(Overlay);

    auto* Blur = WidgetTree->ConstructWidget<UBackgroundBlur>();
    Blur->SetBlurStrength(ColdSteelUI::GlassBlurStrength);
    Blur->SetOverrideAutoRadiusCalculation(true);
    Blur->SetBlurRadius(ColdSteelUI::GlassBlurRadius);
    Blur->SetCornerRadius(FVector4(10, 10, 10, 10));
    Blur->SetLowQualityFallbackBrush(ColdSteelUI::RoundedBrush(ColdSteelUI::GlassFallback, ColdSteelUI::PanelRadius));
    auto* BlurSlot = Overlay->AddChildToOverlay(Blur);
    BlurSlot->SetHorizontalAlignment(HAlign_Fill);
    BlurSlot->SetVerticalAlignment(VAlign_Fill);

    StatusTooltipSurface = MakeSurface(FLinearColor::FromSRGBColor(FColor(22, 24, 28, 248)),
        ReferenceUnits(ColdSteelUI::PanelRadius), FLinearColor::Transparent, 0.f);
    StatusTooltipSurface->SetPadding(FMargin(ReferenceUnits(16), ReferenceUnits(14)));
    Blur->SetContent(StatusTooltipSurface);

    auto* ChromeHost = WidgetTree->ConstructWidget<UNativeWidgetHost>();
    ChromeHost->SetVisibility(ESlateVisibility::HitTestInvisible);
    StatusTooltipChrome = SNew(SColdSteelStatusChrome).CornerLength(7.f).bDrawBottomCorners(true);
    ChromeHost->SetContent(StatusTooltipChrome.ToSharedRef());
    auto* ChromeSlot = Overlay->AddChildToOverlay(ChromeHost);
    ChromeSlot->SetHorizontalAlignment(HAlign_Fill);
    ChromeSlot->SetVerticalAlignment(VAlign_Fill);

    auto* Column = WidgetTree->ConstructWidget<UVerticalBox>();
    StatusTooltipSurface->SetContent(Column);

    // Header: Left (Kicker + Gold Title) | Right (22px Live Value + Summary Pill)
    auto* HeadRow = WidgetTree->ConstructWidget<UHorizontalBox>();
    Column->AddChildToVerticalBox(HeadRow);

    auto* HeadLeft = WidgetTree->ConstructWidget<UVerticalBox>();
    auto* HeadLeftSlot = HeadRow->AddChildToHorizontalBox(HeadLeft);
    HeadLeftSlot->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
    HeadLeftSlot->SetVerticalAlignment(VAlign_Bottom);

    StatusTooltipKicker = MakeInventoryText(TEXT("基础属性"), 11, ColdSteelUI::TextTertiary, false, false);
    StatusTooltipKicker->SetAutoWrapText(false);
    HeadLeft->AddChildToVerticalBox(StatusTooltipKicker);
    StatusTooltipTitle = MakeInventoryText(TEXT("力量"), 18, ColdSteelUI::HUDGoldLight, false, true);
    StatusTooltipTitle->SetAutoWrapText(false);
    HeadLeft->AddChildToVerticalBox(StatusTooltipTitle)->SetPadding(FMargin(0, ReferenceUnits(2), 0, 0));

    auto* HeadRight = WidgetTree->ConstructWidget<UVerticalBox>();
    HeadRow->AddChildToHorizontalBox(HeadRight)->SetVerticalAlignment(VAlign_Bottom);
    StatusTooltipHeaderValue = MakeInventoryText(TEXT("0"), 22, ColdSteelUI::TextPrimary, true, true);
    StatusTooltipHeaderValue->SetJustification(ETextJustify::Right);
    StatusTooltipHeaderValue->SetAutoWrapText(false);
    HeadRight->AddChildToVerticalBox(StatusTooltipHeaderValue)->SetHorizontalAlignment(HAlign_Right);

    StatusTooltipBadgeBorder = MakeSurface(FLinearColor::FromSRGBColor(FColor(104, 213, 173, 30)),
        ReferenceUnits(4), ColdSteelUI::Success.CopyWithNewOpacity(0.35f), ReferenceUnits(1));
    StatusTooltipBadgeBorder->SetPadding(FMargin(ReferenceUnits(7), ReferenceUnits(1.5f)));
    StatusTooltipBadgeText = MakeInventoryText(TEXT(""), 11, ColdSteelUI::NoticeDetail, true, true);
    StatusTooltipBadgeText->SetAutoWrapText(false);
    StatusTooltipBadgeBorder->SetContent(StatusTooltipBadgeText);
    StatusTooltipBadgeBorder->SetVisibility(ESlateVisibility::Collapsed);
    auto* BadgeSlot = HeadRight->AddChildToVerticalBox(StatusTooltipBadgeBorder);
    BadgeSlot->SetHorizontalAlignment(HAlign_Right);
    BadgeSlot->SetPadding(FMargin(0, ReferenceUnits(3), 0, 0));

    auto* HeadDivider = MakeSurface(ColdSteelUI::HUDGold.CopyWithNewOpacity(0.32f), 0.f, FLinearColor::Transparent, 0.f);
    auto* HeadDivSize = WidgetTree->ConstructWidget<USizeBox>();
    HeadDivSize->SetHeightOverride(ReferenceUnits(1));
    HeadDivider->SetContent(HeadDivSize);
    Column->AddChildToVerticalBox(HeadDivider)->SetPadding(FMargin(0, ReferenceUnits(9), 0, ReferenceUnits(8)));

    StatusTooltipBodyBox = WidgetTree->ConstructWidget<UVerticalBox>();
    Column->AddChildToVerticalBox(StatusTooltipBodyBox);
}

void UColdSteelHUDWidget::ShowStatusTooltip(const FString& InKey)
{
    const FString Key = InKey;
    if (!StatusTooltip || !StatusTooltipBodyBox || !bInventoryOpen || !bStatusTabActive || !CharacterRows.Contains(Key)) return;

    const FString Value = CharacterRows[Key] ? CharacterRows[Key]->GetValue() : TEXT("—");
    const FString Title = CharacterTitles.FindRef(Key);
    ColdSteelStatusTooltip::FSpec Spec;
    ColdSteelStatusTooltip::BuildSpec(Key, Title, Value, StatusModel, StatusRowDynamicContext, Spec);

    const FString Signature = Key + TEXT("#") + Spec.BuildSignature();
    if (StatusTooltip->IsVisible() && StatusDetailSignature == Signature)
    {
        UpdateStatusTooltipPlacement();
        return;
    }
    StatusDetailSignature = Signature;
    ActiveStatusKey = Key;

    const float Scale = ColdSteelUI::PixelScale(this);
    const FLinearColor BorderCol = Spec.bDangerTheme ? ColdSteelUI::Danger.CopyWithNewOpacity(0.62f) : ColdSteelUI::HUDGold.CopyWithNewOpacity(0.45f);
    StatusTooltip->SetBrush(ColdSteelUI::RoundedBrush(FLinearColor::Transparent, ColdSteelUI::PanelRadius / Scale, BorderCol, 1.f / Scale));
    if (StatusTooltipChrome.IsValid())
    {
        StatusTooltipChrome->SetAccentColor(Spec.bDangerTheme ? ColdSteelUI::Danger : ColdSteelUI::HUDGold);
    }

    if (StatusTooltipKicker) StatusTooltipKicker->SetText(FText::FromString(Spec.Kicker));
    if (StatusTooltipTitle) StatusTooltipTitle->SetText(FText::FromString(Spec.Title));
    if (StatusTooltipHeaderValue)
    {
        StatusTooltipHeaderValue->SetText(FText::FromString(Spec.Value));
        StatusTooltipHeaderValue->SetColorAndOpacity(Spec.bDangerTheme ? ColdSteelUI::Danger : ColdSteelUI::TextPrimary);
    }
    if (StatusTooltipBadgeBorder && StatusTooltipBadgeText)
    {
        if (Spec.Badge.IsEmpty())
        {
            StatusTooltipBadgeBorder->SetVisibility(ESlateVisibility::Collapsed);
        }
        else
        {
            StatusTooltipBadgeText->SetText(FText::FromString(Spec.Badge));
            StatusTooltipBadgeText->SetColorAndOpacity(Spec.bBadgeDanger ? FLinearColor::FromSRGBColor(FColor(255, 179, 190, 255)) : ColdSteelUI::NoticeDetail);
            StatusTooltipBadgeBorder->SetBrush(ColdSteelUI::RoundedBrush(
                Spec.bBadgeDanger ? FLinearColor::FromSRGBColor(FColor(255, 129, 147, 38)) : FLinearColor::FromSRGBColor(FColor(104, 213, 173, 30)),
                4.f / Scale,
                Spec.bBadgeDanger ? ColdSteelUI::Danger.CopyWithNewOpacity(0.50f) : ColdSteelUI::Success.CopyWithNewOpacity(0.35f),
                1.f / Scale));
            StatusTooltipBadgeBorder->SetVisibility(ESlateVisibility::HitTestInvisible);
        }
    }

    StatusTooltipBodyBox->ClearChildren();
    const float WrapW = ReferenceUnits(344.f);

    auto AddSectionTitle = [&](const FString& Label, bool bFirst)
    {
        auto* Row = WidgetTree->ConstructWidget<UHorizontalBox>();
        StatusTooltipBodyBox->AddChildToVerticalBox(Row)->SetPadding(FMargin(0, bFirst ? 0.f : ReferenceUnits(9), 0, ReferenceUnits(5)));
        auto* Txt = MakeReferenceText(Label, 12, ColdSteelUI::HUDGold, false, true);
        Txt->SetAutoWrapText(false);
        Row->AddChildToHorizontalBox(Txt)->SetVerticalAlignment(VAlign_Center);
        auto* Line = MakeSurface(ColdSteelUI::Border, 0.f, FLinearColor::Transparent, 0.f);
        auto* LineSz = WidgetTree->ConstructWidget<USizeBox>();
        LineSz->SetHeightOverride(ReferenceUnits(1));
        Line->SetContent(LineSz);
        auto* LSlot = Row->AddChildToHorizontalBox(Line);
        LSlot->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
        LSlot->SetVerticalAlignment(VAlign_Center);
        LSlot->SetPadding(FMargin(ReferenceUnits(8), 0, 0, 0));
    };

    bool bHasAnySection = false;

    // Section 1: Breakdown (two-column aligned)
    if (!Spec.Breakdown.IsEmpty())
    {
        AddSectionTitle(TEXT("数值构成"), !bHasAnySection);
        bHasAnySection = true;
        for (const ColdSteelStatusTooltip::FBreakdownRow& Item : Spec.Breakdown)
        {
            const bool bNeg = Item.Tone == ColdSteelStatusTooltip::ERowTone::Negative;
            auto* RowBg = MakeSurface(
                bNeg ? FLinearColor::FromSRGBColor(FColor(255, 129, 147, 26)) : FLinearColor::FromSRGBColor(FColor(255, 255, 255, 7)),
                ReferenceUnits(4), FLinearColor::Transparent, 0.f);
            RowBg->SetPadding(FMargin(ReferenceUnits(7), ReferenceUnits(3.5f)));
            StatusTooltipBodyBox->AddChildToVerticalBox(RowBg)->SetPadding(FMargin(0, 0, 0, ReferenceUnits(3)));
            auto* HB = WidgetTree->ConstructWidget<UHorizontalBox>();
            RowBg->SetContent(HB);
            auto* Lbl = MakeReferenceText(Item.Label, 13, bNeg ? FLinearColor::FromSRGBColor(FColor(255, 179, 190, 255)) : ColdSteelUI::TextSecondary);
            Lbl->SetAutoWrapText(false);
            HB->AddChildToHorizontalBox(Lbl)->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
            auto* Val = MakeReferenceText(Item.Value, 13, ToneToColor(Item.Tone), true, true);
            Val->SetAutoWrapText(false);
            Val->SetJustification(ETextJustify::Right);
            HB->AddChildToHorizontalBox(Val)->SetPadding(FMargin(ReferenceUnits(10), 0, 0, 0));
        }
    }

    // Section 2A: Concrete Impact Grid (for base attributes)
    if (!Spec.Impacts.IsEmpty())
    {
        AddSectionTitle(TEXT("当前实际收益"), !bHasAnySection);
        bHasAnySection = true;
        auto* Grid = WidgetTree->ConstructWidget<UUniformGridPanel>();
        Grid->SetSlotPadding(FMargin(ReferenceUnits(3), ReferenceUnits(2.5f)));
        StatusTooltipBodyBox->AddChildToVerticalBox(Grid);
        for (int32 I = 0; I < Spec.Impacts.Num(); ++I)
        {
            auto* Box = MakeSurface(FLinearColor::FromSRGBColor(FColor(16, 17, 21, 232)),
                ReferenceUnits(5), FLinearColor::FromSRGBColor(FColor(222, 222, 222, 24)), ReferenceUnits(1));
            Box->SetPadding(FMargin(ReferenceUnits(8), ReferenceUnits(5)));
            auto* HB = WidgetTree->ConstructWidget<UHorizontalBox>();
            Box->SetContent(HB);
            auto* K = MakeReferenceText(Spec.Impacts[I].Label, 12, ColdSteelUI::TextSecondary);
            K->SetAutoWrapText(false);
            HB->AddChildToHorizontalBox(K)->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
            auto* V = MakeReferenceText(Spec.Impacts[I].Value, 12.5f, ColdSteelUI::NoticeDetail, true, true);
            V->SetAutoWrapText(false);
            V->SetJustification(ETextJustify::Right);
            HB->AddChildToHorizontalBox(V)->SetPadding(FMargin(ReferenceUnits(6), 0, 0, 0));
            Grid->AddChildToUniformGrid(Box, I / 2, I % 2)->SetHorizontalAlignment(HAlign_Fill);
        }
    }

    // Section 2B: Tactical Conclusion Banner (e.g. Defense mitigation)
    if (!Spec.Conclusion.IsEmpty())
    {
        AddSectionTitle(TEXT("实战结论"), !bHasAnySection);
        bHasAnySection = true;
        auto* Banner = MakeSurface(FLinearColor::FromSRGBColor(FColor(199, 170, 112, 26)),
            ReferenceUnits(6), ColdSteelUI::HUDGold.CopyWithNewOpacity(0.35f), ReferenceUnits(1));
        Banner->SetPadding(FMargin(ReferenceUnits(10), ReferenceUnits(7)));
        auto* Txt = MakeReferenceText(Spec.Conclusion, 12.5f, ColdSteelUI::TextPrimary);
        Txt->SetAutoWrapText(true);
        Txt->SetWrapTextAt(WrapW - ReferenceUnits(18));
        Banner->SetContent(Txt);
        StatusTooltipBodyBox->AddChildToVerticalBox(Banner);
    }

    // Section 3: Clean Formulas (recessed dark card, full-width reading lines)
    if (!Spec.Formulas.IsEmpty())
    {
        AddSectionTitle(TEXT("计算口径"), !bHasAnySection);
        auto* FormulaBox = MakeSurface(FLinearColor::FromSRGBColor(FColor(14, 15, 18, 226)),
            ReferenceUnits(5), FLinearColor::FromSRGBColor(FColor(222, 222, 222, 22)), ReferenceUnits(1));
        FormulaBox->SetPadding(FMargin(ReferenceUnits(10), ReferenceUnits(7)));
        auto* FCol = WidgetTree->ConstructWidget<UVerticalBox>();
        FormulaBox->SetContent(FCol);
        for (int32 I = 0; I < Spec.Formulas.Num(); ++I)
        {
            auto* FTextRow = MakeReferenceText(Spec.Formulas[I], 12, ColdSteelUI::TextSecondary);
            FTextRow->SetAutoWrapText(true);
            FTextRow->SetWrapTextAt(WrapW - ReferenceUnits(18));
            FCol->AddChildToVerticalBox(FTextRow)->SetPadding(FMargin(0, I > 0 ? ReferenceUnits(3) : 0.f, 0, 0));
        }
        StatusTooltipBodyBox->AddChildToVerticalBox(FormulaBox);
    }

    StatusTooltip->SetVisibility(ESlateVisibility::HitTestInvisible);
    StatusTooltip->ForceLayoutPrepass();
    UpdateStatusTooltipPlacement();
}

void UColdSteelHUDWidget::HideStatusTooltip()
{
    ActiveStatusKey.Reset();
    StatusDetailSignature.Reset();
    if (GStatusTooltipPlaceCache.Owner.Get() == this) GStatusTooltipPlaceCache = {};
    if (StatusTooltip) StatusTooltip->SetVisibility(ESlateVisibility::Collapsed);
}

void UColdSteelHUDWidget::UpdateStatusTooltipPlacement()
{
    if (!StatusTooltipCanvasSlot || ActiveStatusKey.IsEmpty() || !CharacterRows.Contains(ActiveStatusKey)) return;
    const float Scale = ColdSteelUI::PixelScale(this);
    const FVector2D PhysicalViewport = UWidgetLayoutLibrary::GetViewportSize(this);
    const FVector2D Viewport = PhysicalViewport / Scale;
    const float Gap = ReferenceUnits(12);

    const auto* Row = CharacterRows[ActiveStatusKey].Get();
    const FGeometry& RowGeo = Row->GetCachedGeometry();
    const FVector2D RowTopLeft = GetCachedGeometry().AbsoluteToLocal(RowGeo.LocalToAbsolute(FVector2D::ZeroVector));
    const FVector2D RowSize = RowGeo.GetLocalSize();
    const FVector2D DrawerTopLeft = InventoryPanel
        ? GetCachedGeometry().AbsoluteToLocal(InventoryPanel->GetCachedGeometry().LocalToAbsolute(FVector2D::ZeroVector))
        : FVector2D::ZeroVector;
    const bool bStatusTut = UNewPlayerTutorialSubsystem::IsStatusTutorialActive(GetWorld());
    const FIntPoint QRow(FMath::RoundToInt(RowTopLeft.X), FMath::RoundToInt(RowTopLeft.Y));
    const FIntPoint QDrawer(FMath::RoundToInt(DrawerTopLeft.X), FMath::RoundToInt(DrawerTopLeft.Y));
    const FIntPoint QView(FMath::RoundToInt(PhysicalViewport.X), FMath::RoundToInt(PhysicalViewport.Y));
    if (GStatusTooltipPlaceCache.Owner.Get() == this
        && GStatusTooltipPlaceCache.Key == ActiveStatusKey
        && GStatusTooltipPlaceCache.DetailSig == StatusDetailSignature
        && GStatusTooltipPlaceCache.RowXY == QRow
        && GStatusTooltipPlaceCache.DrawerXY == QDrawer
        && GStatusTooltipPlaceCache.ViewPx == QView
        && GStatusTooltipPlaceCache.bStatusTutorial == bStatusTut)
    {
        return;
    }
    GStatusTooltipPlaceCache.Owner = this;
    GStatusTooltipPlaceCache.Key = ActiveStatusKey;
    GStatusTooltipPlaceCache.DetailSig = StatusDetailSignature;
    GStatusTooltipPlaceCache.RowXY = QRow;
    GStatusTooltipPlaceCache.DrawerXY = QDrawer;
    GStatusTooltipPlaceCache.ViewPx = QView;
    GStatusTooltipPlaceCache.bStatusTutorial = bStatusTut;

    const float DesiredW = FMath::Min(ReferenceUnits(384.f), Viewport.X - Gap * 2.f);
    StatusTooltipCanvasSlot->SetSize(FVector2D(DesiredW, ReferenceUnits(120.f)));
    StatusTooltip->ForceLayoutPrepass();
    FVector2D Extent(DesiredW, FMath::Clamp(StatusTooltip->GetDesiredSize().Y, ReferenceUnits(110.f), Viewport.Y - Gap * 2.f));

    // Prefer docking cleanly to the left of the entire right-hand Status Drawer so neither column is covered.
    float X = RowTopLeft.X - Extent.X - Gap;
    float Y = RowTopLeft.Y;
    if (InventoryPanel)
    {
        if (DrawerTopLeft.X >= Extent.X + Gap * 2.f)
        {
            X = DrawerTopLeft.X - Extent.X - Gap;
        }
        else
        {
            // Narrow viewport / warehouse open: dock to opposite side of hovered row inside drawer.
            const float LeftCand = RowTopLeft.X - Extent.X - Gap;
            const float RightCand = RowTopLeft.X + RowSize.X + Gap;
            if (LeftCand >= Gap) X = LeftCand;
            else if (RightCand + Extent.X <= Viewport.X - Gap) X = RightCand;
            else
            {
                X = FMath::Clamp(RowTopLeft.X, Gap, FMath::Max(Gap, Viewport.X - Extent.X - Gap));
                Y = (RowTopLeft.Y + RowSize.Y + Gap + Extent.Y <= Viewport.Y - Gap)
                    ? (RowTopLeft.Y + RowSize.Y + Gap)
                    : (RowTopLeft.Y - Extent.Y - Gap);
            }
        }
    }

    float MinY = Gap;
    if (bStatusTut && PhysicalViewport.X >= 1540.f)
    {
        // Keep the top tutorial guidance banner uncovered when hovering top-most vital rows during attribute tutorial.
        const FColdSteelHUDLayout Layout(PhysicalViewport.X);
        const float BannerClearY = (Layout.TargetTop + 132.f) / Scale;
        if (Viewport.Y - Extent.Y - Gap >= BannerClearY)
        {
            MinY = FMath::Max(Gap, BannerClearY);
        }
    }

    X = FMath::Clamp(X, Gap, FMath::Max(Gap, Viewport.X - Extent.X - Gap));
    Y = FMath::Clamp(Y, MinY, FMath::Max(MinY, Viewport.Y - Extent.Y - Gap));
    StatusTooltipCanvasSlot->SetAnchors(FAnchors(0.f, 0.f));
    StatusTooltipCanvasSlot->SetPosition(FVector2D(X, Y));
    StatusTooltipCanvasSlot->SetSize(Extent);
}
