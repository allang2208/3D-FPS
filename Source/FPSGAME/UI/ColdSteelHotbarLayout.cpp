#include "ColdSteelHUDWidget.h"
#include "ColdSteelQuickBarTypes.h"
#include "ColdSteelQuickSlot.h"
#include "ColdSteelUIStyle.h"
#include "ColdSteelHUDGlass.h"
#include "Blueprint/WidgetTree.h"
#include "Blueprint/WidgetLayoutLibrary.h"
#include "Components/BackgroundBlur.h"
#include "Components/Border.h"
#include "Components/CanvasPanel.h"
#include "Components/CanvasPanelSlot.h"
#include "Components/NativeWidgetHost.h"
#include "Components/Overlay.h"
#include "Components/SizeBox.h"
#include "Rendering/DrawElements.h"
#include "Widgets/SLeafWidget.h"

namespace
{
    constexpr float SlotPixels=48.f, GapPixels=8.f, GroupGap=16.f, BarPadding=9.f;
    constexpr float HotbarSlotStride=SlotPixels+GapPixels;
    float RowWidth(int32 Count) { return Count*SlotPixels+(Count-1)*GapPixels; }

    /** Vertical antique-gold fading hairline with centered brass diamond pip between 1-0 and F/G slots. */
    class SColdSteelHotbarDivider final : public SLeafWidget
    {
    public:
        SLATE_BEGIN_ARGS(SColdSteelHotbarDivider) {}
        SLATE_END_ARGS()
        void Construct(const FArguments&) { SetVisibility(EVisibility::HitTestInvisible); }
        virtual FVector2D ComputeDesiredSize(float) const override { return FVector2D(5.f, 32.f); }
        virtual int32 OnPaint(const FPaintArgs&, const FGeometry& G, const FSlateRect&,
            FSlateWindowElementList& Out, int32 Layer, const FWidgetStyle& Style, bool) const override
        {
            const FVector2D Sz = G.GetLocalSize();
            const float W = float(Sz.X), H = float(Sz.Y);
            if (H <= 6.f) return Layer;
            const float TintA = Style.GetColorAndOpacityTint().A;
            const float MidX = W * 0.5f;
            const FLinearColor EndCol(ColdSteelUI::HUDGold.R, ColdSteelUI::HUDGold.G, ColdSteelUI::HUDGold.B, 0.f);
            const FLinearColor MidCol(ColdSteelUI::HUDGold.R, ColdSteelUI::HUDGold.G, ColdSteelUI::HUDGold.B, 0.72f * TintA);
            TArray<FSlateGradientStop> Stops;
            Stops.Emplace(FVector2f(0.f, 0.f), EndCol);
            Stops.Emplace(FVector2f(0.f, H * 0.5f), MidCol);
            Stops.Emplace(FVector2f(0.f, H), EndCol);
            FSlateDrawElement::MakeGradient(Out, Layer,
                G.ToPaintGeometry(FVector2D(1.f, H), FSlateLayoutTransform(FVector2D(MidX - 0.5f, 0.f))),
                Stops, Orient_Horizontal, ESlateDrawEffect::None, FVector4f(0.f));

            const float MidY = H * 0.5f;
            const float R = 2.2f;
            const FLinearColor PipCol = ColdSteelUI::HUDGoldLight.CopyWithNewOpacity(0.90f * TintA);
            FSlateDrawElement::MakeLines(Out, Layer + 1, G.ToPaintGeometry(),
                { FVector2D(MidX, MidY - R), FVector2D(MidX + R, MidY), FVector2D(MidX, MidY + R),
                  FVector2D(MidX - R, MidY), FVector2D(MidX, MidY - R) },
                ESlateDrawEffect::None, PipCol, true, 1.15f);
            return Layer + 1;
        }
    };
}

void UColdSteelHUDWidget::BuildHotbar(UCanvasPanel* Root)
{
    auto* Surface=MakeSurface(FLinearColor::Transparent,10.f,ColdSteelUI::HUDGlassBorder,1.f);
    Surface->SetPadding(FMargin(0));
    Surface->SetVisibility(ESlateVisibility::SelfHitTestInvisible);
    auto* Blur=WidgetTree->ConstructWidget<UBackgroundBlur>(UBackgroundBlur::StaticClass(),TEXT("HotbarGlassBlur"));
    Blur->SetPadding(FMargin(0));Blur->SetBlurStrength(ColdSteelHUDGlass::BlurStrength(false));
    Blur->SetOverrideAutoRadiusCalculation(true);Blur->SetBlurRadius(ColdSteelHUDGlass::BlurRadius(false));
    Blur->SetApplyAlphaToBlur(true);Blur->SetCornerRadius(FVector4(10.f));
    Blur->SetLowQualityFallbackBrush(ColdSteelUI::RoundedBrush(ColdSteelUI::GlassFallback,10.f));
    Blur->SetVisibility(ESlateVisibility::SelfHitTestInvisible);
    Surface->SetContent(Blur);
    auto* GlassTint=MakeSurface(ColdSteelHUDGlass::SurfaceTint(false),10.f,FLinearColor::Transparent,0.f);
    GlassTint->SetVisibility(ESlateVisibility::SelfHitTestInvisible);
    Blur->SetContent(GlassTint);

    HotbarLayoutSize=WidgetTree->ConstructWidget<USizeBox>();HotbarLayoutSize->SetVisibility(ESlateVisibility::SelfHitTestInvisible);GlassTint->SetContent(HotbarLayoutSize);
    HotbarLayoutPanel=WidgetTree->ConstructWidget<UCanvasPanel>();HotbarLayoutPanel->SetVisibility(ESlateVisibility::SelfHitTestInvisible);HotbarLayoutSize->SetContent(HotbarLayoutPanel);
    for(int32 Index=0;Index<ColdSteelQuickBar::Count;++Index)
    {
        auto* CellSurface=MakeHotbarSlot(Index);QuickSlotSurfaces.Add(CellSurface);
        if(Index>=ColdSteelQuickBar::ItemOffset)HotbarDropSlots.Add(CellSurface);
        else CellSurface->SetVisibility(ESlateVisibility::Collapsed);   // Q/E/X retired 2026-11-17
        HotbarLayoutPanel->AddChildToCanvas(CellSurface)->SetZOrder(1);
    }
    // Fixed F/G actions are deliberately absent from the binding and drop-target arrays.
    QuickCombatSlotSurface=MakeHotbarSlot(INDEX_NONE,TEXT("quickCombat"));
    HotbarLayoutPanel->AddChildToCanvas(QuickCombatSlotSurface)->SetZOrder(1);
    RuneBladesSlotSurface=MakeHotbarSlot(INDEX_NONE,TEXT("runeBlades"));
    HotbarLayoutPanel->AddChildToCanvas(RuneBladesSlotSurface)->SetZOrder(1);
    RuneBladesSlotSurface->SetVisibility(ESlateVisibility::Collapsed);
    const auto Divider=[this]()
    {
        auto* Line=MakeSurface(FLinearColor::Transparent,0,FLinearColor::Transparent,0);
        Line->SetPadding(FMargin(0));Line->SetVisibility(ESlateVisibility::HitTestInvisible);
        auto* Host=WidgetTree->ConstructWidget<UNativeWidgetHost>();
        Host->SetVisibility(ESlateVisibility::HitTestInvisible);
        Host->SetContent(SNew(SColdSteelHotbarDivider));
        Line->SetContent(Host);
        HotbarLayoutPanel->AddChildToCanvas(Line);return Line;
    };
    HotbarNumberDivider=Divider();HotbarSpecialDivider=Divider();RuneBladesDivider=Divider();
    RuneBladesDivider->SetVisibility(ESlateVisibility::Collapsed);
    HotbarCanvasSlot=Root->AddChildToCanvas(Surface);
    HotbarCanvasSlot->SetAnchors(FAnchors(.5f,1.f));HotbarCanvasSlot->SetAlignment(FVector2D(.5f,1.f));
    HotbarCanvasSlot->SetAutoSize(false);HotbarCanvasSlot->SetZOrder(30);
    UpdateHotbarLayout(GetCachedGeometry());
}

UBorder* UColdSteelHUDWidget::MakeHotbarSlot(int32 Index,FName FixedSkill)
{
    const float S=ColdSteelUI::PixelScale(this);
    const FLinearColor SlotFill=FLinearColor::FromSRGBColor(FColor(14,16,21,214));
    auto* Surface=MakeSurface(SlotFill,7/S,ColdSteelUI::HUDGlassBorder,1/S);
    Surface->SetPadding(FMargin(0));Surface->SetHorizontalAlignment(HAlign_Fill);Surface->SetVerticalAlignment(VAlign_Fill);
    Surface->SetVisibility(ESlateVisibility::SelfHitTestInvisible);
    auto* Size=WidgetTree->ConstructWidget<USizeBox>();Size->SetWidthOverride(SlotPixels/S);Size->SetHeightOverride(SlotPixels/S);
    Size->SetVisibility(ESlateVisibility::SelfHitTestInvisible);
    Surface->SetContent(Size);
    auto* Overlay=WidgetTree->ConstructWidget<UOverlay>();Size->SetContent(Overlay);
    BuildQuickSlot(Overlay,Index,FixedSkill);return Surface;
}

void UColdSteelHUDWidget::UpdateHotbarLayout(const FGeometry& Geometry)
{
    if(!HotbarCanvasSlot||!HotbarLayoutPanel)return;
    const float S=ColdSteelUI::PixelScale(this);
    float ViewWidth=Geometry.GetLocalSize().X*S;
    if(ViewWidth<100)ViewWidth=UWidgetLayoutLibrary::GetViewportSize(this).X;
    if(ViewWidth<100)ViewWidth=1280;
    const bool HasSpecial=RuneBladesSlotSurface->GetVisibility()!=ESlateVisibility::Collapsed;
    // 2026-11-17: Q/E/X retired; the bar is the ten number slots plus the fixed F/G actions.
    const float SpecialWidth=RowWidth(HasSpecial?2:1),NumbersWidth=RowWidth(10);
    const float FullWidth=NumbersWidth+GroupGap+SpecialWidth;
    const int32 Mode=ViewWidth>=FullWidth+2*BarPadding+24?0:ViewWidth>=NumbersWidth+2*BarPadding+24?1:2;
    auto* OuterSurface=Cast<UBorder>(HotbarCanvasSlot->GetContent());
    auto* OuterBlur=OuterSurface?Cast<UBackgroundBlur>(OuterSurface->GetContent()):nullptr;
    const float TargetBlur=ColdSteelHUDGlass::BlurStrength(false);
    const bool bBlurChanged=OuterBlur&&!FMath::IsNearlyEqual(OuterBlur->GetBlurStrength(),TargetBlur,1e-2f);
    if(Mode==HotbarLayoutMode&&FMath::IsNearlyEqual(S,HotbarLayoutScale,.0001f)&&HasSpecial==bHotbarLayoutHasSpecial&&!bBlurChanged)return;
    HotbarLayoutMode=Mode;HotbarLayoutScale=S;bHotbarLayoutHasSpecial=HasSpecial;
    const float HeaderWidth=SpecialWidth;
    const float InnerWidth=Mode==0?FullWidth:Mode==1?NumbersWidth:FMath::Max(HeaderWidth,RowWidth(5));
    const float InnerHeight=SlotPixels+Mode*HotbarSlotStride;
    HotbarPixelSize=FVector2D(InnerWidth+2*BarPadding,InnerHeight+2*BarPadding);
    HotbarCanvasSlot->SetSize(HotbarPixelSize/S);HotbarCanvasSlot->SetPosition(FVector2D(0,-12/S));
    HotbarLayoutSize->SetWidthOverride(InnerWidth/S);HotbarLayoutSize->SetHeightOverride(InnerHeight/S);
    auto* Surface=CastChecked<UBorder>(HotbarCanvasSlot->GetContent());
    Surface->SetPadding(FMargin(0));
    Surface->SetBrush(ColdSteelUI::RoundedBrush(FLinearColor::Transparent,10/S,ColdSteelUI::HUDGlassBorder,1/S));
    if(auto* Blur=Cast<UBackgroundBlur>(Surface->GetContent()))
    {
        Blur->SetBlurStrength(TargetBlur);
        Blur->SetBlurRadius(ColdSteelHUDGlass::BlurRadius(false));
        Blur->SetCornerRadius(FVector4(10/S));
        Blur->SetLowQualityFallbackBrush(ColdSteelUI::RoundedBrush(ColdSteelUI::GlassFallback,10/S));
        if(auto* GlassTint=Cast<UBorder>(Blur->GetContent()))
        {
            GlassTint->SetPadding(FMargin(BarPadding/S));
            GlassTint->SetBrush(ColdSteelUI::RoundedBrush(ColdSteelHUDGlass::SurfaceTint(false),10/S,FLinearColor::Transparent,0.f));
        }
    }
    const FLinearColor SlotFill=FLinearColor::FromSRGBColor(FColor(14,16,21,214));
    const auto Place=[S,SlotFill](UBorder* Widget,float X,float Y)
    {
        auto* CellLayout=CastChecked<UCanvasPanelSlot>(Widget->Slot);CellLayout->SetPosition(FVector2D(X,Y)/S);
        CellLayout->SetSize(FVector2D(SlotPixels,SlotPixels)/S);
        auto* Size=CastChecked<USizeBox>(Widget->GetContent());Size->SetWidthOverride(SlotPixels/S);Size->SetHeightOverride(SlotPixels/S);
        Widget->SetBrush(ColdSteelUI::RoundedBrush(SlotFill,7/S,ColdSteelUI::HUDGlassBorder,1/S));
    };
    const auto PlaceDivider=[S](UBorder* Widget,float X)
    {
        auto* DividerLayout=CastChecked<UCanvasPanelSlot>(Widget->Slot);DividerLayout->SetPosition(FVector2D(X-2.f,8)/S);DividerLayout->SetSize(FVector2D(5,32)/S);
    };
    const float HeaderStart=Mode==0?0:(InnerWidth-HeaderWidth)*.5f;
    for(int32 N=0;N<10;++N)
    {
        const float X=Mode<=1?N*HotbarSlotStride:(InnerWidth-RowWidth(5))*.5f+(N%5)*HotbarSlotStride;
        const float Y=Mode==0?0:Mode==1?HotbarSlotStride:(1+N/5)*HotbarSlotStride;
        Place(QuickSlotSurfaces[ColdSteelQuickBar::ItemOffset+N],X,Y);
    }
    const float SpecialStart=Mode==0?NumbersWidth+GroupGap:HeaderStart;
    Place(QuickCombatSlotSurface,SpecialStart,0);Place(RuneBladesSlotSurface,SpecialStart+HotbarSlotStride,0);
    HotbarNumberDivider->SetVisibility(ESlateVisibility::Collapsed);
    PlaceDivider(HotbarSpecialDivider,SpecialStart-9);
    HotbarSpecialDivider->SetVisibility(Mode==0?ESlateVisibility::HitTestInvisible:ESlateVisibility::Collapsed);PlaceDivider(RuneBladesDivider,SpecialStart+SlotPixels+3);
    for(const auto& QuickSlot:QuickSlots)if(QuickSlot)QuickSlot->SetDisplayScale(S);
    // The left status card also depends on the actual bar width/height and G visibility.
    TopHUDViewport=FVector2D::ZeroVector;
}
