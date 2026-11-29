#include "ColdSteelHUDWidget.h"
#include "ColdSteelResourceMeter.h"
#include "ColdSteelStatusModel.h"
#include "ColdSteelUIStyle.h"
#include "ColdSteelHUDGlass.h"
#include "ColdSteelHUDLayout.h"
#include "ColdSteelWorldClock.h"
#include "ColdSteelVitalsSlate.h"
#include "../FPSWeatherManager.h"
#include "../Monsters/FPSCombatHealthComponent.h"
#include "../Skills/FPSIceArmorComponent.h"
#include "../Survival/FPSSurvivalComponent.h"
#include "HAL/IConsoleManager.h"
#include "Blueprint/WidgetTree.h"
#include "Blueprint/WidgetLayoutLibrary.h"
#include "Components/BackgroundBlur.h"
#include "Components/Border.h"
#include "Components/CanvasPanel.h"
#include "Components/CanvasPanelSlot.h"
#include "Components/GridPanel.h"
#include "Components/GridSlot.h"
#include "Components/HorizontalBox.h"
#include "Components/HorizontalBoxSlot.h"
#include "Components/NativeWidgetHost.h"
#include "Components/Overlay.h"
#include "Components/OverlaySlot.h"
#include "Components/SizeBox.h"
#include "Components/TextBlock.h"
#include "Components/VerticalBox.h"
#include "Components/VerticalBoxSlot.h"
#include "Engine/GameInstance.h"
#include "GameFramework/Pawn.h"

static TAutoConsoleVariable<int32> SurvivalHUDLayout(TEXT("fps.HUD.SurvivalLayout"),0,
    TEXT("Survival HUD: 0 accepted compact layout (A), 1 archived vertical reference (B)."),ECVF_Default);

UTextBlock* UColdSteelHUDWidget::MakeTopHUDText(const FString& Text,float Pixels,const FLinearColor& Color,bool Numeric,bool Medium)
{
    auto* Label=WidgetTree->ConstructWidget<UTextBlock>();Label->SetText(FText::FromString(Text));Label->SetColorAndOpacity(Color);
    const float Points=Pixels*.75f/ColdSteelUI::PixelScale(this);
    Label->SetFont(Numeric?ColdSteelUI::NumberFont(Points,Medium):ColdSteelUI::TextFont(Points,Medium));
    TopHUDLabels.Add({Label,Pixels,Numeric,Medium});return Label;
}

void UColdSteelHUDWidget::BuildTopVitals(UCanvasPanel* Root)
{
    TopVitalsSurface=WidgetTree->ConstructWidget<UBorder>();FSlateBrush Empty;Empty.DrawAs=ESlateBrushDrawType::NoDrawType;TopVitalsSurface->SetBrush(Empty);
    TopVitalsSurface->SetVisibility(ESlateVisibility::HitTestInvisible);
    TopVitalsSurface->SetPadding(FMargin(0));
    auto* SurfaceSlot=Root->AddChildToCanvas(TopVitalsSurface);SurfaceSlot->SetAnchors(FAnchors(0,1));SurfaceSlot->SetAlignment(FVector2D(0,1));SurfaceSlot->SetZOrder(27);
    TopVitalsBlur=WidgetTree->ConstructWidget<UBackgroundBlur>();TopVitalsBlur->SetPadding(FMargin(0));TopVitalsBlur->SetBlurStrength(ColdSteelHUDGlass::BlurStrength(false));
    TopVitalsBlur->SetOverrideAutoRadiusCalculation(true);TopVitalsBlur->SetBlurRadius(ColdSteelHUDGlass::BlurRadius(false));TopVitalsSurface->SetContent(TopVitalsBlur);
    TopVitalsTint=MakeSurface(ColdSteelHUDGlass::SurfaceTint(false),ColdSteelUI::PanelRadius,ColdSteelUI::HUDGlassBorder,1);TopVitalsBlur->SetContent(TopVitalsTint);
    TopVitalsGrid=WidgetTree->ConstructWidget<UGridPanel>();TopVitalsTint->SetContent(TopVitalsGrid);

    TopVitalsGlyphSizes.Reset();
    auto AddGlyph=[&](UHorizontalBox* Row,EColdSteelVitalsGlyphKind Kind)
    {
        auto* Size=WidgetTree->ConstructWidget<USizeBox>();
        auto* Host=WidgetTree->ConstructWidget<UNativeWidgetHost>();
        Host->SetContent(SNew(SColdSteelVitalsGlyph).Kind(Kind));
        Size->SetContent(Host);
        TopVitalsGlyphSizes.Add(Size);
        auto* Slot=Row->AddChildToHorizontalBox(Size);
        Slot->SetVerticalAlignment(VAlign_Center);
    };

    // Keep the full-width survival rows out of the level/resource column sizing.
    auto* CoreGrid=WidgetTree->ConstructWidget<UGridPanel>(UGridPanel::StaticClass(),TEXT("VitalsCoreGrid"));
    auto* CoreSlot=TopVitalsGrid->AddChildToGrid(CoreGrid,0,0);CoreSlot->SetHorizontalAlignment(HAlign_Fill);CoreSlot->SetVerticalAlignment(VAlign_Fill);

    auto AddResource=[&](const TCHAR* Caption,EColdSteelVitalsGlyphKind GlyphKind,TObjectPtr<UColdSteelResourceMeter>& Meter,
        TObjectPtr<UTextBlock>& Value,TObjectPtr<UBorder>& ExtraBadge,TObjectPtr<UTextBlock>& ExtraText)
    {
        auto* Card=MakeSurface(ColdSteelUI::StatusCard,ColdSteelUI::CardRadius,FLinearColor::Transparent,0);
        CoreGrid->AddChildToGrid(Card,TopResourceCards.Num(),1);TopResourceCards.Add(Card);
        auto* Column=WidgetTree->ConstructWidget<UVerticalBox>();Card->SetContent(Column);
        auto* Meta=WidgetTree->ConstructWidget<UHorizontalBox>();Column->AddChildToVerticalBox(Meta)->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
        AddGlyph(Meta,GlyphKind);
        auto* Label=MakeTopHUDText(Caption,14,ColdSteelUI::TextSecondary);Meta->AddChildToHorizontalBox(Label)->SetVerticalAlignment(VAlign_Center);
        Value=MakeTopHUDText(TEXT("— / —"),16,ColdSteelUI::TextPrimary,true,true);Value->SetJustification(ETextJustify::Right);Value->SetAutoWrapText(false);
        auto* ValueSlot=Meta->AddChildToHorizontalBox(Value);ValueSlot->SetSize(FSlateChildSize(ESlateSizeRule::Fill));ValueSlot->SetVerticalAlignment(VAlign_Center);
        ExtraBadge=MakeSurface(FLinearColor::FromSRGBColor(FColor(34,74,94,175)),4.f,FLinearColor::FromSRGBColor(FColor(118,214,242,145)),1.f);
        ExtraText=MakeTopHUDText(TEXT(""),11,FLinearColor::FromSRGBColor(FColor(139,228,255,255)),true,true);
        ExtraText->SetAutoWrapText(false);
        ExtraBadge->SetContent(ExtraText);
        ExtraBadge->SetVisibility(ESlateVisibility::Collapsed);
        auto* BadgeSlot=Meta->AddChildToHorizontalBox(ExtraBadge);BadgeSlot->SetVerticalAlignment(VAlign_Center);
        auto* Height=WidgetTree->ConstructWidget<USizeBox>();Column->AddChildToVerticalBox(Height);TopMeterSizes.Add(Height);
        Meter=WidgetTree->ConstructWidget<UColdSteelResourceMeter>();Height->SetContent(Meter);
    };
    AddResource(TEXT("生命"),EColdSteelVitalsGlyphKind::Health,TopHealthMeter,TopHealthValue,TopShieldBadge,TopShieldText);
    AddResource(TEXT("魔法"),EColdSteelVitalsGlyphKind::Mana,TopManaMeter,TopManaValue,TopManaCostBadge,TopManaCostText);

    // Sculpted full-height Level Badge (70x82px) with embedded micro-EXP strip + unspent attribute-points pill
    TopLevelSize=WidgetTree->ConstructWidget<USizeBox>();CoreGrid->AddChildToGrid(TopLevelSize,0,0);
    auto* LevelOverlay=WidgetTree->ConstructWidget<UOverlay>();TopLevelSize->SetContent(LevelOverlay);
    TopLevelSurface=MakeSurface(FLinearColor::FromSRGBColor(FColor(18,20,24,244)),ColdSteelUI::CardRadius,ColdSteelUI::HUDGold,1.f);
    TopLevelSurface->SetVerticalAlignment(VAlign_Center);
    auto* BaseLevelSlot=LevelOverlay->AddChildToOverlay(TopLevelSurface);
    BaseLevelSlot->SetHorizontalAlignment(HAlign_Fill);BaseLevelSlot->SetVerticalAlignment(VAlign_Fill);

    auto* LevelColumn=WidgetTree->ConstructWidget<UVerticalBox>();TopLevelSurface->SetContent(LevelColumn);
    auto* LvLabel=MakeTopHUDText(TEXT("LV"),11,ColdSteelUI::HUDGoldLight,true,true);LvLabel->SetJustification(ETextJustify::Center);
    LevelColumn->AddChildToVerticalBox(LvLabel);
    TopLevelValue=MakeTopHUDText(TEXT("—"),20,ColdSteelUI::TextPrimary,true,true);TopLevelValue->SetJustification(ETextJustify::Center);
    LevelColumn->AddChildToVerticalBox(TopLevelValue);

    TopLevelExpHost=WidgetTree->ConstructWidget<UNativeWidgetHost>();
    TopLevelExpStrip=SNew(SColdSteelExpStrip).bFullWidthBottom(false);
    TopLevelExpHost->SetContent(TopLevelExpStrip.ToSharedRef());
    auto* MicroExpSize=WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(),TEXT("TopLevelMicroExpSize"));
    MicroExpSize->SetContent(TopLevelExpHost);
    auto* MicroExpSlot=LevelColumn->AddChildToVerticalBox(MicroExpSize);
    MicroExpSlot->SetHorizontalAlignment(HAlign_Fill);

    TopLevelExpText=MakeTopHUDText(TEXT("0%"),11,ColdSteelUI::TextTertiary,true,false);
    TopLevelExpText->SetJustification(ETextJustify::Center);
    LevelColumn->AddChildToVerticalBox(TopLevelExpText);

    TopAttrPointsBadge=MakeSurface(FLinearColor::FromSRGBColor(FColor(110,84,32,244)),6.f,FLinearColor::FromSRGBColor(FColor(255,232,158,248)),1.2f);
    TopAttrPointsText=MakeTopHUDText(TEXT("+0"),11,FLinearColor::FromSRGBColor(FColor(255,247,214,255)),true,true);
    TopAttrPointsText->SetAutoWrapText(false);
    TopAttrPointsText->SetShadowOffset(FVector2D(0.f,1.f));
    TopAttrPointsText->SetShadowColorAndOpacity(FLinearColor(0.f,0.f,0.f,0.85f));
    TopAttrPointsBadge->SetContent(TopAttrPointsText);
    TopAttrPointsBadge->SetVisibility(ESlateVisibility::Collapsed);
    auto* AttrSlot=LevelOverlay->AddChildToOverlay(TopAttrPointsBadge);
    AttrSlot->SetHorizontalAlignment(HAlign_Right);AttrSlot->SetVerticalAlignment(VAlign_Top);

    // Subtle divider + always-visible 3-column survival strip (饱腹 / 水分 / SAN)
    auto* Divider=WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(),TEXT("SurvivalDivider"));
    auto* DividerLine=MakeSurface(ColdSteelUI::Border,0,FLinearColor::Transparent,0);DividerLine->SetPadding(FMargin(0));Divider->SetContent(DividerLine);
    auto* DividerSlot=TopVitalsGrid->AddChildToGrid(Divider,1,0);DividerSlot->SetHorizontalAlignment(HAlign_Fill);DividerSlot->SetVerticalAlignment(VAlign_Top);

    SurvivalGrid=WidgetTree->ConstructWidget<UGridPanel>();TopVitalsGrid->AddChildToGrid(SurvivalGrid,2,0);
    struct FSurvDef { const TCHAR* Name; EColdSteelVitalsGlyphKind Kind; };
    const FSurvDef SurvDefs[]={
        {TEXT("饱腹"),EColdSteelVitalsGlyphKind::Food},
        {TEXT("水分"),EColdSteelVitalsGlyphKind::Water},
        {TEXT("SAN"),EColdSteelVitalsGlyphKind::Sanity}
    };
    for(const FSurvDef& Def:SurvDefs)
    {
        auto* Card=MakeSurface(FLinearColor::Transparent,ColdSteelUI::CardRadius,FLinearColor::Transparent,0);
        SurvivalGrid->AddChildToGrid(Card,0,SurvivalCards.Num());SurvivalCards.Add(Card);
        auto* Column=WidgetTree->ConstructWidget<UVerticalBox>();Card->SetContent(Column);
        auto* Meta=WidgetTree->ConstructWidget<UHorizontalBox>();Column->AddChildToVerticalBox(Meta);
        AddGlyph(Meta,Def.Kind);
        Meta->AddChildToHorizontalBox(MakeTopHUDText(Def.Name,12,ColdSteelUI::TextSecondary))->SetVerticalAlignment(VAlign_Center);
        auto* Value=MakeTopHUDText(TEXT("—"),14,ColdSteelUI::TextPrimary,true,true);Value->SetJustification(ETextJustify::Right);
        auto* ValueSlot=Meta->AddChildToHorizontalBox(Value);ValueSlot->SetSize(FSlateChildSize(ESlateSizeRule::Fill));ValueSlot->SetVerticalAlignment(VAlign_Center);SurvivalValues.Add(Value);
        auto* Size=WidgetTree->ConstructWidget<USizeBox>();Column->AddChildToVerticalBox(Size);SurvivalMeterSizes.Add(Size);
        auto* Meter=WidgetTree->ConstructWidget<UColdSteelResourceMeter>();Size->SetContent(Meter);SurvivalMeters.Add(Meter);
    }

    // Dynamic crisis warning banner (collapsed when healthy so zero dead bottom void)
    SurvivalWarningSurface=MakeSurface(FLinearColor::FromSRGBColor(FColor(74,24,30,196)),5.f,FLinearColor::FromSRGBColor(FColor(255,129,147,145)),1.f);
    SurvivalWarning=MakeTopHUDText(TEXT(""),12,ColdSteelUI::Danger,false,true);SurvivalWarning->SetAutoWrapText(false);
    SurvivalWarningSurface->SetContent(SurvivalWarning);
    SurvivalWarningSurface->SetVisibility(ESlateVisibility::Collapsed);
    TopVitalsGrid->AddChildToGrid(SurvivalWarningSurface,3,0);

    WorldClock=WidgetTree->ConstructWidget<UColdSteelWorldClock>();WorldClock->SetVisibility(ESlateVisibility::HitTestInvisible);
    auto* ClockSlot=Root->AddChildToCanvas(WorldClock);ClockSlot->SetAnchors(FAnchors(1,0));ClockSlot->SetAlignment(FVector2D(1,0));ClockSlot->SetZOrder(27);
    UpdateTopHUDLayout(GetCachedGeometry());RefreshTopVitals();RefreshWorldClock();
}

void UColdSteelHUDWidget::UpdateTopHUDLayout(const FGeometry& Geometry)
{
    if(!TopVitalsSurface||!WorldClock)return;
    const float S=ColdSteelUI::PixelScale(this);
    FVector2D View=Geometry.GetLocalSize();if(View.X<100||View.Y<100)View=UWidgetLayoutLibrary::GetViewportSize(this)/S;
    if(View.X<100||View.Y<100)View=FVector2D(1280,720)/S;
    const int32 Variant=SurvivalHUDLayout.GetValueOnGameThread()==1?1:0;
    const float TargetBlur=ColdSteelHUDGlass::BlurStrength(false);
    const bool bBlurChanged=TopVitalsBlur&&!FMath::IsNearlyEqual(TopVitalsBlur->GetBlurStrength(),TargetBlur,1e-2f);
    if(TopHUDViewport.Equals(View,.1f)&&FMath::IsNearlyEqual(TopHUDScale,S,.0001f)&&SurvivalLayoutVariant==Variant&&!bBlurChanged)return;
    SurvivalLayoutVariant=Variant;
    TopHUDViewport=View;TopHUDScale=S;
    const float ViewWidth=View.X*S,Gap=ColdSteelUI::HUDGap;
    const FColdSteelHUDLayout Layout(ViewWidth);

    // The fixed-pixel bar can wrap and its G action can appear/disappear.
    // Lift the left card above its actual footprint instead of overlapping slots.
    const float LeftSpace=ViewWidth*.5f-float(HotbarPixelSize.X)*.5f-2*Gap;
    const bool LiftVitals=LeftSpace<340.f;
    const float VitalsWidth=FMath::Min(440.f,FMath::Max(1.f,LiftVitals?ViewWidth-2*Gap:LeftSpace));
    const float CompactHeight=bTopVitalsHasWarning?194.f:162.f;
    const float Height=Variant==1?292.f:CompactHeight;
    const float Bottom=LiftVitals?FMath::Max(132.f,12.f+float(HotbarPixelSize.Y)+54.f):Gap;

    auto* VitalsSlot=Cast<UCanvasPanelSlot>(TopVitalsSurface->Slot);
    VitalsSlot->SetPosition(FVector2D(Gap/S,-Bottom/S));
    VitalsSlot->SetSize(FVector2D(VitalsWidth/S,Height/S));
    LayoutSoulHUD(S,Gap,Bottom+Height+6.f,VitalsWidth);

    auto* ClockSlot=Cast<UCanvasPanelSlot>(WorldClock->Slot);
    ClockSlot->SetPosition(FVector2D(-Gap/S,Layout.CornerTop/S));
    ClockSlot->SetSize(FVector2D(Layout.CornerWidth/S,Layout.CornerHeight/S));
    TopHUDBottom=(Layout.CornerTop+Layout.CornerHeight)/S;

    TopVitalsTint->SetPadding(FMargin(13/S,10/S,13/S,10/S));
    const FLinearColor OuterEdge=bTopVitalsDangerTheme?FLinearColor::FromSRGBColor(FColor(255,129,147,125)):ColdSteelUI::HUDGlassBorder;
    TopVitalsTint->SetBrush(ColdSteelUI::RoundedBrush(ColdSteelHUDGlass::SurfaceTint(false),10/S,OuterEdge,1/S));
    TopVitalsBlur->SetBlurStrength(TargetBlur);
    TopVitalsBlur->SetBlurRadius(ColdSteelHUDGlass::BlurRadius(false));
    TopVitalsBlur->SetCornerRadius(FVector4(10/S));
    TopVitalsBlur->SetLowQualityFallbackBrush(ColdSteelUI::RoundedBrush(ColdSteelUI::GlassFallback,10/S));

    TopVitalsGrid->SetColumnFill(0,1);TopVitalsGrid->SetColumnFill(1,0);TopVitalsGrid->SetColumnFill(2,0);
    TopVitalsGrid->SetRowFill(0,1);TopVitalsGrid->SetRowFill(1,0);
    TopVitalsGrid->SetRowFill(2,Variant==1?3:0);TopVitalsGrid->SetRowFill(3,0);
    if(auto* CoreGrid=Cast<UGridPanel>(WidgetTree->FindWidget(TEXT("VitalsCoreGrid"))))
    {CoreGrid->SetColumnFill(0,0);CoreGrid->SetColumnFill(1,1);CoreGrid->SetRowFill(0,1);CoreGrid->SetRowFill(1,1);}

    for(int32 I=0;I<TopVitalsGlyphSizes.Num();++I)
    {
        if(auto* GSize=TopVitalsGlyphSizes[I].Get())
        {
            GSize->SetWidthOverride(12.f/S);
            GSize->SetHeightOverride(12.f/S);
            if(auto* GSlot=Cast<UHorizontalBoxSlot>(GSize->Slot))GSlot->SetPadding(FMargin(0,0,5.f/S,0));
        }
    }

    for(int32 I=0;I<TopResourceCards.Num();++I)
    {
        auto* Card=TopResourceCards[I].Get();
        Card->SetPadding(FMargin(2/S,2/S));
        Card->SetBrush(ColdSteelUI::RoundedBrush(FLinearColor::Transparent,8/S,FLinearColor::Transparent,0));
        auto* CardSlot=Cast<UGridSlot>(Card->Slot);
        CardSlot->SetRow(I);CardSlot->SetColumn(1);
        CardSlot->SetPadding(FMargin(12/S,0,0,I==0?6/S:0));
        CardSlot->SetHorizontalAlignment(HAlign_Fill);CardSlot->SetVerticalAlignment(VAlign_Fill);
        TopMeterSizes[I]->SetHeightOverride((I==0?15.f:13.f)/S);
        Cast<UVerticalBoxSlot>(TopMeterSizes[I]->Slot)->SetPadding(FMargin(0,4/S,0,0));
    }
    for(auto* Value:{TopHealthValue.Get(),TopManaValue.Get()})
        if(Value)Cast<UHorizontalBoxSlot>(Value->Slot)->SetPadding(FMargin(6/S,0,0,0));
    for(auto* Badge:{TopShieldBadge.Get(),TopManaCostBadge.Get()})
        if(Badge)
        {
            Badge->SetPadding(FMargin(5/S,1/S));
            if(auto* BSlot=Cast<UHorizontalBoxSlot>(Badge->Slot))BSlot->SetPadding(FMargin(5/S,0,0,0));
        }

    auto* LevelSlot=Cast<UGridSlot>(TopLevelSize->Slot);
    LevelSlot->SetRow(0);LevelSlot->SetColumn(0);LevelSlot->SetRowSpan(2);
    LevelSlot->SetHorizontalAlignment(HAlign_Left);LevelSlot->SetVerticalAlignment(VAlign_Center);
    TopLevelSize->SetWidthOverride(70/S);TopLevelSize->SetHeightOverride(82/S);
    TopLevelSurface->SetPadding(FMargin(6/S,5/S,6/S,5/S));
    const FLinearColor LevelEdge=bTopVitalsDangerTheme?ColdSteelUI::Danger:ColdSteelUI::HUDGold;
    TopLevelSurface->SetBrush(ColdSteelUI::RoundedBrush(FLinearColor::FromSRGBColor(FColor(18,20,24,244)),8/S,LevelEdge,1/S));
    if(auto* MicroExpSize=Cast<USizeBox>(WidgetTree->FindWidget(TEXT("TopLevelMicroExpSize"))))
    {
        MicroExpSize->SetHeightOverride(4/S);
        if(auto* MSlot=Cast<UVerticalBoxSlot>(MicroExpSize->Slot))MSlot->SetPadding(FMargin(0,4/S,0,2/S));
    }
    if(TopAttrPointsBadge)
    {
        TopAttrPointsBadge->SetPadding(FMargin(5/S,1/S));
        TopAttrPointsBadge->SetBrush(ColdSteelUI::RoundedBrush(
            FLinearColor::FromSRGBColor(FColor(110,84,32,244)),6/S,
            FLinearColor::FromSRGBColor(FColor(255,232,158,248)),1.25f/S));
        if(auto* ASlot=Cast<UOverlaySlot>(TopAttrPointsBadge->Slot))ASlot->SetPadding(FMargin(0,1/S,1/S,0));
    }

    if(auto* Divider=Cast<USizeBox>(WidgetTree->FindWidget(TEXT("SurvivalDivider"))))
    {
        Divider->SetHeightOverride(1/S);
        Divider->SetVisibility(Variant==0?ESlateVisibility::HitTestInvisible:ESlateVisibility::Collapsed);
        if(auto* DSlot=Cast<UGridSlot>(Divider->Slot))DSlot->SetPadding(FMargin(0,8/S,0,6/S));
    }

    auto* NeedsSlot=Cast<UGridSlot>(SurvivalGrid->Slot);
    NeedsSlot->SetRow(2);NeedsSlot->SetColumn(0);NeedsSlot->SetColumnSpan(1);
    NeedsSlot->SetPadding(FMargin(0));
    NeedsSlot->SetHorizontalAlignment(HAlign_Fill);NeedsSlot->SetVerticalAlignment(VAlign_Fill);
    for(int32 I=0;I<3;++I)
    {
        SurvivalGrid->SetColumnFill(I,Variant==0?1.f:I==0?1.f:0.f);
        SurvivalGrid->SetRowFill(I,Variant==1?1.f:0.f);
        auto* CardSlot=Cast<UGridSlot>(SurvivalCards[I]->Slot);
        CardSlot->SetRow(Variant==1?I:0);CardSlot->SetColumn(Variant==1?0:I);
        CardSlot->SetPadding(FMargin(Variant==0&&I>0?11/S:0,0,0,Variant==1&&I<2?6/S:0));
        CardSlot->SetHorizontalAlignment(HAlign_Fill);CardSlot->SetVerticalAlignment(VAlign_Fill);
        SurvivalCards[I]->SetPadding(FMargin(Variant==1?6/S:0,1/S));
        Cast<UHorizontalBoxSlot>(SurvivalValues[I]->Slot)->SetPadding(FMargin(4/S,0,0,0));
        SurvivalMeterSizes[I]->SetHeightOverride((Variant==1?10.f:8.f)/S);
        Cast<UVerticalBoxSlot>(SurvivalMeterSizes[I]->Slot)->SetPadding(FMargin(0,4/S,0,0));
    }

    if(SurvivalWarningSurface)
    {
        SurvivalWarningSurface->SetPadding(FMargin(8/S,4/S));
        auto* WarningSlot=Cast<UGridSlot>(SurvivalWarningSurface->Slot);
        WarningSlot->SetColumnSpan(1);WarningSlot->SetPadding(FMargin(0,7/S,0,0));
        WarningSlot->SetHorizontalAlignment(HAlign_Fill);
    }

    for(const auto& E:TopHUDLabels)
        if(auto* T=E.Widget.Get())T->SetFont(E.Numeric?ColdSteelUI::NumberFont(E.Pixels*.75f/S,E.Medium):ColdSteelUI::TextFont(E.Pixels*.75f/S,E.Medium));
    if(BottomExpHost)
    {
        if(auto* ExpSlot=Cast<UCanvasPanelSlot>(BottomExpHost->Slot))
        {
            const float BarH=6.f/S;
            ExpSlot->SetOffsets(FMargin(0.f,-BarH,0.f,BarH));
        }
    }
    WorldClock->SetDisplayScale(S);
}

void UColdSteelHUDWidget::RefreshWorldClock()
{
    if(!WorldClock)return;
    const auto* Weather=HUDWeatherSource.Get();
    WorldClock->SetTime(Weather?Weather->GetScheduleDay()+1:0,Weather?Weather->NormalizedDayTime:0,Weather!=nullptr);
}

void UColdSteelHUDWidget::RefreshTopVitals()
{
    if(!TopHealthMeter||!TopManaMeter||!TopLevelValue)return;
    if(!StatusModel&&GetGameInstance())StatusModel=GetGameInstance()->GetSubsystem<UColdSteelStatusModel>();

    auto Update=[](UColdSteelResourceMeter* Meter,UTextBlock* Label,FLinearColor& CachedColor,bool bUseCache,
        float Value,float Maximum,bool Mana,float Shield=0.f,float PendingCost=0.f)
    {
        const bool Valid=FMath::IsFinite(Value)&&FMath::IsFinite(Maximum)&&Maximum>0;
        const float Current=Valid?FMath::Clamp(Value,0.f,Maximum):0.f;
        const float Ratio=Valid?Current/Maximum:0.f;
        Meter->SetMaxPoints(Maximum);
        Meter->SetValue(Ratio,Mana);
        if(Mana)
        {
            Meter->SetPendingCostRatio(Valid&&PendingCost>0.f?(PendingCost/Maximum):0.f);
        }
        else
        {
            Meter->SetShieldRatio(Valid&&Shield>0.f?(Shield/Maximum):0.f);
        }
        const FString TextStr=Valid?FString::Printf(TEXT("%.0f / %.0f"),Current,Maximum):TEXT("— / —");
        const FText Text=FText::FromString(TextStr);
        if(!Label->GetText().EqualTo(Text))Label->SetText(Text);
        const FLinearColor DesiredColor=!Mana&&Valid&&Ratio<=.25f?ColdSteelUI::Danger:ColdSteelUI::TextPrimary;
        if(!bUseCache||!CachedColor.Equals(DesiredColor))
        {
            CachedColor=DesiredColor;
            Label->SetColorAndOpacity(DesiredColor);
        }
    };

    const auto* Pawn=GetOwningPlayerPawn();
    const int32 CompCount=Pawn?Pawn->GetComponents().Num():0;
    if(CachedVitalsPawn.Get()!=Pawn||CachedVitalsPawnComponents!=CompCount)
    {
        CachedVitalsPawn=Pawn;
        CachedVitalsPawnComponents=CompCount;
        CachedVitalsHealth=Pawn?Pawn->FindComponentByClass<UFPSCombatHealthComponent>():nullptr;
        CachedVitalsIceArmor=Pawn?Pawn->FindComponentByClass<UFPSIceArmorComponent>():nullptr;
        CachedVitalsSurvival=Pawn?Pawn->FindComponentByClass<UFPSSurvivalComponent>():nullptr;
    }

    const auto* Health=CachedVitalsHealth.Get();
    const float HpVal=Health?Health->Health:0.f;
    const float MaxHpVal=Health?Health->MaxHealth:0.f;
    float CurrentShield=ActiveOvershieldAmount;
    if(Pawn&&CurrentShield<=0.f)
    {
        if(const auto* IceArmor=CachedVitalsIceArmor.Get())
        {
            if(IceArmor->Remaining()>0.f)
            {
                CurrentShield=FMath::Max(50.f,IceArmor->DefenseBonus(false)*2.f);
            }
        }
    }
    const float MpVal=StatusModel?StatusModel->Mana():0.f;
    const float MaxMpVal=StatusModel?StatusModel->Derived(TEXT("maxMp")):0.f;

    Update(TopHealthMeter,TopHealthValue,CachedTopHealthColor,bHasCachedTopColors,HpVal,MaxHpVal,false,CurrentShield);
    Update(TopManaMeter,TopManaValue,CachedTopManaColor,bHasCachedTopColors,MpVal,MaxMpVal,true,0.f,PendingSpellManaCost);

    // Independent crisp cyan shield badge (keeps TopHealthValue exact "%.0f / %.0f" for TopVitalsAudit!)
    if(TopShieldBadge&&TopShieldText)
    {
        const bool bShowShield=CurrentShield>0.5f;
        const ESlateVisibility Vis=bShowShield?ESlateVisibility::HitTestInvisible:ESlateVisibility::Collapsed;
        if(TopShieldBadge->GetVisibility()!=Vis)TopShieldBadge->SetVisibility(Vis);
        if(bShowShield)
        {
            const FText ShieldStr=FText::FromString(FString::Printf(TEXT("+%.0f 盾"),CurrentShield));
            if(!TopShieldText->GetText().EqualTo(ShieldStr))TopShieldText->SetText(ShieldStr);
        }
    }

    // Independent warm-gold / crimson spell pending mana cost badge
    if(TopManaCostBadge&&TopManaCostText)
    {
        const bool bShowCost=PendingSpellManaCost>0.5f&&MaxMpVal>0.f;
        const ESlateVisibility Vis=bShowCost?ESlateVisibility::HitTestInvisible:ESlateVisibility::Collapsed;
        if(TopManaCostBadge->GetVisibility()!=Vis)TopManaCostBadge->SetVisibility(Vis);
        if(bShowCost)
        {
            const bool bLackMana=PendingSpellManaCost>MpVal+0.5f;
            const FText CostStr=FText::FromString(bLackMana?TEXT("蓝量不足"):FString::Printf(TEXT("-%.0f"),PendingSpellManaCost));
            if(!TopManaCostText->GetText().EqualTo(CostStr))TopManaCostText->SetText(CostStr);
            const float S=ColdSteelUI::PixelScale(this);
            TopManaCostBadge->SetBrush(ColdSteelUI::RoundedBrush(
                bLackMana?FLinearColor::FromSRGBColor(FColor(68,24,30,196)):FLinearColor::FromSRGBColor(FColor(58,47,26,186)),
                4/S,
                bLackMana?FLinearColor::FromSRGBColor(FColor(255,129,147,160)):FLinearColor::FromSRGBColor(FColor(232,211,154,148)),
                1/S));
            TopManaCostText->SetColorAndOpacity(bLackMana?ColdSteelUI::Danger:ColdSteelUI::HUDGoldLight);
        }
    }

    // Level + unspent attribute points badge
    const FText Level=FText::FromString(StatusModel?FString::FromInt(StatusModel->Level):TEXT("—"));
    if(!TopLevelValue->GetText().EqualTo(Level))TopLevelValue->SetText(Level);
    if(TopAttrPointsBadge&&TopAttrPointsText)
    {
        const int32 AP=StatusModel?FMath::Max(0,StatusModel->AttributePoints):0;
        if(AP!=CachedTopAttrPoints)
        {
            CachedTopAttrPoints=AP;
            TopAttrPointsBadge->SetVisibility(AP>0?ESlateVisibility::HitTestInvisible:ESlateVisibility::Collapsed);
            if(AP>0)TopAttrPointsText->SetText(FText::FromString(FString::Printf(TEXT("+%d"),AP)));
        }
    }

    // Survival 3 columns (饱腹 / 水分 / SAN — always visible per 2026-11-22 rule)
    const auto* Survival=CachedVitalsSurvival.Get();
    const auto State=Survival?Survival->GetState():FFPSSurvivalState{};
    const float Values[]={State.Hunger,State.Hydration,State.Sanity},Maxima[]={State.MaxHunger,State.MaxHydration,State.MaxSanity};
    const FLinearColor Colors[]={ColdSteelUI::Hunger,ColdSteelUI::Hydration,ColdSteelUI::Sanity},Deep[]={ColdSteelUI::HungerDeep,ColdSteelUI::HydrationDeep,ColdSteelUI::SanityDeep};
    for(int32 I=0;I<SurvivalMeters.Num();++I)
    {
        const float Ratio=Survival?Values[I]/FMath::Max(1.f,Maxima[I]):0.f;
        SurvivalMeters[I]->SetSemanticValue(Ratio,Colors[I],Deep[I]);
        const FString Value=Survival?(SurvivalLayoutVariant==1?FString::Printf(TEXT("%.0f / %.0f"),Values[I],Maxima[I]):FString::Printf(TEXT("%.0f"),Values[I])):TEXT("—");
        const FText Text=FText::FromString(Value);if(!SurvivalValues[I]->GetText().EqualTo(Text))SurvivalValues[I]->SetText(Text);
        const FLinearColor SurvivalColor=Ratio<=0.f?ColdSteelUI::Danger:Ratio<=.25f?ColdSteelUI::Warning:ColdSteelUI::TextPrimary;
        if(!bHasCachedTopColors||!CachedSurvivalColors[I].Equals(SurvivalColor))
        {
            CachedSurvivalColors[I]=SurvivalColor;
            SurvivalValues[I]->SetColorAndOpacity(SurvivalColor);
        }
    }

    FString Warning;
    if(Survival&&State.IsDeprived())Warning=State.Hunger<=0.f&&State.Hydration<=0.f?TEXT("⚠ 饥饿 · 脱水  |  每秒损失 10% 最大生命"):State.Hunger<=0.f?TEXT("⚠ 饥饿危急  |  每秒损失 10% 最大生命"):TEXT("⚠ 脱水危急  |  每秒损失 10% 最大生命");
    else if(Survival&&State.IsSanityDepleted())Warning=TEXT("⚠ SAN 归零  |  消耗×2 · 六维−50%");
    else if(Survival&&State.Sanity<=State.MaxSanity*.25f)Warning=TEXT("⚠ 精神状态低下");
    else if(Survival&&(State.Hunger<=State.MaxHunger*.25f||State.Hydration<=State.MaxHydration*.25f))Warning=TEXT("⚠ 饱腹或水分偏低 · 建议补充补给");

    const bool bWarnNow=!Warning.IsEmpty();
    const bool bCrisis=State.IsDeprived()||State.IsSanityDepleted();
    const bool bDangerNow=(MaxHpVal>0.f&&HpVal>0.f&&(HpVal/MaxHpVal)<=0.25f)||bCrisis;

    const FText WarningText=FText::FromString(Warning);
    if(!SurvivalWarning->GetText().EqualTo(WarningText))SurvivalWarning->SetText(WarningText);
    const FLinearColor WarningColor=bCrisis?ColdSteelUI::Danger:ColdSteelUI::Warning;
    if(!bHasCachedTopColors||!CachedSurvivalWarningColor.Equals(WarningColor))
    {
        CachedSurvivalWarningColor=WarningColor;
        SurvivalWarning->SetColorAndOpacity(WarningColor);
        if(SurvivalWarningSurface)
        {
            const float S=ColdSteelUI::PixelScale(this);
            SurvivalWarningSurface->SetBrush(ColdSteelUI::RoundedBrush(
                bCrisis?FLinearColor::FromSRGBColor(FColor(74,24,30,196)):FLinearColor::FromSRGBColor(FColor(64,46,20,196)),
                5/S,
                bCrisis?FLinearColor::FromSRGBColor(FColor(255,129,147,145)):FLinearColor::FromSRGBColor(FColor(240,190,113,145)),
                1/S));
        }
    }
    const ESlateVisibility WarningVis=bWarnNow?ESlateVisibility::HitTestInvisible:ESlateVisibility::Collapsed;
    if(SurvivalWarningSurface&&SurvivalWarningSurface->GetVisibility()!=WarningVis)SurvivalWarningSurface->SetVisibility(WarningVis);

    if(bWarnNow!=bTopVitalsHasWarning||bDangerNow!=bTopVitalsDangerTheme)
    {
        bTopVitalsHasWarning=bWarnNow;
        bTopVitalsDangerTheme=bDangerNow;
        TopHUDScale=0.f;
        UpdateTopHUDLayout(GetCachedGeometry());
    }
    bHasCachedTopColors=true;
}

void UColdSteelHUDWidget::SetPendingSpellManaCost(float Cost)
{
    PendingSpellManaCost = FMath::Max(0.f, Cost);
    if (TopManaMeter)
    {
        const float MaxMp = StatusModel ? StatusModel->Derived(TEXT("maxMp")) : 0.f;
        TopManaMeter->SetPendingCostRatio(MaxMp > 0.f ? (PendingSpellManaCost / MaxMp) : 0.f);
    }
}

void UColdSteelHUDWidget::SetActiveOvershieldAmount(float Amount)
{
    ActiveOvershieldAmount = FMath::Max(0.f, Amount);
    if (TopHealthMeter)
    {
        const auto* Pawn = GetOwningPlayerPawn();
        const auto* Health = Pawn ? Pawn->FindComponentByClass<UFPSCombatHealthComponent>() : nullptr;
        const float MaxHp = Health ? Health->MaxHealth : 100.f;
        TopHealthMeter->SetShieldRatio(MaxHp > 0.f ? (ActiveOvershieldAmount / MaxHp) : 0.f);
    }
}
