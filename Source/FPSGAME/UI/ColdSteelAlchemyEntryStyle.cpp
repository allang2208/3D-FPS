#include "ColdSteelAlchemyWidget.h"
#include "../Building/AlchemySystem.h"
#include "../Building/VoxelBuildPrefabActor.h"
#include "ColdSteelForgeBoard.h"
#include "ColdSteelGunRecipeOptionWidget.h"
#include "ColdSteelUIStyle.h"
#include "ColdSteelWorkbenchTheme.h"
#include "GunsmithUIStyle.h"
#include "Components/TextBlock.h"
#include "Components/BackgroundBlur.h"
#include "Components/Border.h"
#include "Components/Button.h"
#include "Components/ButtonSlot.h"
#include "Components/CanvasPanelSlot.h"
#include "Components/GridSlot.h"
#include "Components/HorizontalBoxSlot.h"
#include "Components/ProgressBar.h"
#include "Components/ScrollBox.h"
#include "Components/SizeBox.h"
#include "Components/VerticalBoxSlot.h"
#include "Components/WrapBox.h"

void UColdSteelAlchemyWidget::ScaleEntry()
{
    if(!Management||FMath::IsNearlyEqual(EntryScale,Scale,.001f))return;EntryScale=Scale;
    EntryOptions.RemoveAll([](const auto& Entry){return !Entry.IsValid();});
    for(const auto& Option:EntryOptions)if(auto* Widget=Option.Get())Widget->SetPixelScale(Scale);
    for(const auto& Pair:Actions)if(auto* B=Pair.Value.Get())
    {
        using namespace ColdSteelWorkbenchTheme;
        EButtonKind Kind=EButtonKind::Neutral;
        if(Pair.Key==10)Kind=EButtonKind::PrimaryAccent;
        else if(Pair.Key==1)Kind=EButtonKind::CloseEsc;
        else if(Pair.Key==15)Kind=EButtonKind::RulesPill;
        else if(Pair.Key==12)Kind=(bConfirmDiscard&&DiscardConfirmAction==12)?EButtonKind::Danger:EButtonKind::Secondary;
        else if(Pair.Key==11||Pair.Key==13)Kind=EButtonKind::Secondary;
        else if(Pair.Key==14)Kind=EButtonKind::ChipIdle;
        StyleButton(B,Scale,Kind,AccentAlchemy);
        if(auto* L=Cast<UTextBlock>(B->GetContent()))
        {
            if(Pair.Key==10)ColdSteelWorkbenchTheme::SyncPrimaryButtonInk(B,L);
            else if(Pair.Key==15)L->SetColorAndOpacity(AccentSteelBlue);
        }
        if(auto* ContentSlot=Cast<UButtonSlot>(B->GetContent()->Slot))ContentSlot->SetPadding(FMargin(12/Scale,4/Scale));
    }
    for(const auto& W:ButtonSizes)if(auto* Size=W.Get())Size->SetHeightOverride(ColdSteelUI::ActionHeight/Scale);
    if(EntryCloseSize){EntryCloseSize->SetWidthOverride(78/Scale);EntryCloseSize->SetHeightOverride(32/Scale);}
    if(EntryRulesSize){EntryRulesSize->SetWidthOverride(64/Scale);EntryRulesSize->SetHeightOverride(32/Scale);}
    ColdSteelWorkbenchTheme::UpdateCraftBadge(EntryBadgeSize,EntryBadgeBorder,EntryBadgeGlyph,ColdSteelWorkbenchTheme::AccentAlchemy,ColdSteelWorkbenchTheme::AccentAlchemyBg,ColdSteelWorkbenchTheme::AccentAlchemyBright,Scale);
    if(EntrySupplyPill&&EntrySupplyPillLabel)
    {
        ColdSteelWorkbenchTheme::UpdateSupplyPill(EntrySupplyPill,EntrySupplyPillLabel,
            ColdSteelWorkbenchTheme::IsInTownSupply(this,System?System->Workbench():nullptr),Scale);
    }
    EntryDiscardSlot->SetPadding(FMargin(ColdSteelUI::ActionGap/Scale,0,0,0));EntryManualSlot->SetPadding(FMargin(0));
    EntryResultMetrics->SetInnerSlotPadding(FVector2D(12/Scale,4/Scale));
    auto ComboStyle=Choice->GetWidgetStyle();auto ComboButton=ComboStyle.ComboButtonStyle;
    ComboButton.SetButtonStyle(ColdSteelUI::ButtonStyle(Scale));
    ComboButton.SetMenuBorderBrush(ColdSteelUI::RoundedBrush(ColdSteelUI::Gray(25,252),ColdSteelUI::CardRadius/Scale,ColdSteelUI::Border,1/Scale));
    ComboButton.SetDownArrowImage(ColdSteelWorkbenchTheme::DownArrowBrush(Scale));
    ComboButton.SetDownArrowPadding(FMargin(4/Scale,0,0,0));ComboButton.SetShadowOffset(FVector2D::ZeroVector);
    ComboStyle.SetComboButtonStyle(ComboButton);Choice->SetWidgetStyle(ComboStyle);
    Choice->SetContentPadding(FMargin(22/Scale,4/Scale,10/Scale,4/Scale));Choice->SetMaxListHeight(240/Scale);
    auto ItemStyle=Choice->GetItemStyle();
    ItemStyle.SetEvenRowBackgroundBrush(ColdSteelUI::RoundedBrush(ColdSteelUI::Content,ColdSteelUI::ButtonRadius/Scale));
    ItemStyle.SetOddRowBackgroundBrush(ItemStyle.EvenRowBackgroundBrush);
    ItemStyle.SetEvenRowBackgroundHoveredBrush(ColdSteelUI::RoundedBrush(ColdSteelUI::ButtonHover,ColdSteelUI::ButtonRadius/Scale));
    ItemStyle.SetOddRowBackgroundHoveredBrush(ItemStyle.EvenRowBackgroundHoveredBrush);
    ItemStyle.SetActiveBrush(ColdSteelUI::RoundedBrush(ColdSteelUI::ButtonHover,ColdSteelUI::ButtonRadius/Scale,ColdSteelUI::Accent,1/Scale));
    ItemStyle.SetInactiveBrush(ItemStyle.ActiveBrush);Choice->SetItemStyle(ItemStyle);
    if(auto* LeftSlot=Cast<UHorizontalBoxSlot>(EntryPreview->Slot))LeftSlot->SetPadding(FMargin(0,0,4/Scale,0));
    EntryParameterSlot->SetPadding(FMargin(4/Scale,0,0,0));
    for(const auto& Cell:EntryParameterSlots)if(auto* CellSlot=Cell.Get())CellSlot->SetPadding(FMargin(CellSlot->GetColumn()==0?0.f:12.f/Scale,6.f/Scale,0,6.f/Scale));
    for(const auto& Card:EntryCards)if(auto* Border=Card.Get())
    {Border->SetBrush(ColdSteelWorkbenchTheme::CardBrush(Scale,false,ColdSteelWorkbenchTheme::AccentAlchemy));Border->SetPadding(12/Scale);}
    for(const auto& Row:EntrySpacings)if(auto* RowSlot=Row.Slot.Get())RowSlot->SetPadding(Row.Padding*(1.f/Scale));
    for(const auto& Cell:EntryMaterialSlots)if(auto* CellSlot=Cell.Get())CellSlot->SetPadding(FMargin(CellSlot->GetColumn()==0?0.f:12.f/Scale,4.f/Scale,0,4.f/Scale));
    ColdSteelWorkbenchTheme::UpdateDividers(EntryDividers,Scale);
    ColdSteelWorkbenchTheme::UpdateInsetFrames(EntryInsetFrames,Scale);
    EntryScroll->SetScrollbarThickness(FVector2D(6/Scale,6/Scale));EntryScroll->SetScrollbarPadding(FMargin(4/Scale,0,0,0));
    EntryTimerSize->SetHeightOverride(3/Scale);
    FProgressBarStyle Progress;Progress.SetBackgroundImage(ColdSteelUI::RoundedBrush(ColdSteelUI::Gray(45),1.5f/Scale,FLinearColor::Transparent,0));
    Progress.SetFillImage(ColdSteelUI::RoundedBrush(FLinearColor::White,1.5f/Scale,FLinearColor::Transparent,0));EntryTimer->SetWidgetStyle(Progress);
    Management->SetBrush(ColdSteelUI::RoundedBrush(FLinearColor::Transparent,0.f,FLinearColor::Transparent,0.f));Management->SetPadding(0.f);
    if(EntryTint)EntryTint->SetBrush(ColdSteelWorkbenchTheme::ShellBrush(Scale));
    if(EntryChrome)EntryChrome->Configure(ColdSteelWorkbenchTheme::AccentAlchemy,Scale);
    ColdSteelWorkbenchTheme::DisableRedundantBlur(EntryBlur);
    EntryHeader->SetBrush(ColdSteelWorkbenchTheme::HeaderBrush(Scale));EntryHeader->SetPadding(FMargin(16/Scale,12/Scale));EntryBody->SetPadding(12/Scale);
    EntryFooter->SetBrush(ColdSteelWorkbenchTheme::FooterBrush(Scale));EntryFooter->SetPadding(12/Scale);
}
void UColdSteelAlchemyWidget::LayoutEntry(FVector2D Size)
{
    ScaleEntry();
    const float PixelsX=float(Size.X*Scale),Inset=ColdSteelUI::NavigationDrawerInset;
    const float Width=FMath::Min(FMath::Min(PixelsX-Inset-12.f,FMath::Clamp(PixelsX*.48f,720.f,1040.f)),(PixelsX-Inset-12.f)*.5f)/Scale;
    const float PanelHeight=FMath::Max(1.f,float(Size.Y)-24/Scale);
    if(ManagementSlot.IsValid())
    {ManagementSlot->SetPosition(FVector2D(Size.X-Inset/Scale-2*Width,12/Scale));ManagementSlot->SetSize(FVector2D(Width,PanelHeight));}
    const float Height=FMath::Clamp(PanelHeight*Scale-520.f,200.f,420.f)/Scale;
    if(!FMath::IsNearlyEqual(Height,EntryBoardHeight,.5f)){EntryBoardHeight=Height;EntryBoardSize->SetHeightOverride(Height);}
}
