#include "ColdSteelAmmoReadout.h"
#include "../Weapons/WoodenTorchItem.h"
#include "../Weapons/WoodenTorchComponent.h"
#include "../Weapons/PojunGrip.h"
#include "ColdSteelStatusModel.h"
#include "ColdSteelUIStyle.h"
#include "ColdSteelHUDGlass.h"
#include "../Weapons/WeaponStatEvaluation.h"
#include "../FPSGAMECharacter.h"
#include "../Weapons/PistolDualWieldComponent.h"
#include "../Weapons/GunsmithSystem.h"
#include "Engine/GameInstance.h"
#include "../Weapons/FullAutoTrigger.h"
#include "../Weapons/M4EnergyAccelerator.h"
#include "../Weapons/M4EnergyAcceleratorComponent.h"
#include "../Weapons/M16AstralOrrery.h"
#include "../Weapons/M16AstralOrreryComponent.h"
#include "../Weapons/Bow/BowWeaponComponent.h"
#include "Blueprint/WidgetTree.h"
#include "Components/BackgroundBlur.h"
#include "Components/Border.h"
#include "Components/HorizontalBox.h"
#include "Components/HorizontalBoxSlot.h"
#include "Components/NativeWidgetHost.h"
#include "Components/VerticalBox.h"
#include "Components/VerticalBoxSlot.h"
#include "Components/TextBlock.h"
#include "Components/CanvasPanelSlot.h"
#include "Components/SizeBox.h"
#include "GameFramework/PlayerController.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "Rendering/DrawElements.h"
#include "Widgets/SLeafWidget.h"

namespace
{
class SColdSteelAmmoDivider final : public SLeafWidget
{
public:
    SLATE_BEGIN_ARGS(SColdSteelAmmoDivider) {}
    SLATE_END_ARGS()
    void Construct(const FArguments&) { SetVisibility(EVisibility::HitTestInvisible); }
    virtual FVector2D ComputeDesiredSize(float) const override { return FVector2D(40.f, 7.f); }
    virtual int32 OnPaint(const FPaintArgs&, const FGeometry& G, const FSlateRect&,
        FSlateWindowElementList& Out, int32 Layer, const FWidgetStyle& Style, bool) const override
    {
        const FVector2D Sz = G.GetLocalSize();
        const float W = float(Sz.X), H = float(Sz.Y);
        if (W <= 12.f || H <= 1.f) return Layer;
        const float TintA = Style.GetColorAndOpacityTint().A;
        const float MidY = H * 0.5f;
        const FLinearColor EdgeCol(ColdSteelUI::HUDGold.R, ColdSteelUI::HUDGold.G, ColdSteelUI::HUDGold.B, 0.12f * TintA);
        const FLinearColor MidCol(ColdSteelUI::HUDGold.R, ColdSteelUI::HUDGold.G, ColdSteelUI::HUDGold.B, 0.58f * TintA);
        TArray<FSlateGradientStop> Stops;
        Stops.Emplace(FVector2f(0.f, 0.f), EdgeCol);
        Stops.Emplace(FVector2f(W * 0.5f, 0.f), MidCol);
        Stops.Emplace(FVector2f(W, 0.f), EdgeCol);
        FSlateDrawElement::MakeGradient(Out, Layer,
            G.ToPaintGeometry(FVector2D(W, 1.f), FSlateLayoutTransform(FVector2D(0.f, MidY - 0.5f))),
            Stops, Orient_Vertical, ESlateDrawEffect::None, FVector4f(0.f));

        const float Cx = W * 0.5f;
        const float R = FMath::Min(2.4f, H * 0.42f);
        const FLinearColor PipCol = ColdSteelUI::HUDGoldLight.CopyWithNewOpacity(0.86f * TintA);
        FSlateDrawElement::MakeLines(Out, Layer + 1, G.ToPaintGeometry(),
            { FVector2D(Cx, MidY - R), FVector2D(Cx + R, MidY), FVector2D(Cx, MidY + R),
              FVector2D(Cx - R, MidY), FVector2D(Cx, MidY - R) },
            ESlateDrawEffect::None, PipCol, true, 1.15f);
        return Layer + 1;
    }
};

}

class SColdSteelAmmoProgressBar final : public SLeafWidget
{
public:
    SLATE_BEGIN_ARGS(SColdSteelAmmoProgressBar) {}
    SLATE_END_ARGS()
    void Construct(const FArguments&) { SetVisibility(EVisibility::HitTestInvisible); }

    void SetState(float InRatio, uint8 InAlert, bool bInReloading)
    {
        const float Clamped = FMath::Clamp(InRatio, 0.f, 1.f);
        if (FMath::IsNearlyEqual(Ratio, Clamped, 0.002f) && Alert == InAlert && bReloading == bInReloading) return;
        Ratio = Clamped;
        Alert = InAlert;
        bReloading = bInReloading;
        Invalidate(EInvalidateWidgetReason::Paint);
    }

    virtual FVector2D ComputeDesiredSize(float) const override { return FVector2D(120.f, 4.f); }

    virtual int32 OnPaint(const FPaintArgs&, const FGeometry& G, const FSlateRect&,
        FSlateWindowElementList& Out, int32 Layer, const FWidgetStyle& Style, bool) const override
    {
        const FVector2D Sz = G.GetLocalSize();
        if (Sz.X <= 4.f || Sz.Y <= 1.f) return Layer;
        const FLinearColor Tint = Style.GetColorAndOpacityTint();
        const float Radius = FMath::Min(2.f, float(Sz.Y) * 0.5f);

        const FSlateBrush Track = ColdSteelUI::RoundedBrush(FLinearColor::White, Radius,
            FLinearColor(1.f, 1.f, 1.f, 0.08f) * Tint, 1.f);
        FSlateDrawElement::MakeBox(Out, Layer, G.ToPaintGeometry(), &Track, ESlateDrawEffect::None,
            FLinearColor::FromSRGBColor(FColor(12, 13, 16, 224)) * Tint);

        const float FillW = (float(Sz.X) - 2.f) * Ratio;
        if (FillW > 0.5f)
        {
            const FLinearColor LeftCol = bReloading
                ? FLinearColor::FromSRGBColor(FColor(92, 118, 138, 255))
                : Alert >= 2 ? FLinearColor::FromSRGBColor(FColor(156, 54, 68, 255))
                : Alert == 1 ? FLinearColor::FromSRGBColor(FColor(166, 109, 40, 255))
                : FLinearColor::FromSRGBColor(FColor(138, 114, 68, 255));
            const FLinearColor RightCol = bReloading
                ? FLinearColor::FromSRGBColor(FColor(186, 214, 232, 255))
                : Alert >= 2 ? ColdSteelUI::Danger
                : Alert == 1 ? ColdSteelUI::Warning
                : ColdSteelUI::HUDGoldLight;

            TArray<FSlateGradientStop> Stops;
            Stops.Emplace(FVector2f(0.f, 0.f), LeftCol * Tint);
            Stops.Emplace(FVector2f(FillW, 0.f), RightCol * Tint);
            FSlateDrawElement::MakeGradient(Out, Layer + 1,
                G.ToPaintGeometry(FVector2D(FillW, FMath::Max(1.f, float(Sz.Y) - 2.f)),
                    FSlateLayoutTransform(FVector2D(1.f, 1.f))),
                Stops, Orient_Vertical, ESlateDrawEffect::None, FVector4f(FMath::Max(0.f, Radius - 0.5f)));

            if (Ratio > 0.02f && Ratio < 0.995f)
            {
                const float FlareW = FMath::Min(FillW, 3.f);
                TArray<FSlateGradientStop> Flare;
                Flare.Emplace(FVector2f(0.f, 0.f), FLinearColor(1.f, 0.96f, 0.86f, 0.f));
                Flare.Emplace(FVector2f(FlareW, 0.f), FLinearColor(1.f, 0.97f, 0.88f, 0.90f) * Tint);
                FSlateDrawElement::MakeGradient(Out, Layer + 2,
                    G.ToPaintGeometry(FVector2D(FlareW, FMath::Max(1.f, float(Sz.Y) - 2.f)),
                        FSlateLayoutTransform(FVector2D(1.f + FillW - FlareW, 1.f))),
                    Flare, Orient_Vertical, ESlateDrawEffect::None, FVector4f(0.f));
            }
        }
        return Layer + 2;
    }

private:
    float Ratio = 0.f;
    uint8 Alert = 0;
    bool bReloading = false;
};

namespace
{
USizeBox* MakeGoldDivider(UWidgetTree* Tree, UVerticalBox* Parent)
{
    auto* Box = Tree->ConstructWidget<USizeBox>();
    auto* Host = Tree->ConstructWidget<UNativeWidgetHost>();
    Host->SetVisibility(ESlateVisibility::HitTestInvisible);
    Host->SetContent(SNew(SColdSteelAmmoDivider));
    Box->SetContent(Host);
    Parent->AddChildToVerticalBox(Box);
    return Box;
}
}

void UColdSteelAmmoReadout::NativeOnInitialized()
{
    Super::NativeOnInitialized();
    SetIsFocusable(false);
    SetVisibility(ESlateVisibility::HitTestInvisible);
    bPreview = FParse::Param(FCommandLine::Get(), TEXT("AmmoReadoutAudit"));

    LayoutBox = WidgetTree->ConstructWidget<USizeBox>();
    WidgetTree->RootWidget = LayoutBox;

    SurfaceBlur = WidgetTree->ConstructWidget<UBackgroundBlur>();
    SurfaceBlur->SetPadding(FMargin(0));
    SurfaceBlur->SetBlurStrength(ColdSteelHUDGlass::BlurStrength(false));
    SurfaceBlur->SetOverrideAutoRadiusCalculation(true);
    SurfaceBlur->SetBlurRadius(ColdSteelHUDGlass::BlurRadius(false));
    SurfaceBlur->SetApplyAlphaToBlur(true);
    LayoutBox->SetContent(SurfaceBlur);

    Surface = WidgetTree->ConstructWidget<UBorder>();
    SurfaceBlur->SetContent(Surface);
    Surface->SetHorizontalAlignment(HAlign_Fill);
    Surface->SetVerticalAlignment(VAlign_Fill);

    auto* Content = WidgetTree->ConstructWidget<UVerticalBox>();
    Surface->SetContent(Content);
    BuildWeaponSection(Content, false);
    HandSeparator = MakeGoldDivider(WidgetTree, Content);
    BuildWeaponSection(Content, true);
    SetDualVisible(false);
    UpdateLayout(PreferredWidth, ColdSteelUI::HUDGap);
    Present(TEXT("未装备武器"), TEXT(""), 0, 0, 0, false, false);
}

void UColdSteelAmmoReadout::BuildWeaponSection(UVerticalBox* Parent, bool bOffhand)
{
    const float S = ColdSteelUI::PixelScale(this);
    auto Text = [&](float Pixels, bool Numeric = false, bool Bold = false)
    {
        auto* T = WidgetTree->ConstructWidget<UTextBlock>();
        T->SetFont(Numeric ? ColdSteelUI::NumberFont(Pixels * .75f / S, Bold) : ColdSteelUI::TextFont(Pixels * .75f / S, Bold));
        T->SetColorAndOpacity(ColdSteelUI::TextSecondary);
        return T;
    };

    auto& Name = bOffhand ? OffhandName : Weapon;
    auto& Detail = bOffhand ? OffhandCalibre : Calibre;
    auto& Rounds = bOffhand ? OffhandAmmo : Current;
    auto& Reserve = bOffhand ? OffhandSpare : Spare;
    auto& RoundLabel = bOffhand ? OffhandMagazineLabel : MagazineLabel;
    auto& SpareLabel = bOffhand ? OffhandReserveLabel : ReserveLabel;
    auto& Divider = bOffhand ? OffhandSeparator : Separator;
    auto& Values = bOffhand ? OffhandNumbers : Numbers;

    auto* Content = WidgetTree->ConstructWidget<UVerticalBox>();
    Parent->AddChildToVerticalBox(Content);
    if (bOffhand) OffhandSection = Content;

    Name = Text(16, false, true);
    Name->SetColorAndOpacity(ColdSteelUI::TextPrimary);
    Name->SetAutoWrapText(false);
    auto* HeaderRow = WidgetTree->ConstructWidget<UHorizontalBox>();
    Content->AddChildToVerticalBox(HeaderRow);
    auto* NameSlot = HeaderRow->AddChildToHorizontalBox(Name);
    NameSlot->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
    NameSlot->SetVerticalAlignment(VAlign_Center);

    auto& FireBadge = bOffhand ? OffhandFireModeBadge : FireModeBadge;
    auto& FireBadgeText = bOffhand ? OffhandFireModeBadgeText : FireModeBadgeText;
    FireBadge = WidgetTree->ConstructWidget<UBorder>();
    FireBadge->SetBrush(ColdSteelUI::RoundedBrush(ColdSteelUI::HUDChipFill, 4.f / S, ColdSteelUI::HUDGoldRim, 1.f / S));
    FireBadgeText = Text(11, false, true);
    FireBadgeText->SetColorAndOpacity(ColdSteelUI::HUDGoldLight);
    FireBadgeText->SetAutoWrapText(false);
    FireBadge->SetContent(FireBadgeText);
    FireBadge->SetVisibility(ESlateVisibility::Collapsed);
    auto* FireBadgeSlot = HeaderRow->AddChildToHorizontalBox(FireBadge);
    FireBadgeSlot->SetVerticalAlignment(VAlign_Center);

    if (!bOffhand)
    {
        ModeBadge = WidgetTree->ConstructWidget<UBorder>();
        ModeBadge->SetBrush(ColdSteelUI::RoundedBrush(ColdSteelUI::HUDChipFill, 4.f / S, ColdSteelUI::HUDGoldRim, 1.f / S));
        ModeBadgeText = Text(11, false, true);
        ModeBadgeText->SetColorAndOpacity(ColdSteelUI::HUDGoldLight);
        ModeBadgeText->SetAutoWrapText(false);
        ModeBadge->SetContent(ModeBadgeText);
        ModeBadge->SetVisibility(ESlateVisibility::Collapsed);
        auto* BadgeSlot = HeaderRow->AddChildToHorizontalBox(ModeBadge);
        BadgeSlot->SetVerticalAlignment(VAlign_Center);
    }

    Detail = Text(12);
    Detail->SetAutoWrapText(false);
    Content->AddChildToVerticalBox(Detail);

    Divider = MakeGoldDivider(WidgetTree, Content);

    Values = WidgetTree->ConstructWidget<UHorizontalBox>();
    Content->AddChildToVerticalBox(Values);

    auto* MagazineColumn = WidgetTree->ConstructWidget<UVerticalBox>();
    auto* MagazineSlot = Values->AddChildToHorizontalBox(MagazineColumn);
    MagazineSlot->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
    RoundLabel = Text(12);
    RoundLabel->SetText(FText::FromString(TEXT("弹匣")));
    MagazineColumn->AddChildToVerticalBox(RoundLabel);

    Rounds = Text(bOffhand ? 22 : 28, true, true);
    Rounds->SetAutoWrapText(false);
    if (!bOffhand)
    {
        auto* MagNumRow = WidgetTree->ConstructWidget<UHorizontalBox>();
        MagazineColumn->AddChildToVerticalBox(MagNumRow);
        auto* RSlot = MagNumRow->AddChildToHorizontalBox(Rounds);
        RSlot->SetVerticalAlignment(VAlign_Bottom);

        CapacityText = Text(13, true, true);
        CapacityText->SetColorAndOpacity(ColdSteelUI::TextTertiary);
        CapacityText->SetAutoWrapText(false);
        CapacityText->SetVisibility(ESlateVisibility::Collapsed);
        auto* CapSlot = MagNumRow->AddChildToHorizontalBox(CapacityText);
        CapSlot->SetVerticalAlignment(VAlign_Bottom);
    }
    else
    {
        MagazineColumn->AddChildToVerticalBox(Rounds);
    }

    auto* ReserveColumn = WidgetTree->ConstructWidget<UVerticalBox>();
    auto* ResColSlot = Values->AddChildToHorizontalBox(ReserveColumn);
    ResColSlot->SetSize(FSlateChildSize(ESlateSizeRule::Automatic));
    ResColSlot->SetVerticalAlignment(VAlign_Bottom);
    SpareLabel = Text(12);
    SpareLabel->SetText(FText::FromString(TEXT("备弹")));
    SpareLabel->SetJustification(ETextJustify::Right);
    ReserveColumn->AddChildToVerticalBox(SpareLabel);
    Reserve = Text(20, true, true);
    Reserve->SetAutoWrapText(false);
    Reserve->SetJustification(ETextJustify::Right);
    ReserveColumn->AddChildToVerticalBox(Reserve);

    auto& BarSize = bOffhand ? OffhandAmmoBarSize : AmmoBarSize;
    BarSize = WidgetTree->ConstructWidget<USizeBox>();
    auto* BarHost = WidgetTree->ConstructWidget<UNativeWidgetHost>();
    BarHost->SetVisibility(ESlateVisibility::HitTestInvisible);
    TSharedRef<SColdSteelAmmoProgressBar> Bar = SNew(SColdSteelAmmoProgressBar);
    AmmoProgressBars[bOffhand ? 1 : 0] = Bar;
    BarHost->SetContent(Bar);
    BarSize->SetContent(BarHost);
    BarSize->SetVisibility(ESlateVisibility::Collapsed);
    Content->AddChildToVerticalBox(BarSize);
    if (!bOffhand)
    {
        BuildStaffDetails(Content);
    }
    else
    {
        FocusEffects = Text(12);
        FocusEffects->SetAutoWrapText(false);
        Content->AddChildToVerticalBox(FocusEffects);
        FocusEffects->SetVisibility(ESlateVisibility::Collapsed);
    }
}

void UColdSteelAmmoReadout::SetTextIfChanged(UTextBlock* Block, const FString& Value)
{
    if (Block && Block->GetText().ToString() != Value) Block->SetText(FText::FromString(Value));
}

void UColdSteelAmmoReadout::SetColorIfChanged(UTextBlock* Block, const FLinearColor& Color)
{
    if (!Block) return;
    if (const FLinearColor* Prev = CachedTextColors.Find(Block); Prev && Prev->Equals(Color, 1e-4f)) return;
    CachedTextColors.Add(Block, Color);
    Block->SetColorAndOpacity(Color);
}

void UColdSteelAmmoReadout::SetBadge(UBorder* Badge, UTextBlock* TextBlock, FString& CachedText, FLinearColor& CachedBorder,
    const FString& Label, const FLinearColor& TextCol, const FLinearColor& BorderCol)
{
    if (!Badge || !TextBlock) return;
    const ESlateVisibility TargetVis = Label.IsEmpty() ? ESlateVisibility::Collapsed : ESlateVisibility::HitTestInvisible;
    if (Badge->GetVisibility() != TargetVis) Badge->SetVisibility(TargetVis);
    if (Label.IsEmpty()) return;
    if (CachedText != Label)
    {
        CachedText = Label;
        TextBlock->SetText(FText::FromString(Label));
    }
    SetColorIfChanged(TextBlock, TextCol);
    if (!CachedBorder.Equals(BorderCol, 1e-3f))
    {
        CachedBorder = BorderCol;
        const float S = ColdSteelUI::PixelScale(this);
        Badge->SetBrush(ColdSteelUI::RoundedBrush(ColdSteelUI::HUDChipFill, 4.f / S, BorderCol, 1.f / S));
    }
}

void UColdSteelAmmoReadout::SetModeBadge(const FString& Label, const FLinearColor& TextCol, const FLinearColor& BorderCol)
{
    SetBadge(ModeBadge, ModeBadgeText, LastModeBadgeText, LastModeBadgeBorder, Label, TextCol, BorderCol);
}

void UColdSteelAmmoReadout::SetFireModeBadge(bool bOffhand, const FString& Label, bool bAutomatic, bool bEnergySemi)
{
    static const FLinearColor SemiAutoText = FLinearColor::FromSRGBColor(FColor(186, 214, 232, 255));
    static const FLinearColor SemiAutoRim = FLinearColor::FromSRGBColor(FColor(113, 148, 172, 165));
    static const FLinearColor EnergySemiText(0.38f, 0.90f, 1.0f, 1.f);
    static const FLinearColor EnergySemiRim(0.20f, 0.74f, 0.96f, 0.85f);
    const FLinearColor& TextCol = bAutomatic ? ColdSteelUI::HUDGoldLight : (bEnergySemi ? EnergySemiText : SemiAutoText);
    const FLinearColor& BorderCol = bAutomatic ? ColdSteelUI::HUDGoldRim : (bEnergySemi ? EnergySemiRim : SemiAutoRim);
    SetBadge(
        bOffhand ? OffhandFireModeBadge : FireModeBadge,
        bOffhand ? OffhandFireModeBadgeText : FireModeBadgeText,
        bOffhand ? LastOffhandFireModeBadgeText : LastFireModeBadgeText,
        bOffhand ? LastOffhandFireModeBadgeBorder : LastFireModeBadgeBorder,
        Label, TextCol, BorderCol);
}

void UColdSteelAmmoReadout::SetCapacityReadout(const FString& Suffix)
{
    if (!CapacityText) return;
    const ESlateVisibility TargetVis = Suffix.IsEmpty() ? ESlateVisibility::Collapsed : ESlateVisibility::HitTestInvisible;
    if (CapacityText->GetVisibility() != TargetVis) CapacityText->SetVisibility(TargetVis);
    if (!Suffix.IsEmpty()) SetTextIfChanged(CapacityText, Suffix);
}

void UColdSteelAmmoReadout::SetAmmoProgress(bool bShow, float Ratio, uint8 InAlertLevel, bool bReloading, bool bOffhand)
{
    // Only the shared panel rim reflects the most urgent warning. Each bar follows its own gun.
    AlertLevel = bOffhand ? FMath::Max(AlertLevel, InAlertLevel) : InAlertLevel;
    auto* BarSize = bOffhand ? OffhandAmmoBarSize.Get() : AmmoBarSize.Get();
    if (!BarSize) return;
    const ESlateVisibility TargetVis = bShow ? ESlateVisibility::HitTestInvisible : ESlateVisibility::Collapsed;
    if (BarSize->GetVisibility() != TargetVis) BarSize->SetVisibility(TargetVis);
    if (bShow)
    {
        if (const auto Bar = AmmoProgressBars[bOffhand ? 1 : 0].Pin())
            Bar->SetState(Ratio, InAlertLevel, bReloading);
    }
}

void UColdSteelAmmoReadout::SetCurrentLargeMode(bool bLarge)
{
    if (bCurrentLargeNumber == bLarge || !Current) return;
    bCurrentLargeNumber = bLarge;
    const float S = ColdSteelUI::PixelScale(this);
    Current->SetFont(ColdSteelUI::NumberFont((bTwoGunLayout ? 24.f : bLarge ? 28.f : 22.f) * .75f / S, true));
}

void UColdSteelAmmoReadout::SetDualVisible(bool Visible)
{
    const auto SectionVisibility = Visible ? ESlateVisibility::HitTestInvisible : ESlateVisibility::Collapsed;
    if (OffhandSection->GetVisibility() == SectionVisibility && HandSeparator->GetVisibility() == SectionVisibility) return;
    OffhandSection->SetVisibility(SectionVisibility);
    HandSeparator->SetVisibility(SectionVisibility);
    InvalidateLayoutAndVolatility();
}

void UColdSteelAmmoReadout::UpdateLayout(float WidthPixels, float BottomPixels)
{
    const float S = ColdSteelUI::PixelScale(this);
    if (auto* CanvasSlot = Cast<UCanvasPanelSlot>(Slot))
    {
        if (!bSlotAutoSizeSet) { CanvasSlot->SetAutoSize(true); bSlotAutoSizeSet = true; }
        const FVector2D TargetPos(-ColdSteelUI::HUDGap / S, -BottomPixels / S);
        if (!LastSlotPosition.Equals(TargetPos, 0.05f)) { CanvasSlot->SetPosition(TargetPos); LastSlotPosition = TargetPos; }
    }
    const float TargetBlur = ColdSteelHUDGlass::BlurStrength(false);
    const bool bBlurChanged = SurfaceBlur && !FMath::IsNearlyEqual(SurfaceBlur->GetBlurStrength(), TargetBlur, 1e-2f);
    if (!LayoutBox || (FMath::IsNearlyEqual(LayoutWidth, WidthPixels) && FMath::IsNearlyEqual(LayoutScale, S) && !bBlurChanged)) return;
    LayoutWidth = WidthPixels;
    LayoutScale = S;

    LayoutBox->SetWidthOverride(WidthPixels / S);
    LayoutBox->SetMinDesiredHeight((bTwoGunLayout ? 246.f : 124.f) / S);
    if (SurfaceBlur)
    {
        SurfaceBlur->SetBlurStrength(ColdSteelHUDGlass::BlurStrength(false));
        SurfaceBlur->SetBlurRadius(ColdSteelHUDGlass::BlurRadius(false));
        SurfaceBlur->SetCornerRadius(FVector4(10.f / S));
        SurfaceBlur->SetLowQualityFallbackBrush(ColdSteelUI::RoundedBrush(ColdSteelUI::GlassFallback, 10.f / S));
    }
    Surface->SetBrush(ColdSteelUI::RoundedBrush(ColdSteelHUDGlass::SurfaceTint(false), 10.f / S, ColdSteelUI::HUDGlassBorder, 1.f / S));
    Surface->SetPadding(FMargin(14.f / S, 11.f / S, 14.f / S, 12.f / S));

    auto UpdateBadgeLayout = [&](UBorder* Badge, UTextBlock* TextBlock, const FLinearColor& CachedBorder)
    {
        if (!Badge || !TextBlock) return;
        Badge->SetPadding(FMargin(6.f / S, 1.5f / S));
        const FLinearColor BadgeEdge = CachedBorder.A > 0.01f ? CachedBorder : ColdSteelUI::HUDGoldRim;
        Badge->SetBrush(ColdSteelUI::RoundedBrush(ColdSteelUI::HUDChipFill, 4.f / S, BadgeEdge, 1.f / S));
        TextBlock->SetFont(ColdSteelUI::TextFont(11.f * .75f / S, true));
        if (auto* BSlot = Cast<UHorizontalBoxSlot>(Badge->Slot)) BSlot->SetPadding(FMargin(6.f / S, 0, 0, 0));
    };
    UpdateBadgeLayout(FireModeBadge, FireModeBadgeText, LastFireModeBadgeBorder);
    UpdateBadgeLayout(OffhandFireModeBadge, OffhandFireModeBadgeText, LastOffhandFireModeBadgeBorder);
    UpdateBadgeLayout(ModeBadge, ModeBadgeText, LastModeBadgeBorder);

    UTextBlock* Names[] = { Weapon, OffhandName };
    UTextBlock* Details[] = { Calibre, OffhandCalibre };
    UTextBlock* Rounds[] = { Current, OffhandAmmo };
    UTextBlock* Reserves[] = { Spare, OffhandSpare };
    UTextBlock* RoundLabels[] = { MagazineLabel, OffhandMagazineLabel };
    UTextBlock* SpareLabels[] = { ReserveLabel, OffhandReserveLabel };
    USizeBox* Dividers[] = { Separator, OffhandSeparator };
    UHorizontalBox* ValueRows[] = { Numbers, OffhandNumbers };

    for (int32 Index = 0; Index < 2; ++Index)
    {
        Names[Index]->SetFont(ColdSteelUI::TextFont(16.f * .75f / S, true));
        Names[Index]->SetWrapTextAt(FMath::Max(1.f, WidthPixels - 28.f) / S);
        Details[Index]->SetFont(ColdSteelUI::TextFont(12.f * .75f / S));
        Details[Index]->SetWrapTextAt(FMath::Max(1.f, WidthPixels - 28.f) / S);
        Cast<UVerticalBoxSlot>(Details[Index]->Slot)->SetPadding(FMargin(0, 3.f / S, 0, 0));
        Dividers[Index]->SetHeightOverride(7.f / S);
        Cast<UVerticalBoxSlot>(Dividers[Index]->Slot)->SetPadding(FMargin(0, 5.f / S, 0, 5.f / S));
        RoundLabels[Index]->SetFont(ColdSteelUI::TextFont(11.5f * .75f / S));
        SpareLabels[Index]->SetFont(ColdSteelUI::TextFont(11.5f * .75f / S));
        const float MagPx = bTwoGunLayout ? 24.f : (Index == 0 && bCurrentLargeNumber ? 28.f : 22.f);
        Rounds[Index]->SetFont(ColdSteelUI::NumberFont(MagPx * .75f / S, true));
        Reserves[Index]->SetFont(Index == 0 && bReserveStatusText
            ? ColdSteelUI::TextFont(15.f * .75f / S)
            : ColdSteelUI::NumberFont((bTwoGunLayout ? 24.f : 20.f) * .75f / S, true));
        if (Index == 0 && CapacityText)
        {
            CapacityText->SetFont(ColdSteelUI::NumberFont(13.f * .75f / S, true));
            if (auto* CapSlot = Cast<UHorizontalBoxSlot>(CapacityText->Slot))
                CapSlot->SetPadding(FMargin(5.f / S, 0, 0, 3.f / S));
        }
        if (auto* MagRowSlot = Index == 0 && Rounds[0]->GetParent() ? Cast<UVerticalBoxSlot>(Rounds[0]->GetParent()->Slot) : Cast<UVerticalBoxSlot>(Rounds[Index]->Slot))
            MagRowSlot->SetPadding(FMargin(0, 2.f / S, 0, 0));
        Cast<UVerticalBoxSlot>(Reserves[Index]->Slot)->SetPadding(FMargin(0, 3.f / S, 0, 0));
        Cast<UHorizontalBoxSlot>(ValueRows[Index]->GetChildAt(0)->Slot)->SetPadding(FMargin(0, 0, 8.f / S, 0));
        Cast<UHorizontalBoxSlot>(ValueRows[Index]->GetChildAt(1)->Slot)->SetPadding(FMargin(8.f / S, 0, 0, 0));
    }
    for (auto* BarSize : { AmmoBarSize.Get(), OffhandAmmoBarSize.Get() })
    {
        BarSize->SetHeightOverride(4.f / S);
        if (auto* BarSlot = Cast<UVerticalBoxSlot>(BarSize->Slot))
            BarSlot->SetPadding(FMargin(0, 7.f / S, 0, 0));
    }
    HandSeparator->SetHeightOverride(7.f / S);
    Cast<UVerticalBoxSlot>(HandSeparator->Slot)->SetPadding(FMargin(0, 7.f / S, 0, 7.f / S));
    CooldownLabel->SetFont(ColdSteelUI::TextFont(12.f * .75f / S));
    RecoveryLabel->SetFont(ColdSteelUI::TextFont(12.f * .75f / S));
    CooldownValue->SetFont(ColdSteelUI::NumberFont(22.f * .75f / S, true));
    RecoveryValue->SetFont(bRecoveryStatusText ? ColdSteelUI::TextFont(15.f * .75f / S) : ColdSteelUI::NumberFont(20.f * .75f / S, true));
    Cast<UVerticalBoxSlot>(StaffDetails->Slot)->SetPadding(FMargin(0, 10.f / S, 0, 0));
    Cast<UVerticalBoxSlot>(CooldownValue->Slot)->SetPadding(FMargin(0, 2.f / S, 0, 0));
    Cast<UVerticalBoxSlot>(RecoveryValue->Slot)->SetPadding(FMargin(0, 2.f / S, 0, 0));
    Cast<UHorizontalBoxSlot>(StaffDetails->GetChildAt(0)->Slot)->SetPadding(FMargin(0, 0, 8.f / S, 0));
    Cast<UHorizontalBoxSlot>(StaffDetails->GetChildAt(1)->Slot)->SetPadding(FMargin(8.f / S, 0, 0, 0));
    UpdateStaffMagicLayout(S);
    FocusEffects->SetFont(ColdSteelUI::TextFont(12.f * .75f / S));
    Cast<UVerticalBoxSlot>(FocusEffects->Slot)->SetPadding(FMargin(0, 6.f / S, 0, 0));
}

void UColdSteelAmmoReadout::Present(const FString& Name, const FString& Ammo, int32 Magazine, int32 Reserve, int32 Capacity, bool Reloading, bool Equipped)
{
    SetReserveStatusText(false);
    SetCurrentLargeMode(true);
    SetTextIfChanged(ReserveLabel, TEXT("备弹"));
    const int32 M = FMath::Max(0, Magazine), R = FMath::Max(0, Reserve), C = FMath::Max(1, Capacity);
    const bool Low = M > 0 && M <= FMath::Max(1, FMath::CeilToInt(C * .2f));
    const uint8 Level = !Equipped ? 0u : Reloading ? 0u : M == 0 ? 2u : Low ? 1u : 0u;
    const FLinearColor Color = !Equipped ? ColdSteelUI::TextTertiary : Reloading ? ColdSteelUI::Accent : M == 0 ? ColdSteelUI::Danger : Low ? ColdSteelUI::Warning : ColdSteelUI::TextPrimary;
    SetTextIfChanged(Weapon, Equipped ? Name : TEXT("未装备武器"));
    SetTextIfChanged(Calibre, Equipped ? Ammo : TEXT(""));
    // Never abbreviate reserves; keep Current strictly "%02d" so audit fixtures remain compatible.
    SetTextIfChanged(Current, Equipped ? FString::Printf(TEXT("%02d"), M) : TEXT("--"));
    SetColorIfChanged(Current, Color);
    SetCapacityReadout(Equipped && Capacity > 0 ? FString::Printf(TEXT("/ %d"), C) : FString());
    SetTextIfChanged(Spare, Equipped ? FString::FromInt(R) : TEXT("--"));
    SetColorIfChanged(Spare, Equipped && R == 0 ? ColdSteelUI::Warning : ColdSteelUI::TextSecondary);
    SetAmmoProgress(Equipped && Capacity > 0, float(M) / float(C), Level, Reloading);
    if (!Equipped)
    {
        SetFireModeBadge(false, FString(), false);
        SetModeBadge(FString(), ColdSteelUI::HUDGoldLight, ColdSteelUI::HUDGoldRim);
    }
    else if (Reloading)
    {
        SetModeBadge(TEXT("换弹中"), ColdSteelUI::HUDGoldLight, ColdSteelUI::HUDGold);
    }
    else if (M == 0)
    {
        SetModeBadge(TEXT("弹匣空"), ColdSteelUI::Danger, FLinearColor::FromSRGBColor(FColor(255, 129, 147, 165)));
    }
    else if (Low)
    {
        SetModeBadge(TEXT("低弹量"), ColdSteelUI::Warning, FLinearColor::FromSRGBColor(FColor(240, 190, 113, 165)));
    }
    else
    {
        SetModeBadge(FString(), ColdSteelUI::HUDGoldLight, ColdSteelUI::HUDGoldRim);
    }
}

void UColdSteelAmmoReadout::SetReserveStatusText(bool Enabled)
{
    if (bReserveStatusText == Enabled) return;
    bReserveStatusText = Enabled;
    const float S = ColdSteelUI::PixelScale(this);
    Spare->SetFont(Enabled ? ColdSteelUI::TextFont(15.f * .75f / S) : ColdSteelUI::NumberFont(20.f * .75f / S, true));
}

void UColdSteelAmmoReadout::PresentDual(const FColdSteelItem& Main, const FColdSteelItem& Offhand,
    const UColdSteelStatusModel& Model, const AFPSGAMECharacter* Character)
{
    SetReserveStatusText(false);
    SetCurrentLargeMode(false);
    SetCapacityReadout(FString());
    UTextBlock* Names[] = { Weapon, OffhandName };
    UTextBlock* Details[] = { Calibre, OffhandCalibre };
    UTextBlock* Rounds[] = { Current, OffhandAmmo };
    UTextBlock* Reserves[] = { Spare, OffhandSpare };
    UTextBlock* RoundLabels[] = { MagazineLabel, OffhandMagazineLabel };
    UTextBlock* SpareLabels[] = { ReserveLabel, OffhandReserveLabel };
    if (!Character) Character = Model.RuntimePawn();
    const auto* Dual = Character ? Character->DualPistols.Get() : nullptr;
    for (int32 Index = 0; Index < 2; ++Index)
    {
        // Slot identity controls the layout even while the weapon components are being rebuilt.
        const auto& EquippedItem = Index == 0 ? Main : Offhand;
        const auto* Hand = Dual && Dual->IsPair() ? &Dual->Hand(Index) : nullptr;
        if (Hand && (Hand->Item.InstanceId != EquippedItem.InstanceId || Hand->Item.Definition != EquippedItem.Definition))
            Hand = nullptr;
        const auto& Gun = Hand ? Hand->Item : EquippedItem;
        int32 Capacity = Hand ? Hand->Stats.Capacity : 0;
        bool bSelectable = Hand && Hand->SelectableAutomatic;
        bool bAutomatic = Hand && Hand->Automatic;
        if (!Hand)
        {
            const auto* Gunsmith = GetGameInstance() ? GetGameInstance()->GetSubsystem<UGunsmithSystem>() : nullptr;
            if (Gunsmith && Gunsmith->Weapon(Gun.Definition))
            {
                const auto Parts = Gunsmith->Installed(Gun);
                Capacity = Gunsmith->Calculate(Gun.Definition, Parts, true).Capacity;
                bSelectable = FullAutoTrigger::Installed(Gun.Definition, Parts);
                bAutomatic = FullAutoTrigger::Automatic(Gun, bSelectable);
            }
        }
        const int32 Count = FMath::Max(0, Hand ? Hand->Rounds : Gun.Magazine);
        const bool bReloading = Hand && Hand->Reloading;
        const FString AmmoId = Model.AmmoDefinitionFor(Gun);
        const bool Unlimited = Character && Character->HasInfiniteReserveAmmoFor(AmmoId);
        const int64 Reserve = Model.PouchCount(AmmoId);
        const bool Low = Capacity > 0 && Count > 0 && Count <= FMath::Max(1, FMath::CeilToInt(Capacity * .2f));
        const uint8 HandAlert = bReloading ? 0u : Count == 0 ? 2u : Low ? 1u : 0u;
        SetAmmoProgress(Capacity > 0, Capacity > 0 ? float(Count) / Capacity : 0.f, HandAlert, bReloading, Index == 1);
        SetTextIfChanged(Names[Index], FString(Index == 0 ? TEXT("主手 · ") : TEXT("副手 · ")) + ColdSteelInventory::Text(Gun, TEXT("name")));
        SetFireModeBadge(Index == 1, bSelectable ? FullAutoTrigger::Hint(bAutomatic, Index) : FString(), bAutomatic);
        FString Detail = FString(Index == 0 ? TEXT("左键 · ") : TEXT("右键 · ")) + Model.AmmoLabel(AmmoId);
        if (Hand && !Hand->PendingAmmoType.IsEmpty())
            if (const auto* Target = Model.AmmoType(Hand->PendingAmmoType)) Detail += TEXT(" → ") + Target->Name;
        if (bReloading) Detail += TEXT(" · 换弹中");
        SetTextIfChanged(Details[Index], Detail);
        SetColorIfChanged(Details[Index], ColdSteelUI::TextSecondary);
        SetTextIfChanged(RoundLabels[Index], TEXT("弹匣"));
        SetTextIfChanged(SpareLabels[Index], TEXT("备弹"));
        SetTextIfChanged(Rounds[Index], Capacity > 0 ? FString::Printf(TEXT("%02d / %d"), Count, Capacity) : FString::FromInt(Count));
        SetColorIfChanged(Rounds[Index], bReloading ? ColdSteelUI::Accent : Count == 0 ? ColdSteelUI::Danger : Low ? ColdSteelUI::Warning : ColdSteelUI::TextPrimary);
        SetTextIfChanged(Reserves[Index], Unlimited ? TEXT("∞") : FString::Printf(TEXT("%lld"), Reserve));
        SetColorIfChanged(Reserves[Index], !Unlimited && Reserve == 0 ? ColdSteelUI::Warning : ColdSteelUI::TextSecondary);
    }
    SetModeBadge(TEXT("双持"), ColdSteelUI::HUDGoldLight, ColdSteelUI::HUDGoldRim);
}

void UColdSteelAmmoReadout::PresentStaffPistol(const FColdSteelItem& Staff, const UPistolDualWieldComponent& Dual, const UColdSteelStatusModel& Model)
{
    PresentStaff(Staff, Model, Model.RuntimePawn(), true);
    SetDualVisible(true);
    PresentOffhandPistol(Dual, Model);
}

void UColdSteelAmmoReadout::PresentOffhandPistol(const UPistolDualWieldComponent& Dual, const UColdSteelStatusModel& Model)
{
    const auto& Hand = Dual.Hand(1);
    SetTextIfChanged(OffhandName, FString(TEXT("副手 · ")) + ColdSteelInventory::Text(Hand.Item, TEXT("name")));
    SetFireModeBadge(true, Hand.SelectableAutomatic ? FullAutoTrigger::Hint(Hand.Automatic, 1) : FString(), Hand.Automatic);
    FString Detail = TEXT("右键 · ") + Model.AmmoLabel(Model.AmmoDefinitionFor(Hand.Item));
    if (!Hand.PendingAmmoType.IsEmpty()) if (const auto* Target = Model.AmmoType(Hand.PendingAmmoType)) Detail += TEXT(" → ") + Target->Name;
    if (Hand.Reloading) Detail += TEXT(" · 换弹中");
    else if (Dual.IsMeleePairBlocked()) Detail += Hand.ReloadQueued ? TEXT(" · 避让中，待换弹") : TEXT(" · 避让中");
    SetTextIfChanged(OffhandCalibre, Detail);
    SetColorIfChanged(OffhandCalibre, ColdSteelUI::TextSecondary);
    SetTextIfChanged(OffhandMagazineLabel, TEXT("弹匣"));
    SetTextIfChanged(OffhandReserveLabel, TEXT("备弹"));
    const bool Unlimited = Dual.InfiniteReserve(1);
    const int32 Count = FMath::Max(0, Hand.Rounds), Capacity = FMath::Max(1, Hand.Stats.Capacity), Reserve = FMath::Max(0, Dual.Reserve(1));
    const bool Low = Count > 0 && Count <= FMath::Max(1, FMath::CeilToInt(Capacity * .2f));
    const uint8 OffhandAlert = Hand.Reloading ? 0u : Count == 0 ? 2u : Low ? 1u : 0u;
    AlertLevel = FMath::Max(AlertLevel, OffhandAlert);
    SetTextIfChanged(OffhandAmmo, FString::Printf(TEXT("%02d / %d"), Count, Capacity));
    SetColorIfChanged(OffhandAmmo, Hand.Reloading ? ColdSteelUI::Accent : Count == 0 ? ColdSteelUI::Danger : Low ? ColdSteelUI::Warning : ColdSteelUI::TextPrimary);
    SetTextIfChanged(OffhandSpare, Unlimited ? TEXT("∞") : FString::FromInt(Reserve));
    SetColorIfChanged(OffhandSpare, !Unlimited && Reserve == 0 ? ColdSteelUI::Warning : ColdSteelUI::TextSecondary);
}

void UColdSteelAmmoReadout::PresentMelee(const FColdSteelItem& Item, const UColdSteelStatusModel& Model, const AFPSGAMECharacter* Character)
{
    const auto Readout = Model.MeleeStaminaReadout(Character);
    SetCurrentLargeMode(true);
    SetCapacityReadout(FString());
    SetAmmoProgress(false, 1.f, Readout.bUnlimitedAttacks ? 0u : Readout.AvailableAttacks == 0 ? 2u : Readout.AvailableAttacks == 1 ? 1u : 0u);
    SetFireModeBadge(false, FString(), false);
    SetModeBadge(TEXT("近战"), ColdSteelUI::HUDGoldLight, ColdSteelUI::HUDGoldRim);
    SetTextIfChanged(Weapon, ColdSteelInventory::Text(Item, TEXT("name")));
    SetTextIfChanged(Calibre, PojunGrip::Installed(Item) ? TEXT("破军长柄 · 双手锤式挥击") : ColdSteelInventory::IsTwoHandedBlunt(Item) ? TEXT("双手钝器 · 左键挥击") :
        ColdSteelInventory::IsOneHandedMelee(Item) ? TEXT("单手近战 · 左键挥砍") : TEXT("双手近战 · 左键挥砍"));
    SetTextIfChanged(MagazineLabel, TEXT("可普通攻击次数"));
    SetTextIfChanged(ReserveLabel, TEXT("体力回满时间"));
    SetTextIfChanged(Current, Readout.bUnlimitedAttacks ? TEXT("∞") : FString::FromInt(Readout.AvailableAttacks));
    SetColorIfChanged(Current, Readout.bUnlimitedAttacks ? ColdSteelUI::TextPrimary : Readout.AvailableAttacks == 0 ? ColdSteelUI::Danger : Readout.AvailableAttacks == 1 ? ColdSteelUI::Warning : ColdSteelUI::TextPrimary);
    SetReserveStatusText(Readout.bRecoveryPaused || Readout.bRecoveryDisabled);
    if (Readout.bRecoveryDisabled) SetTextIfChanged(Spare, TEXT("不恢复"));
    else if (Readout.bRecoveryPaused) SetTextIfChanged(Spare, TEXT("暂停恢复"));
    else SetTextIfChanged(Spare, FString::Printf(TEXT("%.1f s"), FMath::CeilToDouble(double(Readout.FullRecoverySeconds) * 10.) / 10.));
    SetColorIfChanged(Spare, Readout.bRecoveryDisabled ? ColdSteelUI::Warning : ColdSteelUI::TextSecondary);
}

void UColdSteelAmmoReadout::Refresh(const AFPSGAMECharacter* Character, const UColdSteelStatusModel* Model, bool MenuOpen)
{
    if (!Current) return;
    const ESlateVisibility RootVis = MenuOpen ? ESlateVisibility::Collapsed : ESlateVisibility::HitTestInvisible;
    if (GetVisibility() != RootVis) SetVisibility(RootVis);
    const auto* Item = Model ? Model->ActiveFirearm() : nullptr;
    const auto* ActiveTool = Model ? Model->ActiveProductionTool() : nullptr;
    // ActiveFirearm also promotes a lone offhand. Only a main slot with its paired pistol gets two rows.
    const auto* OffhandItem = Item && !ActiveTool && (Item->Cell == 6 || Item->Cell == 9) && ColdSteelInventory::IsDualPistol(*Item)
        ? Model->Equipped(Model->ActiveOffhandSlot()) : nullptr;
    const bool bPistolPair = OffhandItem && ColdSteelInventory::IsDualPistol(*OffhandItem);
    if (bTwoGunLayout != bPistolPair)
    {
        bTwoGunLayout = bPistolPair;
        LayoutWidth = -1.f; // Refresh both rows even when viewport size and DPI are unchanged.
        if (!bPistolPair) SetAmmoProgress(false, 0.f, 0u, false, true);
    }
    const bool StaffEquipped = Item && Model && !ActiveTool && ColdSteelInventory::Text(*Item, TEXT("weaponType")) == TEXT("staff");
    SetStaffVisible(StaffEquipped);
    const auto* Book = StaffEquipped ? Model->ActiveSpellbook() : nullptr;
    const ESlateVisibility FocusVis = Book ? ESlateVisibility::HitTestInvisible : ESlateVisibility::Collapsed;
    if (FocusEffects && FocusEffects->GetVisibility() != FocusVis) FocusEffects->SetVisibility(FocusVis);
    if (StaffEquipped)
    {
        SetFireModeBadge(false, FString(), false);
        const auto* StaffOffhand = Character ? Character->DualPistols.Get() : nullptr;
        if (StaffOffhand && StaffOffhand->IsOffhandOnly()) PresentStaffPistol(*Item, *StaffOffhand, *Model);
        else
        {
            SetFireModeBadge(true, FString(), false);
            PresentStaff(*Item, *Model, Character, Book != nullptr);
            SetDualVisible(Book != nullptr);
            if (Book) PresentSpellbook(*Book, *Model, Character);
        }
        return;
    }
    if (Character)
    {
        const int32 CompCount = Character->GetComponents().Num();
        if (CachedPawn.Get() != Character || CachedPawnComponents != CompCount)
        {
            CachedPawn = Character;
            CachedPawnComponents = CompCount;
            CachedBow = Character->FindComponentByClass<UBowWeaponComponent>();
            CachedTorch = Character->FindComponentByClass<UWoodenTorchComponent>();
        }
    }
    const auto* Bow = Character ? CachedBow.Get() : nullptr;
    if (Item && Model && Bow && Bow->IsEquipped() && !ActiveTool && ColdSteelInventory::IsBow(*Item))
    {
        SetReserveStatusText(false);
        SetDualVisible(false);
        SetCurrentLargeMode(true);
        SetCapacityReadout(FString());
        SetTextIfChanged(Weapon, ColdSteelInventory::Text(*Item, TEXT("name")));
        SetTextIfChanged(Calibre, Model->AmmoLabel(Bow->ArrowDefinition()));
        SetTextIfChanged(MagazineLabel, TEXT("拉距"));
        SetTextIfChanged(ReserveLabel, TEXT("箭袋"));
        const float DrawFrac = FMath::Clamp(Bow->DrawFraction(), 0.f, 1.f);
        SetTextIfChanged(Current, FString::Printf(TEXT("%d%%"), FMath::FloorToInt(DrawFrac * 100.f)));
        const bool Infinite = Character->HasInfiniteReserveAmmoFor(Bow->ArrowDefinition());
        SetTextIfChanged(Spare, Infinite ? TEXT("∞") : FString::Printf(TEXT("%lld"), Model->PouchCount(Bow->ArrowDefinition())));
        SetColorIfChanged(Current, Bow->IsDrawing() ? ColdSteelUI::HUDGoldLight : ColdSteelUI::TextPrimary);
        SetColorIfChanged(Spare, !Infinite && Bow->ArrowsInPouch() == 0 ? ColdSteelUI::Warning : ColdSteelUI::TextSecondary);
        SetAmmoProgress(true, DrawFrac, !Infinite && Bow->ArrowsInPouch() == 0 ? 1u : 0u, false);
        SetFireModeBadge(false, FString(), false);
        SetFireModeBadge(true, FString(), false);
        SetModeBadge(Bow->HasArrowNocked() ? TEXT("已搭箭") : TEXT("未搭箭"),
            Bow->HasArrowNocked() ? ColdSteelUI::HUDGoldLight : ColdSteelUI::TextSecondary,
            Bow->HasArrowNocked() ? ColdSteelUI::HUDGoldRim : ColdSteelUI::HUDGlassBorder);
        return;
    }
    if (Model && !ActiveTool)
    {
        const auto* LeftOnly = !Item && Character ? CachedTorch.Get() : nullptr;
        if ((Item && ColdSteelInventory::IsWoodenTorch(*Item)) || (LeftOnly && LeftOnly->HoldsLeft()))
        {
            SetCapacityReadout(FString());
            SetAmmoProgress(false, 0.f, 0u);
            SetFireModeBadge(false, FString(), false);
            SetModeBadge(TEXT("照明"), ColdSteelUI::Warning, FLinearColor::FromSRGBColor(FColor(240, 190, 113, 140)));
            SetTextIfChanged(Weapon, TEXT("火把"));
            SetTextIfChanged(Calibre, TEXT("手持火源 · 可副手配枪"));
            for (auto* Block : { MagazineLabel.Get(), ReserveLabel.Get(), Current.Get(), Spare.Get() }) SetTextIfChanged(Block, FString());
            const auto* Dual = Character ? Character->DualPistols.Get() : nullptr;
            const bool bOffhandPistol = Dual && Dual->IsMeleePair();
            SetDualVisible(bOffhandPistol);
            if (bOffhandPistol) PresentOffhandPistol(*Dual, *Model);
            else SetFireModeBadge(true, FString(), false);
            return;
        }
    }
    if (Item && Model && (!ActiveTool || ActiveTool == Item) &&
        (ColdSteelInventory::IsTwoHandedSword(*Item) || ColdSteelInventory::IsTwoHandedBlunt(*Item) ||
            ColdSteelInventory::IsOneHandedMelee(*Item)))
    {
        PresentMelee(*Item, *Model, Character);
        const auto* Offhand = Character ? Character->DualPistols.Get() : nullptr;
        const bool bHasPistol = Offhand && Offhand->IsMeleePair();
        SetDualVisible(bHasPistol);
        if (bHasPistol)
        {
            PresentOffhandPistol(*Offhand, *Model);
        }
        else
        {
            SetFireModeBadge(true, FString(), false);
        }
        return;
    }
    SetDualVisible(bPistolPair);
    if (bPistolPair)
    {
        PresentDual(*Item, *OffhandItem, *Model, Character);
    }
    else
    {
        SetFireModeBadge(true, FString(), false);
        FString AmmoName = Model ? Model->AmmoLabel(Model->AmmoDefinition()) : FString();
        FString FireModeHint;
        bool bFireModeAutomatic = false;
        bool bEnergySemiBadge = false;
        if (Character)
        {
            const FString BipodHint = Character->GetBipodDeploymentHint();
            FireModeHint = Character->GetFireModeHint();
            bFireModeAutomatic = FireModeHint.StartsWith(TEXT("全自动"));
            if (!BipodHint.IsEmpty()) AmmoName += TEXT("\n") + BipodHint;
            if (Character->HasInventoryWeapon() && M4EnergyAccelerator::InstalledOn(Character->AKMViewmodel))
            {
                if (const auto* Energy = Character->FindComponentByClass<UM4EnergyAcceleratorComponent>())
                {
                    const int32 Stacks = Energy->GetChargeStacks();
                    const FString BonusText = M4EnergyAccelerator::FormatChargeBonusPercent(Stacks);
                    bEnergySemiBadge = !FireModeHint.IsEmpty() ? !bFireModeAutomatic : Energy->IsSemiAutoMode();
                    FString ChargeLine = Stacks >= M4EnergyAccelerator::MaxChargeStacks
                        ? FString::Printf(TEXT("聚能 %d/%d 满层 (+%s%% 齐射)"), Stacks, M4EnergyAccelerator::MaxChargeStacks, *BonusText)
                        : FString::Printf(TEXT("聚能 %d/%d (+%s%% 齐射)"), Stacks, M4EnergyAccelerator::MaxChargeStacks, *BonusText);
                    if (Energy->IsLocalOwnerChargingSemiAuto())
                    {
                        const int32 HoldPct = FMath::Clamp(FMath::RoundToInt(Energy->GetHoldChargeAlpha() * 100.f), 0, 100);
                        ChargeLine += FString::Printf(TEXT(" · 蓄力 %d%%"), HoldPct);
                    }
                    else if (bEnergySemiBadge)
                    {
                        ChargeLine += TEXT(" · 长按1.5s齐射");
                    }
                    AmmoName += AmmoName.IsEmpty() ? ChargeLine : (TEXT("\n") + ChargeLine);
                }
            }
            if (Character->HasInventoryWeapon() && M16AstralOrrery::InstalledOn(Character->AKMViewmodel))
            {
                if (const auto* Astral = Character->FindComponentByClass<UM16AstralOrreryComponent>())
                {
                    const int64 CoreCount = UM16AstralOrreryComponent::CountCarriedAstralCores(Model);
                    const FString CoreBadge = FString::Printf(TEXT("星陨核心 %lld"), CoreCount);
                    FString AstralLine;
                    if (Astral->IsLocalOwnerChargingPlasma())
                    {
                        const int32 Pct = FMath::Clamp(FMath::RoundToInt(Astral->GetHoldChargeAlpha() * 100.f), 0, 100);
                        AstralLine = FString::Printf(TEXT("星陨电浆炮 · 蓄力 %d%% (%s)"), Pct, *CoreBadge);
                    }
                    else if (Astral->IsCoreSwapActive())
                    {
                        AstralLine = FString::Printf(TEXT("星陨核心替换中... (%s)"), *CoreBadge);
                    }
                    else if (CoreCount > 0)
                    {
                        AstralLine = FString::Printf(TEXT("星图五联 · 长按1.5s电浆炮 · %s"), *CoreBadge);
                    }
                    else
                    {
                        AstralLine = TEXT("星图五联 · 缺少星陨核心 (0)");
                    }
                    AmmoName += AmmoName.IsEmpty() ? AstralLine : (TEXT("\n") + AstralLine);
                }
            }
        }
        if (Character && Model && !Character->GetPendingAmmoType().IsEmpty())
        {
            if (const auto* Target = Model->AmmoType(Character->GetPendingAmmoType()))
                AmmoName += TEXT(" → ") + Target->Name + TEXT(" · 换弹中");
        }
        const bool bEquipped = Character && Character->HasInventoryWeapon() && Item;
        Present(Item ? ColdSteelInventory::Text(*Item, TEXT("name")) : TEXT(""),
            AmmoName,
            Character ? Character->GetMagazineAmmo() : 0,
            Character ? Character->GetReserveAmmo() : 0,
            Character ? Character->GetMagazineCapacity() : 0,
            Character && Character->IsReloading(),
            bEquipped);
        // Steady-state fire-mode badge lives independently from transient ammo/reload alerts to prevent 20Hz flicker and alert-swap blinking.
        SetFireModeBadge(false, bEquipped ? FireModeHint : FString(), bFireModeAutomatic, bEnergySemiBadge);
        SetTextIfChanged(MagazineLabel, TEXT("弹匣"));
        if (Character && Item && Character->HasInventoryWeapon() && Character->HasInfiniteReserveAmmo())
        {
            SetTextIfChanged(Spare, TEXT("∞"));
            SetColorIfChanged(Spare, ColdSteelUI::TextSecondary);
        }
        else if (Character && Item && Model && Character->HasInventoryWeapon())
        {
            SetTextIfChanged(Spare, FString::Printf(TEXT("%lld"), Model->PouchCount(Model->AmmoDefinitionFor(*Item))));
        }
    }
    if (bPreview && Model && Model->IsAudit()) Preview(Character, Model);
}
