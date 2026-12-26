#include "ColdSteelForgingWidget.h"
#include "../Items/EquipmentPlans.h"
#include "../Tasks/BlacksmithApprenticeship.h"
#include "ColdSteelTextToolTip.h"
#include "../Development/DevelopmentTuningSubsystem.h"
#include "ColdSteelForgeBoard.h"
#include "ColdSteelGunRecipeOptionWidget.h"
#include "DevelopmentItemPicker.h"
#include "ColdSteelHUDWidget.h"
#include "ColdSteelStatusModel.h"
#include "ColdSteelUIStyle.h"
#include "ColdSteelWorkbenchTheme.h"
#include "ColdSteelUIAudio.h"
#include "ColdSteelCraftingResultStyle.h"
#include "ColdSteelItemTooltipData.h"
#include "../Weapons/GunsmithSystem.h"
#include "GunsmithUIStyle.h"
#include "../Building/ForgingSystem.h"
#include "../Building/VoxelBuildWorld.h"
#include "Engine/GameInstance.h"
#include "Engine/Texture2D.h"
#include "Blueprint/WidgetTree.h"
#include "Components/BackgroundBlur.h"
#include "Components/Border.h"
#include "Components/BorderSlot.h"
#include "Components/Button.h"
#include "Components/ButtonSlot.h"
#include "Components/GridPanel.h"
#include "Components/GridSlot.h"
#include "Components/HorizontalBox.h"
#include "Components/HorizontalBoxSlot.h"
#include "Components/Image.h"
#include "Components/Overlay.h"
#include "Components/OverlaySlot.h"
#include "Components/ProgressBar.h"
#include "Components/ScrollBox.h"
#include "ColdSteelScrollBar.h"
#include "Components/SizeBox.h"
#include "Components/SizeBoxSlot.h"
#include "Components/TextBlock.h"
#include "Components/VerticalBox.h"
#include "Components/VerticalBoxSlot.h"
#include "Components/WrapBox.h"
#include "ImageUtils.h"
#include "Misc/Paths.h"
#include "Styling/SlateTypes.h"

namespace ColdSteelForgePresentation
{
void SetText(UTextBlock* Widget,const FString& Value)
{if(Widget&&Widget->GetText().ToString()!=Value)Widget->SetText(FText::FromString(Value));}
}
void UColdSteelForgeChipProxy::Clicked()
{
    if(auto* Owner=Panel.Get())Owner->HandleMetalChipClicked(Index);
}
void UColdSteelForgingWidget::Configure(UColdSteelHUDWidget* Owner){HUD=Owner;}
UTextBlock* UColdSteelForgingWidget::Text(const FString& Caption,float Pixels,bool bNumeric,bool bMedium)
{
    auto* T=WidgetTree->ConstructWidget<UTextBlock>();T->SetText(FText::FromString(Caption));T->SetAutoWrapText(false);
    const float FontScale=Scale>0?Scale:1.f;
    T->SetFont(ColdSteelWorkbenchTheme::WorkbenchFont(Pixels,FontScale,bNumeric,bMedium));
    T->SetColorAndOpacity(ColdSteelUI::TextPrimary);Labels.Add({T,Pixels,bNumeric,bMedium});return T;
}
UButton* UColdSteelForgingWidget::Button(const FString& Caption,UTextBlock*& Label)
{
    auto* B=WidgetTree->ConstructWidget<UButton>();ColdSteelWorkbenchTheme::DisableButtonFocus(B);
    Label=Text(Caption,13.5f,false,true);Label->SetJustification(ETextJustify::Center);
    Label->SetAutoWrapText(false);Label->SetWrapTextAt(0);
    B->SetContent(Label);
    auto* LabelSlot=Cast<UButtonSlot>(Label->Slot);LabelSlot->SetHorizontalAlignment(HAlign_Fill);LabelSlot->SetVerticalAlignment(VAlign_Center);
    Buttons.Add(B);return B;
}
void UColdSteelForgingWidget::Space(UVerticalBoxSlot* RowSlot,FMargin RowPadding)
{RowSpacings.Add({RowSlot,RowPadding});}
UVerticalBox* UColdSteelForgingWidget::Card(UVerticalBox* Parent)
{
    auto* Border=WidgetTree->ConstructWidget<UBorder>();Cards.Add(Border);
    Space(Parent->AddChildToVerticalBox(Border),FMargin(0,0,0,8));
    auto* Column=WidgetTree->ConstructWidget<UVerticalBox>();Border->SetContent(Column);return Column;
}
void UColdSteelForgingWidget::AddMaterialCell(UWidget* Widget,int32 Row,int32 Column)
{
    auto* CellSlot=MaterialGrid->AddChildToGrid(Widget,Row,Column);
    CellSlot->SetHorizontalAlignment(Column==0?HAlign_Fill:HAlign_Right);
    CellSlot->SetVerticalAlignment(VAlign_Center);
    const float CellScale=Scale>0?Scale:1.f;
    CellSlot->SetPadding(FMargin(Column==0?0.f:12.f/CellScale,4.f/CellScale,0,4.f/CellScale));
    MaterialCellSlots.Add(CellSlot);
}
void UColdSteelForgingWidget::EnsureMaterialRows(int32 Count)
{
    while(MaterialRows.Num()<Count)
    {
        FMaterialRow Row;
        auto* Name=Text(TEXT(""),14);Row.Name=Name;
        auto* Amount=WidgetTree->ConstructWidget<UHorizontalBox>();Row.Amount=Amount;
        auto* Owned=Text(TEXT(""),14,true);Row.Owned=Owned;
        auto* Separator=Text(TEXT(" / "),14,true);Row.Separator=Separator;
        auto* Required=Text(TEXT(""),14,true);Row.Required=Required;
        Separator->SetColorAndOpacity(ColdSteelUI::TextSecondary);
        Required->SetColorAndOpacity(ColdSteelUI::TextSecondary);
        for(auto* Number:{Owned,Separator,Required})
        {
            Number->SetAutoWrapText(false);Number->SetJustification(ETextJustify::Right);
            Amount->AddChildToHorizontalBox(Number)->SetVerticalAlignment(VAlign_Center);
        }
        auto* State=Text(TEXT(""),14);Row.State=State;
        State->SetAutoWrapText(false);State->SetJustification(ETextJustify::Right);
        const int32 GridRow=MaterialRows.Num()+2;
        AddMaterialCell(Name,GridRow,0);AddMaterialCell(Amount,GridRow,1);AddMaterialCell(State,GridRow,2);
        Name->SetVisibility(ESlateVisibility::Collapsed);Amount->SetVisibility(ESlateVisibility::Collapsed);State->SetVisibility(ESlateVisibility::Collapsed);
        MaterialRows.Add(Row);
    }
}
void UColdSteelForgingWidget::NativeOnInitialized()
{
    Super::NativeOnInitialized();SetIsFocusable(true);
    Model=GetGameInstance()->GetSubsystem<UColdSteelStatusModel>();System=GetGameInstance()->GetSubsystem<UColdSteelForgingSystem>();
    SelectedRecipe=NAME_None;
    Shell=WidgetTree->ConstructWidget<UBorder>();Shell->SetHorizontalAlignment(HAlign_Fill);Shell->SetVerticalAlignment(VAlign_Fill);WidgetTree->RootWidget=Shell;
    auto* Layers=WidgetTree->ConstructWidget<UOverlay>();Shell->SetContent(Layers);
    Blur=WidgetTree->ConstructWidget<UBackgroundBlur>();auto* BlurSlot=Layers->AddChildToOverlay(Blur);BlurSlot->SetHorizontalAlignment(HAlign_Fill);BlurSlot->SetVerticalAlignment(VAlign_Fill);
    Blur->SetVisibility(ESlateVisibility::HitTestInvisible);
    auto* Tint=WidgetTree->ConstructWidget<UBorder>();TintSurface=Tint;Tint->SetBrush(ColdSteelWorkbenchTheme::ShellBrush(1.f));Tint->SetPadding(0);
    Tint->SetHorizontalAlignment(HAlign_Fill);Tint->SetVerticalAlignment(VAlign_Fill);
    auto* TintSlot=Layers->AddChildToOverlay(Tint);TintSlot->SetHorizontalAlignment(HAlign_Fill);TintSlot->SetVerticalAlignment(VAlign_Fill);
    Chrome=WidgetTree->ConstructWidget<UColdSteelWorkbenchChrome>();
    Chrome->Configure(ColdSteelWorkbenchTheme::AccentGold,1.f);
    auto* ChromeSlot=Layers->AddChildToOverlay(Chrome);ChromeSlot->SetHorizontalAlignment(HAlign_Fill);ChromeSlot->SetVerticalAlignment(VAlign_Fill);
    auto* Stack=WidgetTree->ConstructWidget<UVerticalBox>();Tint->SetContent(Stack);
    Header=WidgetTree->ConstructWidget<UBorder>();Header->SetBrush(ColdSteelWorkbenchTheme::HeaderBrush(1.f));Stack->AddChildToVerticalBox(Header);
    auto* Head=WidgetTree->ConstructWidget<UHorizontalBox>();Header->SetContent(Head);
    UBorder* OutBadgeBorder=nullptr;UTextBlock* OutBadgeGlyph=nullptr;
    BadgeSize=ColdSteelWorkbenchTheme::BuildCraftBadge(WidgetTree,TEXT("锻"),ColdSteelWorkbenchTheme::AccentGold,ColdSteelWorkbenchTheme::AccentGoldBg,ColdSteelWorkbenchTheme::AccentGoldBright,1.f,OutBadgeBorder,OutBadgeGlyph);
    BadgeBorder=OutBadgeBorder;BadgeGlyph=OutBadgeGlyph;
    if(auto* BS=Head->AddChildToHorizontalBox(BadgeSize)){BS->SetVerticalAlignment(VAlign_Center);BS->SetPadding(FMargin(0,0,10,0));}
    auto* TitleStack=WidgetTree->ConstructWidget<UVerticalBox>();
    TitleStack->SetClipping(EWidgetClipping::ClipToBounds);
    auto* TitleSlot=Head->AddChildToHorizontalBox(TitleStack);TitleSlot->SetSize(FSlateChildSize(ESlateSizeRule::Fill));TitleSlot->SetVerticalAlignment(VAlign_Center);TitleSlot->SetPadding(FMargin(0,0,6,0));
    auto* Title=Text(TEXT("锻造·铸造台"),18,false,true);Title->SetTextOverflowPolicy(ETextOverflowPolicy::Ellipsis);
    TitleStack->AddChildToVerticalBox(Title);
    UTextBlock* OutSupplyLabel=nullptr;
    SupplyPill=ColdSteelWorkbenchTheme::BuildPill(WidgetTree,ColdSteelWorkbenchTheme::SupplyBadgeText(false),ColdSteelWorkbenchTheme::SurfaceInset,ColdSteelWorkbenchTheme::CardBorder,ColdSteelUI::TextSecondary,1.f,OutSupplyLabel,10.5f,true);
    SupplyPillLabel=OutSupplyLabel;
    if(auto* SS=TitleStack->AddChildToVerticalBox(SupplyPill)){SS->SetHorizontalAlignment(HAlign_Left);SS->SetPadding(FMargin(0,3,0,0));}
    UTextBlock* OutRulesLabel=nullptr;RulesButton=Button(ColdSteelWorkbenchTheme::RulesButtonCaption(false),OutRulesLabel);RulesButtonLabel=OutRulesLabel;
    RulesButtonLabel->SetColorAndOpacity(ColdSteelWorkbenchTheme::AccentSteelBlue);
    RulesButton->OnClicked.AddDynamic(this,&ThisClass::HandleRulesToggle);
    RulesSize=WidgetTree->ConstructWidget<USizeBox>();RulesSize->SetContent(RulesButton);ButtonSizes.Add(RulesSize);
    if(auto* RS=Head->AddChildToHorizontalBox(RulesSize)){RS->SetVerticalAlignment(VAlign_Center);RS->SetPadding(FMargin(6,0,6,0));}
    UTextBlock* CloseLabel=nullptr;CloseButton=Button(ColdSteelWorkbenchTheme::EscCloseCaption(),CloseLabel);CloseButton->OnClicked.AddDynamic(this,&ThisClass::HandleClose);
    CloseSize=WidgetTree->ConstructWidget<USizeBox>();CloseSize->SetContent(CloseButton);ButtonSizes.Add(CloseSize);Head->AddChildToHorizontalBox(CloseSize)->SetVerticalAlignment(VAlign_Center);
    Scroll=WidgetTree->ConstructWidget<UColdSteelScrollBox>();Scroll->SetConsumeMouseWheel(EConsumeMouseWheel::Always);ColdSteelUI::ConfigureGoldScrollBox(Scroll,6/Scale);Stack->AddChildToVerticalBox(Scroll)->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
    Body=WidgetTree->ConstructWidget<UBorder>();Body->SetBrushColor(FLinearColor::Transparent);Scroll->AddChild(Body);
    auto* Content=WidgetTree->ConstructWidget<UVerticalBox>();Body->SetContent(Content);
    auto* LessonLabel=Text(TEXT(""),15,false,true);
    LessonLabel->SetAutoWrapText(true);
    LessonLabel->SetColorAndOpacity(ColdSteelUI::HUDGoldLight);
    LessonLabel->SetVisibility(ESlateVisibility::Collapsed);
    SmithLessonHint=LessonLabel;
    Space(Content->AddChildToVerticalBox(LessonLabel),FMargin(6,4,6,10));
    auto* RecipeCard=Card(Content);
    auto* RecipeCaption=Text(TEXT("锻造配方"),12);RecipeCaption->SetColorAndOpacity(ColdSteelUI::TextTertiary);Space(RecipeCard->AddChildToVerticalBox(RecipeCaption),FMargin(0,0,0,4));
    RecipeTitle=Text(TEXT("请选择锻造配方"),15,false,true);Space(RecipeCard->AddChildToVerticalBox(RecipeTitle),FMargin(0,0,0,8));
    RecipeChoice=WidgetTree->ConstructWidget<UDevelopmentItemPicker>();
    RecipeChoice->SetPhysicalFontSizes(true);
    RecipeChoice->OnSelectionChanged.AddDynamic(this,&ThisClass::HandleRecipeSelected);
    ColdSteelToolTip::Set(*RecipeChoice, FText::FromString(TEXT("选择锻造配方；当前工件需领取或废弃后才能更换。")));
    auto* ChoiceSize=WidgetTree->ConstructWidget<USizeBox>();ChoiceSize->SetContent(RecipeChoice);ButtonSizes.Add(ChoiceSize);
    Space(RecipeCard->AddChildToVerticalBox(ChoiceSize),FMargin(0,0,0,8));
    MetalCaption=Text(TEXT("金属胚料 · 选择主材决定伤害保底"),12.5f,false,true);MetalCaption->SetColorAndOpacity(ColdSteelWorkbenchTheme::AccentGold);
    Space(RecipeCard->AddChildToVerticalBox(MetalCaption),FMargin(0,2,0,6));
    MetalChipsBox=WidgetTree->ConstructWidget<UGridPanel>();
    MetalChipsBox->SetColumnFill(0,1.f);
    Space(RecipeCard->AddChildToVerticalBox(MetalChipsBox),FMargin(0,0,0,10));
    MetalChoice=WidgetTree->ConstructWidget<UComboBoxString>();
    PRAGMA_DISABLE_DEPRECATION_WARNINGS
    MetalChoice->ForegroundColor=FSlateColor(ColdSteelUI::TextPrimary);
    PRAGMA_ENABLE_DEPRECATION_WARNINGS
    MetalChoice->OnGenerateWidgetEvent.BindDynamic(this,&ThisClass::GenerateRecipeOption);
    MetalChoice->OnSelectionChanged.AddDynamic(this,&ThisClass::HandleMetalSelected);
    auto* MetalSize=WidgetTree->ConstructWidget<USizeBox>();MetalSize->SetContent(MetalChoice);ButtonSizes.Add(MetalSize);
    MetalSize->SetVisibility(ESlateVisibility::Collapsed);
    RecipeCard->AddChildToVerticalBox(MetalSize);
    Space(RecipeCard->AddChildToVerticalBox(ColdSteelWorkbenchTheme::BuildDivider(WidgetTree,1.f,Dividers,0.72f)),FMargin(0,0,0,10));
    auto* MatHeadRow=WidgetTree->ConstructWidget<UHorizontalBox>();
    Space(RecipeCard->AddChildToVerticalBox(MatHeadRow),FMargin(0,0,0,6));
    Materials=Text(TEXT("所需材料"),14,false,true);
    if(auto* TS=MatHeadRow->AddChildToHorizontalBox(Materials)){TS->SetSize(FSlateChildSize(ESlateSizeRule::Fill));TS->SetVerticalAlignment(VAlign_Center);}
    auto* Source=Text(ColdSteelWorkbenchTheme::MaterialSourceCaption(false),11.5f);Source->SetColorAndOpacity(ColdSteelUI::TextTertiary);Source->SetJustification(ETextJustify::Right);Source->SetAutoWrapText(false);MaterialSource=Source;
    if(auto* SS=MatHeadRow->AddChildToHorizontalBox(Source)){SS->SetVerticalAlignment(VAlign_Center);SS->SetHorizontalAlignment(HAlign_Right);}
    auto* MatFrame=ColdSteelWorkbenchTheme::BuildInsetFrame(WidgetTree,1.f,InsetFrames,FMargin(12.f,8.f),0.72f,1.f);
    RecipeCard->AddChildToVerticalBox(MatFrame);
    auto* Grid=WidgetTree->ConstructWidget<UGridPanel>();MaterialGrid=Grid;Grid->SetColumnFill(0,1.f);MatFrame->SetContent(Grid);
    auto* NameHeader=Text(TEXT("材料"),12);auto* QuantityHeader=Text(TEXT("库存 / 需要"),12);auto* StateHeader=Text(TEXT("状态"),12);
    MaterialQuantityHeader=QuantityHeader;
    for(auto* Label:{NameHeader,QuantityHeader,StateHeader}){Label->SetColorAndOpacity(ColdSteelUI::TextSecondary);Label->SetAutoWrapText(false);}
    AddMaterialCell(NameHeader,0,0);AddMaterialCell(QuantityHeader,0,1);AddMaterialCell(StateHeader,0,2);
    if(auto* TblDivSlot=Grid->AddChildToGrid(ColdSteelWorkbenchTheme::BuildDivider(WidgetTree,1.f,Dividers,0.55f),1,0))
    {TblDivSlot->SetColumnSpan(3);TblDivSlot->SetHorizontalAlignment(HAlign_Fill);TblDivSlot->SetVerticalAlignment(VAlign_Center);TblDivSlot->SetPadding(FMargin(0.f,3.f,0.f,4.f));}
    int32 MaterialRowCount=0;
    for(const auto& Recipe:System->Catalog())MaterialRowCount=FMath::Max(MaterialRowCount,Recipe.Inputs.Num()+1);
    EnsureMaterialRows(MaterialRowCount);
    auto* StateCard=Card(Content);
    Stage=Text(TEXT("准备锻造"),15,false,true);Space(StateCard->AddChildToVerticalBox(Stage),FMargin(0,0,0,8));
    Space(StateCard->AddChildToVerticalBox(ColdSteelWorkbenchTheme::BuildDivider(WidgetTree,1.f,Dividers,0.68f)),FMargin(0,0,0,8));
    auto* MetricsFrame=ColdSteelWorkbenchTheme::BuildInsetFrame(WidgetTree,1.f,InsetFrames,FMargin(10.f,8.f),0.62f,0.92f);
    Space(StateCard->AddChildToVerticalBox(MetricsFrame),FMargin(0,0,0,8));
    auto* MetricsCol=WidgetTree->ConstructWidget<UVerticalBox>();MetricsFrame->SetContent(MetricsCol);
    ResultMetrics=WidgetTree->ConstructWidget<UWrapBox>();Space(MetricsCol->AddChildToVerticalBox(ResultMetrics),FMargin(0,0,0,4));
    Stats=Text(TEXT(""),16,true);ResultMetrics->AddChildToWrapBox(Stats);
    ScoreValue=Text(TEXT(""),16,true);ResultMetrics->AddChildToWrapBox(ScoreValue);
    ColdSteelToolTip::Set(*ScoreValue, FText::FromString(TEXT("工艺评分 = 有效命中 / 20 × 100；材质保底单独计算。")));
    StatLegend=Text(TEXT("剩余时间   /   有效命中   /   工艺伤害"),12);StatLegend->SetColorAndOpacity(ColdSteelUI::TextTertiary);MetricsCol->AddChildToVerticalBox(StatLegend);
    BonusBreakdown=Text(TEXT(""),12);BonusBreakdown->SetColorAndOpacity(ColdSteelUI::TextTertiary);MetricsCol->AddChildToVerticalBox(BonusBreakdown);
    BonusBreakdownRow=WidgetTree->ConstructWidget<UWrapBox>();MetricsCol->AddChildToVerticalBox(BonusBreakdownRow);
    DamageBonusValue=Text(TEXT(""),12);MaterialBonusValue=Text(TEXT(""),12);HitBonusValue=Text(TEXT(""),12);
    for(UTextBlock* Value:{DamageBonusValue.Get(),MaterialBonusValue.Get(),HitBonusValue.Get()})BonusBreakdownRow->AddChildToWrapBox(Value);
    RefundPreview=Text(TEXT(""),12);RefundPreview->SetAutoWrapText(true);RefundPreview->SetColorAndOpacity(ColdSteelUI::TextSecondary);Space(StateCard->AddChildToVerticalBox(RefundPreview),FMargin(0,0,0,0));
    Timer=WidgetTree->ConstructWidget<UProgressBar>();Timer->SetFillColorAndOpacity(ColdSteelWorkbenchTheme::AccentGold);
    TimerSize=WidgetTree->ConstructWidget<USizeBox>();TimerSize->SetContent(Timer);Space(StateCard->AddChildToVerticalBox(TimerSize),FMargin(0,8,0,0));
    MasteryBar=WidgetTree->ConstructWidget<UColdSteelWorkbenchStatBar>();
    MasteryBarSize=WidgetTree->ConstructWidget<USizeBox>();MasteryBarSize->SetContent(MasteryBar);
    Space(StateCard->AddChildToVerticalBox(MasteryBarSize),FMargin(0,6,0,0));
    auto* PreviewCaption=Text(TEXT("成品预览 · 按配方使用对应工胚"),14,false,true);Space(Content->AddChildToVerticalBox(PreviewCaption),FMargin(0,4,0,8));
    BoardSize=WidgetTree->ConstructWidget<USizeBox>();
    auto* PreviewColumns=WidgetTree->ConstructWidget<UHorizontalBox>();BoardSize->SetContent(PreviewColumns);
    Space(Content->AddChildToVerticalBox(BoardSize),FMargin(0,0,0,8));
    Board=WidgetTree->ConstructWidget<UColdSteelForgeBoard>();
    PreviewColumns->AddChildToHorizontalBox(Board)->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
    auto* Parameters=WidgetTree->ConstructWidget<UBorder>();Cards.Add(Parameters);
    PreviewParameterSlot=PreviewColumns->AddChildToHorizontalBox(Parameters);
    PreviewParameterSlot->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
    auto* ParameterScroll=WidgetTree->ConstructWidget<UColdSteelScrollBox>();ColdSteelUI::ConfigureGoldScrollBox(ParameterScroll,6/Scale);Parameters->SetContent(ParameterScroll);
    auto* ParameterContent=WidgetTree->ConstructWidget<UVerticalBox>();ParameterScroll->AddChild(ParameterContent);
    PreviewName=Text(TEXT("—"),15,false,true);Space(ParameterContent->AddChildToVerticalBox(PreviewName),FMargin(0,0,0,4));
    PreviewStage=Text(TEXT("配方基础参数 · 未计锻造品质"),12);PreviewStage->SetColorAndOpacity(ColdSteelUI::TextSecondary);
    Space(ParameterContent->AddChildToVerticalBox(PreviewStage),FMargin(0,0,0,8));
    Space(ParameterContent->AddChildToVerticalBox(ColdSteelWorkbenchTheme::BuildDivider(WidgetTree,1.f,Dividers,0.65f)),FMargin(0,0,0,8));
    PreviewParameterGrid=WidgetTree->ConstructWidget<UGridPanel>();PreviewParameterGrid->SetColumnFill(0,1.f);
    ParameterContent->AddChildToVerticalBox(PreviewParameterGrid);
    PreviewScope=Text(TEXT(""),12);PreviewScope->SetAutoWrapText(true);PreviewScope->SetColorAndOpacity(ColdSteelUI::TextTertiary);
    Space(ParameterContent->AddChildToVerticalBox(PreviewScope),FMargin(0,12,0,0));
    auto* Instructions=Card(Content);
    InstructionsCard=Cards.Last().Get();
    if(InstructionsCard)InstructionsCard->SetVisibility(ESlateVisibility::Collapsed);
    Space(Instructions->AddChildToVerticalBox(Text(TEXT("操作说明与锻造规则"),16,false,true)),FMargin(0,0,0,8));
    auto* Help=Text(TEXT("光圈与命中范围随时间缩小，直到消失。移动鼠标对准后左键落锤，出锤时锁定大小，锤头接触时判定。"),14);Help->SetAutoWrapText(true);Space(Instructions->AddChildToVerticalBox(Help),FMargin(0,0,0,8));
    auto* Rule=Text(FString::Printf(TEXT("每轮 %d 处光圈 · 单处停留 %.1f～%.1f 秒，出锤时锁定大小\n回锤后间隔 %.2f～%.2f 秒 · 每次有效命中 +%.2f%%，命中最多 +%.0f%%\n材质保底与命中提升相加 · 最高档满命中最高 +%.0f%% · 失误不扣保底"),System->TargetCount,System->HitWindowMin,System->HitWindowMax,System->TargetGapMin,System->TargetGapMax,ColdSteelForgeQuality::BonusPerHit*100,ColdSteelForgeQuality::MaxHitBonus*100,(ColdSteelForgeQuality::MaxMaterialBonus+ColdSteelForgeQuality::MaxHitBonus)*100),12);Rule->SetAutoWrapText(true);Rule->SetColorAndOpacity(ColdSteelUI::TextSecondary);Space(Instructions->AddChildToVerticalBox(Rule),FMargin(0,0,0,8));
    auto* Exit=Text(TEXT("普通制作在开始时扣料；免材料制作不扣料、不返料。中途返回按当前命中数结算；成品可领取或废弃。实际投入材料按每种一半返还，零头向下取整。"),12);Exit->SetAutoWrapText(true);Exit->SetColorAndOpacity(ColdSteelUI::TextTertiary);Instructions->AddChildToVerticalBox(Exit);
    Footer=WidgetTree->ConstructWidget<UBorder>();Footer->SetBrush(ColdSteelWorkbenchTheme::FooterBrush(1.f));Stack->AddChildToVerticalBox(Footer);
    auto* Foot=WidgetTree->ConstructWidget<UVerticalBox>();Footer->SetContent(Foot);
    Status=Text(TEXT(""),14);Status->SetAutoWrapText(true);Status->SetColorAndOpacity(ColdSteelUI::TextSecondary);Space(Foot->AddChildToVerticalBox(Status),FMargin(0,0,0,8));
    auto* Actions=WidgetTree->ConstructWidget<UHorizontalBox>();Foot->AddChildToVerticalBox(Actions);
    UTextBlock* NewActionLabel=nullptr;ActionButton=Button(TEXT("开始锻造"),NewActionLabel);ActionLabel=NewActionLabel;ActionButton->OnClicked.AddDynamic(this,&ThisClass::HandleAction);
    auto* ActionSize=WidgetTree->ConstructWidget<USizeBox>();ActionSize->SetContent(ActionButton);ButtonSizes.Add(ActionSize);Actions->AddChildToHorizontalBox(ActionSize)->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
    UTextBlock* DiscardLabel=nullptr;DiscardButton=Button(TEXT("废弃成品"),DiscardLabel);DiscardButton->OnClicked.AddDynamic(this,&ThisClass::HandleDiscard);
    ColdSteelToolTip::Set(*DiscardButton, FText::FromString(TEXT("废弃未领取的成品；实际返还见本轮材料说明。免材料制作不返料；背包空间不足时保留成品。")));
    auto* DiscardSize=WidgetTree->ConstructWidget<USizeBox>();DiscardSize->SetContent(DiscardButton);ButtonSizes.Add(DiscardSize);DiscardActionSlot=Actions->AddChildToHorizontalBox(DiscardSize);DiscardActionSlot->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
    UTextBlock* SmeltLabel=nullptr;SmeltingButton=Button(TEXT("冶炼队列 / 领锭"),SmeltLabel);SmeltingButton->OnClicked.AddDynamic(this,&ThisClass::HandleSmelting);
    auto* Utilities=WidgetTree->ConstructWidget<UHorizontalBox>();Space(Foot->AddChildToVerticalBox(Utilities),FMargin(0,ColdSteelUI::ActionGap,0,0));
    auto* SmeltSize=WidgetTree->ConstructWidget<USizeBox>();SmeltSize->SetContent(SmeltingButton);ButtonSizes.Add(SmeltSize);SecondaryActionSlot=Utilities->AddChildToHorizontalBox(SmeltSize);SecondaryActionSlot->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
    UpdateScale();LoadMold();Refresh();
}
void UColdSteelForgingWidget::NativeConstruct()
{
    Super::NativeConstruct();if(Model&&!ChangedHandle.IsValid())ChangedHandle=Model->OnChanged.AddWeakLambda(this,[this]{bMaterialsDirty=true;});
}
void UColdSteelForgingWidget::NativeDestruct()
{
    if(RecipeChoice)RecipeChoice->CloseMenu();
    if(Model&&ChangedHandle.IsValid()){Model->OnChanged.Remove(ChangedHandle);ChangedHandle.Reset();}
    Super::NativeDestruct();
}
void UColdSteelForgingWidget::SetStation(AVoxelBuildWorld* InWorld,FIntVector InCell)
{
    SeenPlanRevision=INDEX_NONE;
    World=InWorld;Cell=InCell;Notice.Reset();bEntryError=false;bMaterialsDirty=true;
    if(System&&!System->Active()&&!System->Job().Id.IsEmpty()&&!System->Job().bFinished)System->Finish(Notice);
    if(System&&!System->Job().Id.IsEmpty())SelectedRecipe=System->Job().Recipe;
    LoadMold();Refresh();
}
void UColdSteelForgingWidget::ShowEntryError(const FString& Reason)
{
    Notice=Reason;bEntryError=true;Refresh();
}
void UColdSteelForgingWidget::SetInputReady(bool bReady)
{
    if(bInputReady==bReady)return;
    if(!bReady&&RecipeChoice)RecipeChoice->CloseMenu();
    bInputReady=bReady;if(Board)Board->SetIsEnabled(bReady);Refresh();
}
void UColdSteelForgingWidget::LoadMold()
{
    const auto* Recipe=System?System->Find(SelectedRecipe):nullptr;if(!Recipe||LoadedMold==Recipe->Mold)return;
    LoadedMold=Recipe->Mold;MoldTexture=ColdSteelWorkbenchTheme::LoadIcon(this,Recipe->Mold);
    if(Board)Board->Configure(nullptr,MoldTexture); // Recipe reference only; world contact owns scoring.
}
void UColdSteelForgingWidget::RefreshProductPreview()
{
    using ColdSteelForgePresentation::SetText;
    const auto* Recipe=System->Find(SelectedRecipe);
    const auto& Job=System->Job();
    const bool HasJob=!Job.Id.IsEmpty();
    FColdSteelItem Item=HasJob?Job.Item:Recipe?Model->CreateItem(Recipe->Output):FColdSteelItem{};
    if(HasJob)ColdSteelForgeQuality::Apply(Item,Job);
    else if(const auto* Metal=System->FindChoice(SelectedRecipe,SelectedMetal))
    {
        FColdSteelForgeJob Preview;Preview.QualityVersion=ColdSteelForgeQuality::Version;
        Preview.Metal=Metal->Item;Preview.MaterialBonus=Metal->Bonus;
        Preview.MaterialName=ColdSteelInventory::Text(Model->CreateItem(Metal->Item.ToString()),TEXT("name"));
        ColdSteelForgeQuality::Apply(Item,Preview);
    }
    const auto Data=Item.Data.IsEmpty()?FColdSteelTooltipContent{}:
        BuildColdSteelItemTooltip(Item,Model,GetGameInstance()->GetSubsystem<UGunsmithSystem>());
    SetText(PreviewName,Data.Name.IsEmpty()?TEXT("暂无成品参数"):Data.Name);
    SetText(PreviewStage,HasJob?(Job.bFinished?TEXT("成品实际参数 · 已计锻造加成"):TEXT("工件当前参数 · 已计锻造加成")):TEXT("材质保底参数 · 未计命中提升"));
    SetText(PreviewScope,Data.ValueScope);
    while(PreviewRows.Num()<Data.Summary.Num())
    {
        const int32 Index=PreviewRows.Num();
        auto* Name=Text(TEXT(""),14);Name->SetColorAndOpacity(ColdSteelUI::TextSecondary);
        auto* Value=Text(TEXT(""),14,true);Value->SetJustification(ETextJustify::Right);
        const float S=FMath::Max(.1f,Scale);
        for(int32 Column=0;Column<2;++Column)
        {
            auto* ParameterCellSlot=PreviewParameterGrid->AddChildToGrid(Column==0?Name:Value,Index,Column);
            ParameterCellSlot->SetVerticalAlignment(VAlign_Center);ParameterCellSlot->SetHorizontalAlignment(HAlign_Fill);
            ParameterCellSlot->SetPadding(FMargin(Column==0?0.f:12.f/S,6.f/S,0,6.f/S));PreviewCellSlots.Add(ParameterCellSlot);
        }
        PreviewRows.Add({Name,Value});
    }
    for(int32 Index=0;Index<PreviewRows.Num();++Index)
    {
        const auto& Row=PreviewRows[Index];const bool Visible=Data.Summary.IsValidIndex(Index);
        Row.Name->SetVisibility(Visible?ESlateVisibility::HitTestInvisible:ESlateVisibility::Collapsed);
        Row.Value->SetVisibility(Visible?ESlateVisibility::HitTestInvisible:ESlateVisibility::Collapsed);
        if(Visible){SetText(Row.Name.Get(),Data.Summary[Index].Label);SetText(Row.Value.Get(),Data.Summary[Index].Value);}
    }
}
void UColdSteelForgingWidget::UpdateScale()
{
    const float NewScale=ColdSteelUI::PixelScale(this);if(FMath::IsNearlyEqual(Scale,NewScale,.001f))return;Scale=FMath::Max(.1f,NewScale);
    for(const auto& L:Labels)if(auto* T=L.Widget.Get())T->SetFont(ColdSteelWorkbenchTheme::WorkbenchFont(L.Pixels,Scale,L.Numeric,L.Medium));
    RecipeOptionWidgets.RemoveAll([](const auto& Entry){return !Entry.IsValid();});
    for(const auto& Option:RecipeOptionWidgets)if(auto* Widget=Option.Get())Widget->SetPixelScale(Scale);
    for(const auto& W:Buttons)if(auto* B=W.Get()){ColdSteelWorkbenchTheme::StyleButton(B,Scale,ColdSteelWorkbenchTheme::EButtonKind::Secondary,ColdSteelWorkbenchTheme::AccentGold);if(auto* ButtonSlot=Cast<UButtonSlot>(B->GetContent()->Slot))ButtonSlot->SetPadding(FMargin(10/Scale,4/Scale));}
    ColdSteelWorkbenchTheme::StyleButton(ActionButton,Scale,ColdSteelWorkbenchTheme::EButtonKind::PrimaryAccent,ColdSteelWorkbenchTheme::AccentGold);
    ColdSteelWorkbenchTheme::SyncPrimaryButtonInk(ActionButton,ActionLabel);
    ColdSteelWorkbenchTheme::StyleButton(CloseButton,Scale,ColdSteelWorkbenchTheme::EButtonKind::CloseEsc,ColdSteelWorkbenchTheme::AccentGold);
    ColdSteelWorkbenchTheme::StyleButton(RulesButton,Scale,ColdSteelWorkbenchTheme::EButtonKind::RulesPill,ColdSteelWorkbenchTheme::AccentGold);
    if(CloseButton)if(auto* CS=Cast<UButtonSlot>(CloseButton->GetContent()->Slot))CS->SetPadding(FMargin(6/Scale,4/Scale));
    if(RulesButton)if(auto* RS=Cast<UButtonSlot>(RulesButton->GetContent()->Slot))RS->SetPadding(FMargin(6/Scale,4/Scale));
    for(const auto& W:ButtonSizes)if(auto* S=W.Get())S->SetHeightOverride(ColdSteelUI::ActionHeight/Scale);
    if(CloseSize){CloseSize->SetWidthOverride(78.f/Scale);CloseSize->SetHeightOverride(32.f/Scale);}
    if(RulesSize){RulesSize->SetWidthOverride(64.f/Scale);RulesSize->SetHeightOverride(32.f/Scale);}
    ColdSteelWorkbenchTheme::UpdateCraftBadge(BadgeSize,BadgeBorder,BadgeGlyph,ColdSteelWorkbenchTheme::AccentGold,ColdSteelWorkbenchTheme::AccentGoldBg,ColdSteelWorkbenchTheme::AccentGoldBright,Scale);
    bLastInTownSupply=ColdSteelWorkbenchTheme::IsInTownSupply(this);
    bSupplyInit=true;
    if(SupplyPill&&SupplyPillLabel)ColdSteelWorkbenchTheme::UpdateSupplyPill(SupplyPill,SupplyPillLabel,bLastInTownSupply,Scale);
    SecondaryActionSlot->SetPadding(FMargin(0));
    ResultMetrics->SetInnerSlotPadding(FVector2D(12/Scale,4/Scale));BonusBreakdownRow->SetInnerSlotPadding(FVector2D(12/Scale,4/Scale));
    if(MetalChipsBox)
    {
        for(UWidget* Child:MetalChipsBox->GetAllChildren())
        {
            if(auto* GS=Cast<UGridSlot>(Child->Slot))
            {
                GS->SetPadding(FMargin(0.f,GS->GetRow()==0?0.f:6.f/Scale,0.f,0.f));
            }
        }
    }
    for(const auto& Chip:MetalChips)
    {
        if(auto* S=Chip.BoxSize.Get()){S->ClearMinDesiredWidth();S->SetMinDesiredHeight(54.f/Scale);}
        if(auto* IS=Chip.IconSize.Get())
        {
            const UTexture2D* Tex=Chip.Icon.IsValid()?Cast<UTexture2D>(Chip.Icon->GetBrush().GetResourceObject()):nullptr;
            ColdSteelWorkbenchTheme::ResizeNaturalIcon(IS,Tex,54.f,27.f,Scale,true);
        }
    }
    if(MasteryBarSize)MasteryBarSize->SetHeightOverride(10.f/Scale);
    DiscardActionSlot->SetPadding(FMargin(ColdSteelUI::ActionGap/Scale,0,0,0));
    RecipeChoice->SetPixelScale(Scale);
    {
    auto* Choice=MetalChoice.Get();
    auto ComboStyle=Choice->GetWidgetStyle();auto ComboButton=ComboStyle.ComboButtonStyle;
    ComboButton.SetButtonStyle(ColdSteelWorkbenchTheme::MakeButtonStyle(Scale,ColdSteelWorkbenchTheme::EButtonKind::Neutral,ColdSteelWorkbenchTheme::AccentGold));
    ComboButton.SetMenuBorderBrush(ColdSteelWorkbenchTheme::CardBrush(Scale));
    ComboButton.SetDownArrowImage(ColdSteelWorkbenchTheme::DownArrowBrush(Scale));
    ComboButton.SetDownArrowPadding(FMargin(4/Scale,0,0,0));ComboButton.SetShadowOffset(FVector2D::ZeroVector);
    ComboStyle.SetComboButtonStyle(ComboButton);Choice->SetWidgetStyle(ComboStyle);
    Choice->SetContentPadding(FMargin(22/Scale,4/Scale,10/Scale,4/Scale));
    Choice->SetMaxListHeight(240/Scale);
    auto ItemStyle=Choice->GetItemStyle();
    ItemStyle.SetEvenRowBackgroundBrush(ColdSteelWorkbenchTheme::InsetBrush(Scale));
    ItemStyle.SetOddRowBackgroundBrush(ItemStyle.EvenRowBackgroundBrush);
    ItemStyle.SetEvenRowBackgroundHoveredBrush(ColdSteelWorkbenchTheme::CardBrush(Scale,true,ColdSteelWorkbenchTheme::AccentGold));
    ItemStyle.SetOddRowBackgroundHoveredBrush(ItemStyle.EvenRowBackgroundHoveredBrush);
    ItemStyle.SetActiveBrush(ColdSteelWorkbenchTheme::CardBrush(Scale,true,ColdSteelWorkbenchTheme::AccentGold));
    ItemStyle.SetInactiveBrush(ItemStyle.ActiveBrush);Choice->SetItemStyle(ItemStyle);
    }
    // Symmetric padding keeps the two visible halves equally wide.
    if(auto* LeftSlot=Cast<UHorizontalBoxSlot>(Board->Slot))LeftSlot->SetPadding(FMargin(0,0,4/Scale,0));
    PreviewParameterSlot->SetPadding(FMargin(4/Scale,0,0,0));
    for(const auto& PreviewCell:PreviewCellSlots)if(auto* S=PreviewCell.Get())
        S->SetPadding(FMargin(S->GetColumn()==0?0.f:12.f/Scale,6.f/Scale,0,6.f/Scale));
    for(const auto& C:Cards)if(auto* Border=C.Get()){Border->SetBrush(ColdSteelWorkbenchTheme::CardBrush(Scale));Border->SetPadding(12/Scale);}
    for(const auto& Row:RowSpacings)if(auto* RowSlot=Row.Slot.Get())RowSlot->SetPadding(Row.Padding*(1.f/Scale));
    for(const auto& MaterialCell:MaterialCellSlots)if(auto* CellSlot=MaterialCell.Get())
        CellSlot->SetPadding(FMargin(CellSlot->GetColumn()==0?0.f:12.f/Scale,4.f/Scale,0,4.f/Scale));
    ColdSteelWorkbenchTheme::UpdateDividers(Dividers,Scale);
    ColdSteelWorkbenchTheme::UpdateInsetFrames(InsetFrames,Scale);
    Scroll->SetScrollbarThickness(FVector2D(6/Scale,6/Scale));Scroll->SetScrollbarPadding(FMargin(4/Scale,0,0,0));
    TimerSize->SetHeightOverride(4/Scale);
    FProgressBarStyle Progress;Progress.SetBackgroundImage(ColdSteelUI::RoundedBrush(ColdSteelWorkbenchTheme::SurfaceShowcase,2.f/Scale,ColdSteelWorkbenchTheme::SubtleBorder,0.5f/Scale));
    Progress.SetFillImage(ColdSteelUI::RoundedBrush(FLinearColor::White,2.f/Scale,FLinearColor::Transparent,0));Timer->SetWidgetStyle(Progress);
    Shell->SetBrush(ColdSteelUI::RoundedBrush(FLinearColor::Transparent,12.f/Scale,FLinearColor::Transparent,0.f));Shell->SetPadding(0.f);
    if(TintSurface)TintSurface->SetBrush(ColdSteelWorkbenchTheme::ShellBrush(Scale));
    if(Chrome)Chrome->Configure(ColdSteelWorkbenchTheme::AccentGold,Scale,12.f);
    ColdSteelWorkbenchTheme::DisableRedundantBlur(Blur);
    Header->SetBrush(ColdSteelWorkbenchTheme::HeaderBrush(Scale));Header->SetPadding(FMargin(16/Scale,12/Scale));
    Body->SetPadding(FMargin(14/Scale,12/Scale));
    Footer->SetBrush(ColdSteelWorkbenchTheme::FooterBrush(Scale));Footer->SetPadding(FMargin(16/Scale,12/Scale));
    bMaterialsDirty=true;
}
void UColdSteelForgingWidget::NativeTick(const FGeometry& Geometry,float DeltaTime)
{
    Super::NativeTick(Geometry,DeltaTime);UpdateScale();
    const float Height=FMath::Clamp(float(Geometry.GetLocalSize().Y)*Scale-520.f,200.f,420.f)/Scale;
    if(!FMath::IsNearlyEqual(Height,BoardHeight,.5f)){BoardHeight=Height;BoardSize->SetHeightOverride(Height);}
    RefreshClock+=DeltaTime;
    if(RefreshClock>=.05f){RefreshClock=0;Refresh();}
}
void UColdSteelForgingWidget::Refresh()
{
    using ColdSteelForgePresentation::SetText;
    if(!System||!Model||!ActionButton)return;
    const auto& Job=System->Job();const bool Pending=!Job.Id.IsEmpty(),Active=System->Active();
    const int32 PlanRevision=EquipmentPlans::PickerRevision(Model);
    if(SeenPlanRevision!=PlanRevision)
    {
        SeenPlanRevision=PlanRevision;
        TArray<FColdSteelCatalogEntry> RecipeOptions;
        for(const auto& Recipe:System->Catalog())
        {
            if(!EquipmentPlans::Knows(Model,Recipe.Id))continue;
            const auto Item=Model->CreateItem(Recipe.Output);
            FColdSteelCatalogEntry Entry;
            // The visible order is grouped; callbacks must retain the actual recipe ID.
            Entry.Definition=Recipe.Id.ToString();
            Entry.Name=ColdSteelInventory::Text(Item,TEXT("name"));
            Entry.Group=Recipe.Blank==TEXT("warhammer")?TEXT("双手锤"):
                Recipe.Blank==TEXT("single_handed")?TEXT("单手武器"):ColdSteelInventory::Text(Item,TEXT("weaponTypeTag"));
            if(Entry.Group.IsEmpty())Entry.Group=TEXT("其他武器");
            Entry.GroupOrder=Entry.Group==TEXT("双手剑")?0:Entry.Group==TEXT("双手锤")?1:
                Entry.Group==TEXT("双手刀")?2:Entry.Group==TEXT("单手武器")?3:4;
            RecipeOptions.Add(MoveTemp(Entry));
        }
        RecipeOptions.StableSort([](const auto& A,const auto& B)
        {
            if(A.GroupOrder!=B.GroupOrder)return A.GroupOrder<B.GroupOrder;
            return A.Group<B.Group;
        });
        VisiblePlans.Reset();
        for(const auto& Option:RecipeOptions)VisiblePlans.Add(FName(*Option.Definition));
        RecipeChoice->SetOptions(RecipeOptions,SelectedRecipe.ToString(),true);
        bMaterialsDirty=true;
    }
    if(!Pending&&!VisiblePlans.Contains(SelectedRecipe))
    {
        const FName Next=VisiblePlans.IsEmpty()?NAME_None:VisiblePlans[0];
        if(SelectedRecipe!=Next){SelectedRecipe=Next;bMaterialsDirty=true;LoadMold();}
    }
    const bool Free=Pending?Job.bMaterialsWaived:UDevelopmentTuningSubsystem::IsFreeCrafting(Model);
    if(Pending&&SelectedRecipe!=Job.Recipe)
    {SelectedRecipe=Job.Recipe;bMaterialsDirty=true;LoadMold();}
    const auto* Recipe=System->Find(SelectedRecipe);
    const bool Legacy=Pending&&Job.QualityVersion<ColdSteelForgeQuality::Version;
    // A paid crystal sword from an older save may still have a regular ingot.
    const bool Quantities=Recipe&&!Recipe->QuantityTiers.IsEmpty()&&
        (!Pending||Job.Metal==Recipe->QuantityTiers[0].Item);
    const auto& Choices=Quantities?Recipe->QuantityTiers:System->Metals();
    const bool bInTownNow=ColdSteelWorkbenchTheme::IsInTownSupply(this);
    if(!bSupplyInit||bInTownNow!=bLastInTownSupply)
    {
        bSupplyInit=true;bLastInTownSupply=bInTownNow;
        if(SupplyPill&&SupplyPillLabel)
        {
            ColdSteelWorkbenchTheme::UpdateSupplyPill(SupplyPill,SupplyPillLabel,bInTownNow,Scale);
        }
        bMaterialsDirty=true;
    }
    if(!MetalChoice->GetOptionCount()||Quantities!=bShowingQuantities)
    {
        bShowingQuantities=Quantities;
        MetalChoice->ClearOptions();
        for(const auto& M:Choices)
        {
            const FString Name=ColdSteelInventory::Text(Model->CreateItem(M.Item.ToString()),TEXT("name"));
            MetalChoice->AddOption(Quantities?
                FString::Printf(TEXT("%s ×%lld · 保底 +%.0f%%"),*Name,M.Units,M.Bonus*100):
                FString::Printf(TEXT("%s · 保底 +%.0f%%"),*Name,M.Bonus*100));
        }
        RebuildMetalChips(Choices,Quantities);
        SetText(MetalCaption,Quantities?TEXT("魔晶锭用量 · 选择投入决定伤害保底"):TEXT("金属胚料 · 选择主材决定伤害保底"));
        ColdSteelToolTip::Set(*MetalChoice,FText::FromString(Quantities?
            TEXT("仅用高密度魔晶锭。8 块起，每多投入 2 块，保底提高 2 个百分点，18 块封顶。"):
            TEXT("每轮选择一种金属锭，开始后锁定材质与保底加成。")));
        bMaterialsDirty=true;
    }
    const FName Wanted=Quantities?LastQuantityChoice:LastOrdinaryMetal;
    const auto* Metal=Choices.FindByPredicate([&](const auto& M)
    {
        return Pending ? M.Item==Job.Metal&&(!Quantities||FMath::IsNearlyEqual(M.Bonus,double(Job.MaterialBonus),1.e-6))
                       : M.Key()==Wanted;
    });
    if(!Metal&&!Pending&&!Choices.IsEmpty())Metal=&Choices[0];
    const FName Key=Metal?Metal->Key():NAME_None;
    if(SelectedMetal!=Key){SelectedMetal=Key;bMaterialsDirty=true;}
    if(bMaterialsDirty)
    {
        RefreshProductPreview();
        RecipeChoice->SetSelectedOption(SelectedRecipe.ToString());
        const int32 MetalIndex=Legacy?INDEX_NONE:Choices.IndexOfByPredicate([this](const auto& M){return M.Key()==SelectedMetal;});
        if(MetalChoice->GetSelectedIndex()!=MetalIndex)MetalChoice->SetSelectedIndex(MetalIndex);
        SelectedMetalName=Pending?Job.MaterialName:Metal?ColdSteelInventory::Text(Model->CreateItem(Metal->Item.ToString()),TEXT("name")):TEXT("未选择");
        SetText(RecipeTitle,Recipe?FString::Printf(TEXT("配方选择 · %d 款"),VisiblePlans.Num()):EquipmentPlans::NoneKnown);
        TArray<FColdSteelCraftingInput> DisplayInputs;
        bool bPaidAvailable=true;
        if(Pending)
        {
            TMap<FString,int64> Paid;bPaidAvailable=System->GetPaidMaterials(Paid);
            // Preserve recipe order, then show any paid materials from an older recipe.
            if(Recipe)for(const auto& Input:Recipe->Inputs)if(const auto* Count=Paid.Find(Input.Item))
            {DisplayInputs.Add({Input.Item,*Count});Paid.Remove(Input.Item);}
            TArray<FString> Definitions;Paid.GetKeys(Definitions);Definitions.Sort();
            for(const auto& Definition:Definitions)DisplayInputs.Add({Definition,Paid[Definition]});
        }
        else if(Recipe)System->InputsFor(SelectedRecipe,SelectedMetal,DisplayInputs);
        SetText(Materials,Free?TEXT("免材料制作"):Pending?TEXT("本轮已投入材料"):TEXT("所需材料"));
        SetText(MaterialSource.Get(),Free?TEXT("本轮不扣材料 · 免费工件废弃不返料"):Pending?(bPaidAvailable?TEXT("本轮材料已扣除"):TEXT("投入材料记录不可用"))
            :Recipe?ColdSteelWorkbenchTheme::MaterialSourceCaption(bInTownNow):FString(TEXT("暂无可用配方")));
        SetText(MaterialQuantityHeader.Get(),Pending?TEXT("已投入数量"):Free?TEXT("库存 / 本次消耗"):TEXT("库存 / 需要"));
        EnsureMaterialRows(DisplayInputs.Num());
        for(int32 MaterialIndex=0;MaterialIndex<MaterialRows.Num();++MaterialIndex)
        {
            const auto& Row=MaterialRows[MaterialIndex];
            const bool bHasInput=DisplayInputs.IsValidIndex(MaterialIndex);
            const auto RowVisibility=bHasInput?ESlateVisibility::HitTestInvisible:ESlateVisibility::Collapsed;
            Row.Name->SetVisibility(RowVisibility);Row.Amount->SetVisibility(RowVisibility);Row.State->SetVisibility(RowVisibility);
            if(!bHasInput)continue;
            const auto& Input=DisplayInputs[MaterialIndex];const int64 Owned=Pending?Input.Count:Model->CountMaterial(Input.Item);
            SetText(Row.Name.Get(),ColdSteelInventory::Text(Model->CreateItem(Input.Item),TEXT("name")));
            SetText(Row.Owned.Get(),FString::Printf(TEXT("%lld"),Owned));
            SetText(Row.Required.Get(),FString::Printf(TEXT("%lld"),Free?int64(0):Input.Count));
            Row.Separator->SetVisibility(Pending?ESlateVisibility::Collapsed:ESlateVisibility::HitTestInvisible);
            Row.Required->SetVisibility(Pending?ESlateVisibility::Collapsed:ESlateVisibility::HitTestInvisible);
            const bool bEnough=Free||Owned>=Input.Count;
            const FLinearColor QuantityColor=Pending?ColdSteelUI::TextPrimary:bEnough?ColdSteelUI::Success:ColdSteelUI::Danger;
            Row.Owned->SetColorAndOpacity(QuantityColor);
            SetText(Row.State.Get(),Free?TEXT("免消耗"):Pending?TEXT("已投入"):bEnough?TEXT("充足"):FString::Printf(TEXT("缺 %lld"),Input.Count-Owned));
            Row.State->SetColorAndOpacity(Pending?ColdSteelUI::TextSecondary:QuantityColor);
        }
        bCanStart=System->CanStart(SelectedRecipe,StartReason,SelectedMetal);
        TArray<FColdSteelCraftingInput> Refund;FString RefundReason;
        bCanDiscard=System->GetDiscardRefund(Refund,RefundReason);
        if(bCanDiscard)
        {
            TArray<FString> Returned;
            for(const auto& In:Refund)Returned.Add(FString::Printf(TEXT("%s × %lld"),*ColdSteelInventory::Text(Model->CreateItem(In.Item),TEXT("name")),In.Count));
            RefundReason=Job.bMaterialsWaived?TEXT("本轮免材料制作 · 废弃不返料"):Returned.IsEmpty()?TEXT("废弃返还：无（各项材料折半不足 1 个）")
                :TEXT("废弃返还至背包：")+FString::Join(Returned,TEXT("、"));
        }
        SetText(RefundPreview,RefundReason);bMaterialsDirty=false;
    }
    RefundPreview->SetVisibility(Pending&&Job.bFinished&&!Active?ESlateVisibility::HitTestInvisible:ESlateVisibility::Collapsed);
    const int32 Hits=Pending?Job.Hits:0;
    const double Base=Pending?Job.MaterialBonus:Metal?Metal->Bonus:0.;
    const bool Finished=Pending&&Job.bFinished&&!Active;
    const float Score=100.f*Hits/System->TargetCount;
    const FLinearColor QualityColor=ColdSteelCraftingResultStyle::ScoreColor(Score);
    Stage->SetColorAndOpacity(Finished?QualityColor:ColdSteelUI::TextPrimary);
    ScoreValue->SetVisibility(Pending?ESlateVisibility::HitTestInvisible:ESlateVisibility::Collapsed);
    SetText(ScoreValue,Finished?FString::Printf(TEXT("%.0f 分"),Score):TEXT("待完成"));
    ScoreValue->SetColorAndOpacity(Finished?QualityColor:ColdSteelUI::TextTertiary);
    BonusBreakdown->SetVisibility(Legacy?ESlateVisibility::HitTestInvisible:ESlateVisibility::Collapsed);
    SetText(BonusBreakdown,TEXT("旧工件 · 保留原投入与品质结算规则"));
    BonusBreakdownRow->SetVisibility(Pending?ESlateVisibility::HitTestInvisible:ESlateVisibility::Collapsed);
    MaterialBonusValue->SetVisibility(Legacy?ESlateVisibility::Collapsed:ESlateVisibility::HitTestInvisible);
    HitBonusValue->SetVisibility(Legacy?ESlateVisibility::Collapsed:ESlateVisibility::HitTestInvisible);
    if(Pending)
    {
        ColdSteelCraftingResultStyle::SetBonus(DamageBonusValue,TEXT("伤害"),System->Multiplier(Job)-1);
        ColdSteelCraftingResultStyle::SetBonus(MaterialBonusValue,TEXT("材质"),Base);
        ColdSteelCraftingResultStyle::SetBonus(HitBonusValue,TEXT("命中"),ColdSteelForgeQuality::HitBonus(Hits));
    }
    if(Active)
    {
        const double T=System->Elapsed();SetText(Stage,T<0?FString::Printf(TEXT("准备 · %d"),FMath::CeilToInt(-T)):TEXT("锻打中"));
        SetText(Stats,FString::Printf(TEXT("光圈 %02d / 20   ·   命中 %02d / 20"),System->ResolvedTargets(),Hits));
        Timer->SetPercent(float(System->ResolvedTargets())/System->TargetCount);
    }
    else
    {
        SetText(Stage,Pending?(Job.bFinished?TEXT("交付成品 · ")+System->Quality(Hits):TEXT("工件待结算")):TEXT("选择工件 · 准备锻造"));
        SetText(Stats,Pending?FString::Printf(TEXT("命中 %02d / 20"),Hits):
            FString::Printf(TEXT("+%.2f%%  →  +%.2f%%"),Base*100,(Base+ColdSteelForgeQuality::MaxHitBonus)*100));Timer->SetPercent(Finished?1.f:0.f);
    }
    SetText(StatLegend,TEXT("材质保底 → 满命中上限 · 锻造伤害加成"));
    StatLegend->SetVisibility(Pending?ESlateVisibility::Collapsed:ESlateVisibility::HitTestInvisible);
    Stats->SetColorAndOpacity(Pending?ColdSteelUI::TextPrimary:ColdSteelUI::TextSecondary);
    Timer->SetFillColorAndOpacity(Finished?QualityColor:ColdSteelWorkbenchTheme::AccentGold);
    if(MasteryBar)
    {
        const float BasePct=0.46f;
        const float FloorPct=FMath::Clamp(BasePct+float(Base)*1.15f,BasePct,0.96f);
        const float CeilPct=FMath::Clamp(BasePct+float(Base+(Pending?ColdSteelForgeQuality::HitBonus(Hits):ColdSteelForgeQuality::MaxHitBonus))*1.15f,FloorPct,0.98f);
        MasteryBar->SetValues(BasePct,FloorPct,CeilPct,Scale);
    }
    SetText(ActionLabel,Active?TEXT("锻打进行中"):Pending?(Job.bFinished?TEXT("领取成品"):TEXT("重试结算")):TEXT("开始锻造"));
    FString Reason;bool Can=false;
    if(!Active&&!Pending){Can=bCanStart;Reason=StartReason;FString ReadyReason;if(!HUD||!HUD->CanStartWorldForging(ReadyReason)){Can=false;Reason=ReadyReason;}}
    else if(Pending&&!Active){Can=true;Reason=Job.bFinished?(Free?TEXT("可领取成品或直接废弃；本轮免材料，废弃不返料。"):TEXT("领取成品，或废弃返还一半材料；背包需有足够空间。")):TEXT("工件尚未结算，请重试结算。");}
    else Reason=TEXT("锤头接触热区时计分；每次有效命中增加 0.75% 伤害加成。");
    ActionButton->SetIsEnabled(bInputReady&&Can);
    ColdSteelWorkbenchTheme::SyncPrimaryButtonInk(ActionButton,ActionLabel);
    const bool bCanChoose=bInputReady&&!Active&&!Pending&&VisiblePlans.Num()>1;
    if(!bCanChoose&&RecipeChoice->GetIsEnabled())RecipeChoice->CloseMenu();
    RecipeChoice->SetIsEnabled(bCanChoose);
    const bool bCanChooseMetal=bInputReady&&!Active&&!Pending&&Recipe&&Choices.Num()>1;
    MetalChoice->SetIsEnabled(bCanChooseMetal);
    UpdateMetalChipStates(Choices,Quantities,bCanChooseMetal);
    DiscardButton->SetIsEnabled(bInputReady&&Pending&&Job.bFinished&&!Active&&bCanDiscard);
    FIntVector Furnace;const bool Linked=World.IsValid()&&World->FindCastingFurnace(Cell,Furnace);
    SmeltingButton->SetIsEnabled(bInputReady&&Linked&&!Active);
    const FString Message=bEntryError?Notice:!System->Error().IsEmpty()?System->Error():!Notice.IsEmpty()?Notice:Reason;
    SetText(Status,Message);
    if(auto* Coach=SmithLessonHint.Get())
    {
        FString Guide;
        if(!Active&&BlacksmithApprenticeship::GuideActive(Model))
        {
            const auto& Profile=Model->ProfileView();
            const int32 Step=BlacksmithApprenticeship::LessonStep(Profile);
            if(BlacksmithApprenticeship::NeedsSupplies(Profile))
                Guide=TEXT("打铁修炼 · 先找福克斯领取教学物品。");
            else if(Step==1)Guide=TEXT("打铁修炼 1/5 · 打开背包，右键使用「制作图纸·锻钢双手剑」。");
            else if(Step==2)
                Guide=FString::Printf(TEXT("打铁修炼 2/5 · 前往西侧炉棚冶炼。还需领取 %d 块金属锭。"),
                    BlacksmithApprenticeship::RequiredIngots-BlacksmithApprenticeship::IngotsCollected(BlacksmithApprenticeship::Stage(Profile)));
            else if(Step==5)Guide=TEXT("打铁修炼 5/5 · 点击「领取成品」，将锻钢双手剑放入背包后完成修炼。");
            else if(Pending&&Job.bFinished&&Job.Recipe==BlacksmithApprenticeship::TargetRecipe&&!Job.bHammeredBlank&&Job.Hits==0)
                Guide=TEXT("打铁修炼 · 本炉没有敲到剑坯。请先处理成品，再开一炉并亲手落锤。");
            else if(Pending)Guide=Job.bFinished?TEXT("打铁修炼 · 请先处理上一炉的成品，再为锻钢双手剑开炉。"):
                TEXT("打铁修炼 · 工件尚未结算，请先完成结算。");
            else if(SelectedRecipe!=BlacksmithApprenticeship::TargetRecipe)
                Guide=TEXT("打铁修炼 3/5 · 展开配方列表，在「双手剑」中选择「锻钢双手剑」。");
            else if(!bCanStart)Guide=TEXT("打铁修炼 3/5 · 选择刚炼好的铁锭，备齐同种金属锭 ×3 和锻造合金坯 ×2。");
            else Guide=TEXT("打铁修炼 3/5 · 点击「开始锻造」进入小游戏。请至少亲手敲到一次剑坯。");
        }
        SetText(Coach,Guide);
        Coach->SetVisibility(Guide.IsEmpty()?ESlateVisibility::Collapsed:ESlateVisibility::HitTestInvisible);
    }
    Status->SetColorAndOpacity(bEntryError?ColdSteelUI::Danger:ColdSteelUI::TextSecondary);
    ColdSteelToolTip::Set(*ActionButton, FText::FromString(Message));
}
void UColdSteelForgingWidget::HandleAction()
{
    if(!bInputReady||!System||System->Active())return;
    Notice.Reset();bEntryError=false;
    if(!System->Job().Id.IsEmpty()){if(System->Job().bFinished)System->Claim(Notice);else System->Finish(Notice);}
    else
    {
        if(HUD&&HUD->StartWorldForging(SelectedRecipe,Notice,SelectedMetal)){Notice.Reset();bMaterialsDirty=true;Refresh();return;}
        if(Notice.IsEmpty())Notice=TEXT("锻造入口尚未就绪，请重新打开铸造面板");
        bEntryError=true;
    }
    bMaterialsDirty=true;SetKeyboardFocus();Refresh();
}
void UColdSteelForgingWidget::HandleClose(){if(HUD)HUD->CloseForging();}
void UColdSteelForgingWidget::HandleRulesToggle()
{
    bRulesExpanded=!bRulesExpanded;
    if(InstructionsCard)InstructionsCard->SetVisibility(bRulesExpanded?ESlateVisibility::HitTestInvisible:ESlateVisibility::Collapsed);
    if(RulesButtonLabel)RulesButtonLabel->SetText(FText::FromString(ColdSteelWorkbenchTheme::RulesButtonCaption(bRulesExpanded)));
}
void UColdSteelForgingWidget::HandleMetalChipClicked(int32 Index)
{
    if(!System)return;
    const auto& Metals=System->OptionsFor(SelectedRecipe);
    if(!bInputReady||System->Active()||!System->Job().Id.IsEmpty()||!Metals.IsValidIndex(Index))return;
    if(SelectedMetal==Metals[Index].Key())return;
    ColdSteelUIAudio::Play(this,ColdSteelUIAudio::ECue::Slot);
    if(bShowingQuantities)LastQuantityChoice=Metals[Index].Key();
    else LastOrdinaryMetal=Metals[Index].Key();
    Notice.Reset();bEntryError=false;bMaterialsDirty=true;Refresh();
}
void UColdSteelForgingWidget::RebuildMetalChips(const TArray<FColdSteelForgeMetal>& Choices,bool bQuantities)
{
    if(!MetalChipsBox||!Model)return;
    MetalChipsBox->ClearChildren();
    MetalChipsBox->SetColumnFill(0,1.f);
    MetalChips.Reset();
    MetalChipProxies.Reset();
    const float S=FMath::Max(0.1f,Scale);
    const int32 Count=Choices.Num();
    for(int32 I=0;I<Count;++I)
    {
        const auto& M=Choices[I];
        auto* Btn=WidgetTree->ConstructWidget<UButton>();
        ColdSteelWorkbenchTheme::DisableButtonFocus(Btn);
        auto* BoxSz=WidgetTree->ConstructWidget<USizeBox>();
        BoxSz->SetMinDesiredHeight(54.f/S);
        BoxSz->SetContent(Btn);
        auto* Row=WidgetTree->ConstructWidget<UHorizontalBox>();
        Btn->SetContent(Row);
        if(auto* BS=Cast<UButtonSlot>(Row->Slot)){BS->SetHorizontalAlignment(HAlign_Fill);BS->SetVerticalAlignment(VAlign_Center);BS->SetPadding(FMargin(14.f/S,8.f/S));}
        const FString RelIcon=ColdSteelInventory::Text(Model->CreateItem(M.Item.ToString()),TEXT("ue_icon"));
        UTexture2D* Tex=ColdSteelWorkbenchTheme::LoadIcon(this,RelIcon);
        UImage* IconImg=nullptr;
        USizeBox* IconSz=ColdSteelWorkbenchTheme::BuildNaturalIcon(WidgetTree,Tex,54.f,27.f,S,IconImg,true);
        if(!Tex)IconSz->SetVisibility(ESlateVisibility::Collapsed);
        if(auto* IS=Row->AddChildToHorizontalBox(IconSz)){IS->SetVerticalAlignment(VAlign_Center);IS->SetPadding(FMargin(0,0,14.f/S,0));}
        auto* Col=WidgetTree->ConstructWidget<UVerticalBox>();
        if(auto* CS=Row->AddChildToHorizontalBox(Col)){CS->SetSize(FSlateChildSize(ESlateSizeRule::Fill));CS->SetVerticalAlignment(VAlign_Center);CS->SetPadding(FMargin(0,0,12.f/S,0));}
        const FString ItemName=ColdSteelInventory::Text(Model->CreateItem(M.Item.ToString()),TEXT("name"));
        auto* NameLbl=Text(bQuantities?FString::Printf(TEXT("%s ×%lld"),*ItemName,M.Units):ItemName,14.f,false,true);
        auto* BonusLbl=Text(FString::Printf(TEXT("伤害保底 +%.0f%%"),M.Bonus*100),12.5f,true,true);
        Col->AddChildToVerticalBox(NameLbl);
        Col->AddChildToVerticalBox(BonusLbl)->SetPadding(FMargin(0,2.f/S,0,0));
        auto* StockLbl=Text(TEXT(""),13.f,true,false);StockLbl->SetJustification(ETextJustify::Right);
        if(auto* StS=Row->AddChildToHorizontalBox(StockLbl)){StS->SetVerticalAlignment(VAlign_Center);StS->SetHorizontalAlignment(HAlign_Right);}
        auto* Proxy=NewObject<UColdSteelForgeChipProxy>(this);Proxy->Panel=this;Proxy->Index=I;
        Btn->OnClicked.AddDynamic(Proxy,&UColdSteelForgeChipProxy::Clicked);
        MetalChipProxies.Add(Proxy);
        if(auto* GS=MetalChipsBox->AddChildToGrid(BoxSz,I,0))
        {
            GS->SetHorizontalAlignment(HAlign_Fill);GS->SetVerticalAlignment(VAlign_Fill);
            GS->SetPadding(FMargin(0.f,I==0?0.f:6.f/S,0.f,0.f));
        }
        MetalChips.Add({Btn,BoxSz,nullptr,IconSz,IconImg,NameLbl,BonusLbl,StockLbl});
    }
}
void UColdSteelForgingWidget::UpdateMetalChipStates(const TArray<FColdSteelForgeMetal>& Choices,bool bQuantities,bool bEnabled)
{
    if(!Model)return;
    const float S=FMath::Max(0.1f,Scale);
    for(int32 I=0;I<MetalChips.Num()&&I<Choices.Num();++I)
    {
        const auto& M=Choices[I];
        const auto& Chip=MetalChips[I];
        const bool bSel=(M.Key()==SelectedMetal);
        if(auto* B=Chip.Button.Get())
        {
            B->SetIsEnabled(bEnabled||bSel);
            ColdSteelWorkbenchTheme::StyleButton(B,S,bSel?ColdSteelWorkbenchTheme::EButtonKind::ChipSelected:ColdSteelWorkbenchTheme::EButtonKind::ChipIdle,ColdSteelWorkbenchTheme::AccentGold);
        }
        if(auto* N=Chip.Name.Get())N->SetColorAndOpacity(bSel?ColdSteelWorkbenchTheme::AccentGoldBright:ColdSteelUI::TextPrimary);
        if(auto* Bn=Chip.Bonus.Get())Bn->SetColorAndOpacity(M.Bonus>0.001?ColdSteelUI::ItemTooltipPositive:ColdSteelUI::TextTertiary);
        if(auto* St=Chip.Stock.Get())
        {
            const int64 Owned=Model->CountMaterial(M.Item.ToString());
            const FString StockStr=FString::Printf(TEXT("库存 %lld"),Owned);
            if(St->GetText().ToString()!=StockStr)St->SetText(FText::FromString(StockStr));
            St->SetColorAndOpacity(Owned>=(bQuantities?M.Units:int64(1))?ColdSteelUI::TextSecondary:ColdSteelUI::Danger);
        }
    }
}
void UColdSteelForgingWidget::HandleDiscard()
{
    if(!bInputReady||!System||System->Active())return;
    Notice.Reset();bEntryError=false;System->Discard(Notice);
    bMaterialsDirty=true;SetKeyboardFocus();Refresh();
}
void UColdSteelForgingWidget::HandleSmelting(){if(HUD&&!System->Active())HUD->OpenForgingSmelting();}
UWidget* UColdSteelForgingWidget::GenerateRecipeOption(FString Option)
{
    // ComboBoxString retains TakeWidget(), not a detached UMG subtree.
    // SObjectWidget keeps the text and its StrikeBrush alive for selected content and menu rows.
    auto* Widget=CreateWidget<UColdSteelGunRecipeOptionWidget>(this);
    if(!Widget)return nullptr;
    Widget->Configure(Option,ColdSteelUI::PixelScale(this));
    RecipeOptionWidgets.RemoveAll([](const auto& Entry){return !Entry.IsValid();});
    RecipeOptionWidgets.Add(Widget);
    return Widget;
}
void UColdSteelForgingWidget::HandleRecipeSelected(const FString& RecipeId)
{
    if(!System)return;
    const FName RequestedRecipe(*RecipeId);
    if(!bInputReady||System->Active()||!System->Job().Id.IsEmpty()||!VisiblePlans.Contains(RequestedRecipe)||!System->Find(RequestedRecipe))
    {
        RecipeChoice->SetSelectedOption(SelectedRecipe.ToString());return;
    }
    if(SelectedRecipe==RequestedRecipe)return;
    SelectedRecipe=RequestedRecipe;Notice.Reset();bEntryError=false;bMaterialsDirty=true;
    LoadMold();Refresh();SetKeyboardFocus();
}
void UColdSteelForgingWidget::HandleMetalSelected(FString Option,ESelectInfo::Type SelectionType)
{
    if(SelectionType==ESelectInfo::Direct||!System)return;
    const auto& Metals=System->OptionsFor(SelectedRecipe);const int32 Index=MetalChoice->GetSelectedIndex();
    if(!bInputReady||System->Active()||!System->Job().Id.IsEmpty()||!Metals.IsValidIndex(Index))
    {
        MetalChoice->SetSelectedIndex(Metals.IndexOfByPredicate([this](const auto& M){return M.Key()==SelectedMetal;}));return;
    }
    if(SelectedMetal==Metals[Index].Key())return;
    if(bShowingQuantities)LastQuantityChoice=Metals[Index].Key();
    else LastOrdinaryMetal=Metals[Index].Key();
    Notice.Reset();bEntryError=false;bMaterialsDirty=true;Refresh();SetKeyboardFocus();
}
FReply UColdSteelForgingWidget::NativeOnMouseButtonDown(const FGeometry&,const FPointerEvent&){return FReply::Handled();}
