#include "ColdSteelWoodworkingManagementWidget.h"
#include "../Items/EquipmentPlans.h"
#include "../Tasks/CarpenterApprenticeship.h"
#include "ColdSteelTextToolTip.h"
#include "../Development/DevelopmentTuningSubsystem.h"
#include "ColdSteelForgeBoard.h"
#include "../Building/WoodworkingQuality.h"
#include "ColdSteelGunRecipeOptionWidget.h"
#include "ColdSteelWoodworkingWidget.h"
#include "ColdSteelStatusModel.h"
#include "ColdSteelUIStyle.h"
#include "ColdSteelWorkbenchTheme.h"
#include "ColdSteelUIAudio.h"
#include "ColdSteelCraftingResultStyle.h"
#include "ColdSteelItemTooltipData.h"
#include "../Weapons/GunsmithSystem.h"
#include "GunsmithUIStyle.h"
#include "../Building/WoodworkingSystem.h"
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

namespace ColdSteelWoodManagementPresentation
{
void SetText(UTextBlock* Widget,const FString& Value)
{if(Widget&&Widget->GetText().ToString()!=Value)Widget->SetText(FText::FromString(Value));}
}
void UColdSteelWoodChipProxy::Clicked()
{
    if(auto* Owner=Panel.Get())Owner->HandleChipClicked(Index,bLeather);
}
void UColdSteelWoodworkingManagementWidget::Configure(UColdSteelWoodworkingWidget* Owner)
{OwnerWidget=Owner;SeenPlanRevision=INDEX_NONE;bMaterialsDirty=true;Refresh();}
bool UColdSteelWoodworkingManagementWidget::IsRecipeMenuOpen() const
{return (RecipeChoice&&RecipeChoice->IsOpen())||(CoreChoice&&CoreChoice->IsOpen())||(LeatherChoice&&LeatherChoice->IsOpen());}
const FColdSteelCraftingRecipe* UColdSteelWoodworkingManagementWidget::Recipe() const
{
    const auto* Pattern=System?System->Pattern():nullptr;
    auto* Craft=GetGameInstance()->GetSubsystem<UColdSteelCraftingSystem>();
    return Pattern&&Craft?Craft->Find(Pattern->CraftRecipe):nullptr;
}
void UColdSteelWoodworkingManagementWidget::CacheProductImages()
{
    // At most the two catalog products plus an older pending job. Import only during initialization.
    auto Cache=[this](const FColdSteelItem& Item)
    {
        const FString Path=ColdSteelInventory::Text(Item,TEXT("ue_icon"));
        if(!Path.IsEmpty()&&!ProductImages.Contains(Path))
            ProductImages.Add(Path,ColdSteelWorkbenchTheme::LoadIcon(this,Path));
    };
    auto* Craft=GetGameInstance()->GetSubsystem<UColdSteelCraftingSystem>();
    for(const auto& Pattern:System->Patterns())if(const auto* Entry=Craft->Find(Pattern.CraftRecipe))Cache(Model->CreateItem(Entry->Output));
    if(System->HasPendingJob())Cache(System->Job().Item);
}
UTextBlock* UColdSteelWoodworkingManagementWidget::Text(const FString& Caption,float Pixels,bool bNumeric,bool bMedium)
{
    auto* T=WidgetTree->ConstructWidget<UTextBlock>();T->SetText(FText::FromString(Caption));T->SetAutoWrapText(false);
    const float FontScale=Scale>0?Scale:1.f;
    T->SetFont(ColdSteelWorkbenchTheme::WorkbenchFont(Pixels,FontScale,bNumeric,bMedium));
    T->SetColorAndOpacity(ColdSteelUI::TextPrimary);Labels.Add({T,Pixels,bNumeric,bMedium});return T;
}
UButton* UColdSteelWoodworkingManagementWidget::Button(const FString& Caption,UTextBlock*& Label)
{
    auto* B=WidgetTree->ConstructWidget<UButton>();ColdSteelWorkbenchTheme::DisableButtonFocus(B);
    Label=Text(Caption,13.5f,false,true);Label->SetJustification(ETextJustify::Center);
    Label->SetAutoWrapText(false);Label->SetWrapTextAt(0);
    B->SetContent(Label);
    auto* LabelSlot=Cast<UButtonSlot>(Label->Slot);LabelSlot->SetHorizontalAlignment(HAlign_Fill);LabelSlot->SetVerticalAlignment(VAlign_Center);
    Buttons.Add(B);return B;
}
void UColdSteelWoodworkingManagementWidget::Space(UVerticalBoxSlot* RowSlot,FMargin RowPadding)
{RowSpacings.Add({RowSlot,RowPadding});}
UVerticalBox* UColdSteelWoodworkingManagementWidget::Card(UVerticalBox* Parent)
{
    auto* Border=WidgetTree->ConstructWidget<UBorder>();Cards.Add(Border);
    Space(Parent->AddChildToVerticalBox(Border),FMargin(0,0,0,8));
    auto* Column=WidgetTree->ConstructWidget<UVerticalBox>();Border->SetContent(Column);return Column;
}
void UColdSteelWoodworkingManagementWidget::AddMaterialCell(UWidget* Widget,int32 Row,int32 Column)
{
    auto* CellSlot=MaterialGrid->AddChildToGrid(Widget,Row,Column);
    CellSlot->SetHorizontalAlignment(Column==0?HAlign_Fill:HAlign_Right);
    CellSlot->SetVerticalAlignment(VAlign_Center);
    const float CellScale=Scale>0?Scale:1.f;
    CellSlot->SetPadding(FMargin(Column==0?0.f:12.f/CellScale,4.f/CellScale,0,4.f/CellScale));
    MaterialCellSlots.Add(CellSlot);
}
void UColdSteelWoodworkingManagementWidget::EnsureMaterialRows(int32 Count)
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
void UColdSteelWoodworkingManagementWidget::NativeOnInitialized()
{
    Super::NativeOnInitialized();SetIsFocusable(true);
    Model=GetGameInstance()->GetSubsystem<UColdSteelStatusModel>();System=GetGameInstance()->GetSubsystem<UWoodworkingSystem>();
    CacheProductImages();
    Shell=WidgetTree->ConstructWidget<UBorder>();Shell->SetHorizontalAlignment(HAlign_Fill);Shell->SetVerticalAlignment(VAlign_Fill);WidgetTree->RootWidget=Shell;
    auto* Layers=WidgetTree->ConstructWidget<UOverlay>();Shell->SetContent(Layers);
    Blur=WidgetTree->ConstructWidget<UBackgroundBlur>();auto* BlurSlot=Layers->AddChildToOverlay(Blur);BlurSlot->SetHorizontalAlignment(HAlign_Fill);BlurSlot->SetVerticalAlignment(VAlign_Fill);
    Blur->SetVisibility(ESlateVisibility::HitTestInvisible);
    auto* Tint=WidgetTree->ConstructWidget<UBorder>();TintSurface=Tint;Tint->SetBrush(ColdSteelWorkbenchTheme::ShellBrush(1.f));Tint->SetPadding(0);
    Tint->SetHorizontalAlignment(HAlign_Fill);Tint->SetVerticalAlignment(VAlign_Fill);
    auto* TintSlot=Layers->AddChildToOverlay(Tint);TintSlot->SetHorizontalAlignment(HAlign_Fill);TintSlot->SetVerticalAlignment(VAlign_Fill);
    Chrome=WidgetTree->ConstructWidget<UColdSteelWorkbenchChrome>();
    Chrome->Configure(ColdSteelWorkbenchTheme::AccentWood,1.f);
    auto* ChromeSlot=Layers->AddChildToOverlay(Chrome);ChromeSlot->SetHorizontalAlignment(HAlign_Fill);ChromeSlot->SetVerticalAlignment(VAlign_Fill);
    auto* Stack=WidgetTree->ConstructWidget<UVerticalBox>();Tint->SetContent(Stack);
    Header=WidgetTree->ConstructWidget<UBorder>();Header->SetBrush(ColdSteelWorkbenchTheme::HeaderBrush(1.f));Stack->AddChildToVerticalBox(Header);
    auto* Head=WidgetTree->ConstructWidget<UHorizontalBox>();Header->SetContent(Head);
    UBorder* OutBadgeBorder=nullptr;UTextBlock* OutBadgeGlyph=nullptr;
    BadgeSize=ColdSteelWorkbenchTheme::BuildCraftBadge(WidgetTree,TEXT("木"),ColdSteelWorkbenchTheme::AccentWood,ColdSteelWorkbenchTheme::AccentWoodBg,ColdSteelWorkbenchTheme::AccentWoodBright,1.f,OutBadgeBorder,OutBadgeGlyph);
    BadgeBorder=OutBadgeBorder;BadgeGlyph=OutBadgeGlyph;
    if(auto* BS=Head->AddChildToHorizontalBox(BadgeSize)){BS->SetVerticalAlignment(VAlign_Center);BS->SetPadding(FMargin(0,0,10,0));}
    auto* TitleStack=WidgetTree->ConstructWidget<UVerticalBox>();
    TitleStack->SetClipping(EWidgetClipping::ClipToBounds);
    auto* TitleSlot=Head->AddChildToHorizontalBox(TitleStack);TitleSlot->SetSize(FSlateChildSize(ESlateSizeRule::Fill));TitleSlot->SetVerticalAlignment(VAlign_Center);TitleSlot->SetPadding(FMargin(0,0,6,0));
    auto* Title=Text(TEXT("木工·工作台"),18,false,true);Title->SetTextOverflowPolicy(ETextOverflowPolicy::Ellipsis);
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
    auto* Coach=Text(TEXT(""),15,false,true);
    Coach->SetAutoWrapText(true);
    Coach->SetColorAndOpacity(ColdSteelUI::HUDGoldLight);
    Coach->SetVisibility(ESlateVisibility::Collapsed);
    LessonHint=Coach;
    Space(Content->AddChildToVerticalBox(Coach),FMargin(6,4,6,10));
    auto* RecipeCard=Card(Content);
    auto* RecipeCaption=Text(TEXT("木工配方"),12);RecipeCaption->SetColorAndOpacity(ColdSteelUI::TextTertiary);Space(RecipeCard->AddChildToVerticalBox(RecipeCaption),FMargin(0,0,0,4));
    RecipeTitle=Text(TEXT("请选择木工配方"),15,false,true);Space(RecipeCard->AddChildToVerticalBox(RecipeTitle),FMargin(0,0,0,8));
    RecipeChoice=WidgetTree->ConstructWidget<UComboBoxString>();
    PRAGMA_DISABLE_DEPRECATION_WARNINGS
    RecipeChoice->ForegroundColor=FSlateColor(ColdSteelUI::TextPrimary);
    PRAGMA_ENABLE_DEPRECATION_WARNINGS
    RecipeChoice->OnGenerateWidgetEvent.BindDynamic(this,&ThisClass::GenerateRecipeOption);
    auto* Craft=GetGameInstance()->GetSubsystem<UColdSteelCraftingSystem>();
    RecipeChoice->OnSelectionChanged.AddDynamic(this,&ThisClass::HandleRecipeSelected);
    ColdSteelToolTip::Set(*RecipeChoice, FText::FromString(TEXT("选择木工配方；当前工件需领取或废弃后才能更换。")));
    auto* ChoiceSize=WidgetTree->ConstructWidget<USizeBox>();ChoiceSize->SetContent(RecipeChoice);ButtonSizes.Add(ChoiceSize);
    Space(RecipeCard->AddChildToVerticalBox(ChoiceSize),FMargin(0,0,0,8));
    CoreCaption=Text(TEXT("木芯主材 · 选择主材决定品质保底"),12.5f,false,true);CoreCaption->SetColorAndOpacity(ColdSteelWorkbenchTheme::AccentWood);
    Space(RecipeCard->AddChildToVerticalBox(CoreCaption),FMargin(0,4,0,6));
    CoreChipsBox=WidgetTree->ConstructWidget<UGridPanel>();
    CoreChipsBox->SetColumnFill(0,1.f);
    Space(RecipeCard->AddChildToVerticalBox(CoreChipsBox),FMargin(0,0,0,6));
    LeatherChipsBox=WidgetTree->ConstructWidget<UGridPanel>();
    LeatherChipsBox->SetColumnFill(0,1.f);
    LeatherChipsBox->SetVisibility(ESlateVisibility::Collapsed);
    Space(RecipeCard->AddChildToVerticalBox(LeatherChipsBox),FMargin(0,0,0,6));
    CoreChoice=WidgetTree->ConstructWidget<UComboBoxString>();
    PRAGMA_DISABLE_DEPRECATION_WARNINGS
    CoreChoice->ForegroundColor=FSlateColor(ColdSteelUI::TextPrimary);
    PRAGMA_ENABLE_DEPRECATION_WARNINGS
    CoreChoice->OnGenerateWidgetEvent.BindDynamic(this,&ThisClass::GenerateRecipeOption);
    CoreChoice->OnSelectionChanged.AddDynamic(this,&ThisClass::HandleCoreSelected);
    auto* CoreSize=WidgetTree->ConstructWidget<USizeBox>();CoreSize->SetContent(CoreChoice);ButtonSizes.Add(CoreSize);
    CoreSize->SetVisibility(ESlateVisibility::Collapsed);
    RecipeCard->AddChildToVerticalBox(CoreSize);
    LeatherChoice=WidgetTree->ConstructWidget<UComboBoxString>();
    PRAGMA_DISABLE_DEPRECATION_WARNINGS
    LeatherChoice->ForegroundColor=FSlateColor(ColdSteelUI::TextPrimary);
    PRAGMA_ENABLE_DEPRECATION_WARNINGS
    LeatherChoice->OnGenerateWidgetEvent.BindDynamic(this,&ThisClass::GenerateRecipeOption);
    LeatherChoice->OnSelectionChanged.AddDynamic(this,&ThisClass::HandleLeatherSelected);
    ColdSteelToolTip::Set(*LeatherChoice,FText::FromString(TEXT("皮革任选 1 张。初级至特级分别增加 0、1、2、3 个百分点，与金属锭加成相加。")));
    LeatherSize=WidgetTree->ConstructWidget<USizeBox>();LeatherSize->SetContent(LeatherChoice);ButtonSizes.Add(LeatherSize);
    LeatherSize->SetVisibility(ESlateVisibility::Collapsed);
    RecipeCard->AddChildToVerticalBox(LeatherSize);
    CoreInfo=Text(TEXT(""),12);CoreInfo->SetAutoWrapText(true);CoreInfo->SetColorAndOpacity(ColdSteelUI::TextSecondary);
    Space(RecipeCard->AddChildToVerticalBox(CoreInfo),FMargin(0,0,0,8));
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
    for(const auto& Pattern:System->Patterns())if(const auto* Entry=Craft->Find(Pattern.CraftRecipe))MaterialRowCount=FMath::Max(MaterialRowCount,Entry->Inputs.Num());
    EnsureMaterialRows(MaterialRowCount);
    auto* StateCard=Card(Content);
    Stage=Text(TEXT("准备加工"),15,false,true);Space(StateCard->AddChildToVerticalBox(Stage),FMargin(0,0,0,8));
    Space(StateCard->AddChildToVerticalBox(ColdSteelWorkbenchTheme::BuildDivider(WidgetTree,1.f,Dividers,0.68f)),FMargin(0,0,0,8));
    auto* MetricsFrame=ColdSteelWorkbenchTheme::BuildInsetFrame(WidgetTree,1.f,InsetFrames,FMargin(10.f,8.f),0.62f,0.92f);
    Space(StateCard->AddChildToVerticalBox(MetricsFrame),FMargin(0,0,0,8));
    auto* MetricsCol=WidgetTree->ConstructWidget<UVerticalBox>();MetricsFrame->SetContent(MetricsCol);
    Stats=Text(TEXT(""),16,true);Space(MetricsCol->AddChildToVerticalBox(Stats),FMargin(0,0,0,4));
    ResultMetrics=WidgetTree->ConstructWidget<UWrapBox>();Space(MetricsCol->AddChildToVerticalBox(ResultMetrics),FMargin(0,0,0,4));
    ScoreValue=Text(TEXT(""),16,true);ClearanceValue=Text(TEXT(""),16,true);DamageValue=Text(TEXT(""),16,true);
    for(UTextBlock* Value:{ClearanceValue.Get(),DamageValue.Get(),ScoreValue.Get()})ResultMetrics->AddChildToWrapBox(Value);
    StatLegend=Text(TEXT("切割时限   /   废料清除   /   主体损伤"),12);StatLegend->SetColorAndOpacity(ColdSteelUI::TextTertiary);MetricsCol->AddChildToVerticalBox(StatLegend);
    BonusMetrics=WidgetTree->ConstructWidget<UWrapBox>();MetricsCol->AddChildToVerticalBox(BonusMetrics);
    QualityBonusValue=Text(TEXT(""),14,false,true);MaterialBonusValue=Text(TEXT(""),12);ProcessingBonusValue=Text(TEXT(""),12);
    for(auto* Value:{QualityBonusValue.Get(),MaterialBonusValue.Get(),ProcessingBonusValue.Get()})BonusMetrics->AddChildToWrapBox(Value);
    RefundPreview=Text(TEXT(""),12);RefundPreview->SetAutoWrapText(true);RefundPreview->SetColorAndOpacity(ColdSteelUI::TextSecondary);Space(StateCard->AddChildToVerticalBox(RefundPreview),FMargin(0,0,0,0));
    Timer=WidgetTree->ConstructWidget<UProgressBar>();Timer->SetFillColorAndOpacity(ColdSteelWorkbenchTheme::AccentWood);
    TimerSize=WidgetTree->ConstructWidget<USizeBox>();TimerSize->SetContent(Timer);Space(StateCard->AddChildToVerticalBox(TimerSize),FMargin(0,8,0,0));
    MasteryBar=WidgetTree->ConstructWidget<UColdSteelWorkbenchStatBar>();
    MasteryBarSize=WidgetTree->ConstructWidget<USizeBox>();MasteryBarSize->SetContent(MasteryBar);
    Space(StateCard->AddChildToVerticalBox(MasteryBarSize),FMargin(0,6,0,0));
    auto* PreviewCaption=Text(TEXT("成品预览 · 完整装备"),14,false,true);Space(Content->AddChildToVerticalBox(PreviewCaption),FMargin(0,4,0,8));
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
    PreviewStage=Text(TEXT("配方基础参数 · 装备原始属性"),12);PreviewStage->SetColorAndOpacity(ColdSteelUI::TextSecondary);
    Space(ParameterContent->AddChildToVerticalBox(PreviewStage),FMargin(0,0,0,8));
    Space(ParameterContent->AddChildToVerticalBox(ColdSteelWorkbenchTheme::BuildDivider(WidgetTree,1.f,Dividers,0.65f)),FMargin(0,0,0,8));
    PreviewParameterGrid=WidgetTree->ConstructWidget<UGridPanel>();PreviewParameterGrid->SetColumnFill(0,1.f);
    ParameterContent->AddChildToVerticalBox(PreviewParameterGrid);
    PreviewScope=Text(TEXT(""),12);PreviewScope->SetAutoWrapText(true);PreviewScope->SetColorAndOpacity(ColdSteelUI::TextTertiary);
    Space(ParameterContent->AddChildToVerticalBox(PreviewScope),FMargin(0,12,0,0));
    auto* Instructions=Card(Content);
    InstructionsCard=Cards.Last().Get();
    if(InstructionsCard)InstructionsCard->SetVisibility(ESlateVisibility::Collapsed);
    Space(Instructions->AddChildToVerticalBox(Text(TEXT("操作说明与线锯规则"),16,false,true)),FMargin(0,0,0,8));
    auto* Help=Text(TEXT("浅色轮廓是保留主体，轮廓外的木料是废料。按空格切换调整与切割，鼠标左键拖动木板进料。"),14);Help->SetAutoWrapText(true);Space(Instructions->AddChildToVerticalBox(Help),FMargin(0,0,0,8));
    RulesText=Text(TEXT(""),12);RulesText->SetAutoWrapText(true);RulesText->SetColorAndOpacity(ColdSteelUI::TextSecondary);Space(Instructions->AddChildToVerticalBox(RulesText),FMargin(0,0,0,8));
    auto* Exit=Text(TEXT("开始时扣除材料。中途返回按当前切割结果结算；达标后可领取成品，未达标工件可废弃。废弃返还一半材料至背包，每种材料的零头向下取整。"),12);Exit->SetAutoWrapText(true);Exit->SetColorAndOpacity(ColdSteelUI::TextTertiary);Instructions->AddChildToVerticalBox(Exit);
    Footer=WidgetTree->ConstructWidget<UBorder>();Footer->SetBrush(ColdSteelWorkbenchTheme::FooterBrush(1.f));Stack->AddChildToVerticalBox(Footer);
    auto* Foot=WidgetTree->ConstructWidget<UVerticalBox>();Footer->SetContent(Foot);
    Status=Text(TEXT(""),14);Status->SetAutoWrapText(true);Status->SetColorAndOpacity(ColdSteelUI::TextSecondary);Space(Foot->AddChildToVerticalBox(Status),FMargin(0,0,0,8));
    auto* Actions=WidgetTree->ConstructWidget<UHorizontalBox>();Foot->AddChildToVerticalBox(Actions);
    UTextBlock* NewActionLabel=nullptr;ActionButton=Button(TEXT("开始加工"),NewActionLabel);ActionLabel=NewActionLabel;ActionButton->OnClicked.AddDynamic(this,&ThisClass::HandleAction);
    auto* ActionSize=WidgetTree->ConstructWidget<USizeBox>();ActionSize->SetContent(ActionButton);ButtonSizes.Add(ActionSize);Actions->AddChildToHorizontalBox(ActionSize)->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
    UTextBlock* NewDiscardLabel=nullptr;DiscardButton=Button(TEXT("废弃成品"),NewDiscardLabel);DiscardLabel=NewDiscardLabel;DiscardButton->OnClicked.AddDynamic(this,&ThisClass::HandleDiscard);
    ColdSteelToolTip::Set(*DiscardButton, FText::FromString(TEXT("取消工件或废弃成品；实际返还见本轮材料说明。免材料制作不返料；背包空间不足时保留工件。")));
    auto* DiscardSize=WidgetTree->ConstructWidget<USizeBox>();DiscardSize->SetContent(DiscardButton);ButtonSizes.Add(DiscardSize);DiscardActionSlot=Actions->AddChildToHorizontalBox(DiscardSize);DiscardActionSlot->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
    UpdateScale();Refresh();
}
void UColdSteelWoodworkingManagementWidget::NativeConstruct()
{
    Super::NativeConstruct();bMaterialsDirty=true;if(Model&&!ChangedHandle.IsValid())ChangedHandle=Model->OnChanged.AddWeakLambda(this,[this]{bMaterialsDirty=true;});
}
void UColdSteelWoodworkingManagementWidget::NativeDestruct()
{
    if(Model&&ChangedHandle.IsValid()){Model->OnChanged.Remove(ChangedHandle);ChangedHandle.Reset();}
    Super::NativeDestruct();
}
void UColdSteelWoodworkingManagementWidget::RefreshProductPreview()
{
    using ColdSteelWoodManagementPresentation::SetText;
    const auto* Recipe=this->Recipe();
    const auto& Job=System->Job();
    const bool HasJob=!Job.Id.IsEmpty();
    FColdSteelItem Item=HasJob?Job.Item:Recipe?Model->CreateItem(Recipe->Output):FColdSteelItem{};
    // Older unclaimed jobs use the same saved score that Claim applies on authority.
    if(HasJob&&Job.bFinished&&Job.bPassed)ColdSteelWoodQuality::Apply(Item,Job);
    else if(!HasJob||Job.QualityVersion>=ColdSteelWoodQuality::Version)
        ColdSteelWoodQuality::Apply(Item,0,System->MaterialBonus(),System->Core(),ColdSteelWoodQuality::Version,System->Leather());
    Board->Configure(nullptr,ProductImages.FindRef(ColdSteelInventory::Text(Item,TEXT("ue_icon"))));
    const auto Data=Item.Data.IsEmpty()?FColdSteelTooltipContent{}:
        BuildColdSteelItemTooltip(Item,Model,GetGameInstance()->GetSubsystem<UGunsmithSystem>());
    SetText(PreviewName,Data.Name.IsEmpty()?TEXT("暂无成品参数"):Data.Name);
    SetText(PreviewStage,HasJob&&Job.bFinished&&Job.bPassed?TEXT("成品实际参数 · 已计入木工品质修正"):
        HasJob&&Job.QualityVersion<ColdSteelWoodQuality::Version?TEXT("旧工件基础参数 · 保留原工艺规则"):TEXT("保底参数 · 已计入材质，加工完成后提升"));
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
void UColdSteelWoodworkingManagementWidget::UpdateScale()
{
    const float NewScale=ColdSteelUI::PixelScale(this);if(FMath::IsNearlyEqual(Scale,NewScale,.001f))return;Scale=FMath::Max(.1f,NewScale);
    for(const auto& L:Labels)if(auto* T=L.Widget.Get())T->SetFont(ColdSteelWorkbenchTheme::WorkbenchFont(L.Pixels,Scale,L.Numeric,L.Medium));
    RecipeOptionWidgets.RemoveAll([](const auto& Entry){return !Entry.IsValid();});
    for(const auto& Option:RecipeOptionWidgets)if(auto* Widget=Option.Get())Widget->SetPixelScale(Scale);
    for(const auto& W:Buttons)if(auto* B=W.Get()){ColdSteelWorkbenchTheme::StyleButton(B,Scale,ColdSteelWorkbenchTheme::EButtonKind::Secondary,ColdSteelWorkbenchTheme::AccentWood);if(auto* ButtonSlot=Cast<UButtonSlot>(B->GetContent()->Slot))ButtonSlot->SetPadding(FMargin(10/Scale,4/Scale));}
    ColdSteelWorkbenchTheme::StyleButton(ActionButton,Scale,ColdSteelWorkbenchTheme::EButtonKind::PrimaryAccent,ColdSteelWorkbenchTheme::AccentWood);
    ColdSteelWorkbenchTheme::SyncPrimaryButtonInk(ActionButton,ActionLabel);
    ColdSteelWorkbenchTheme::StyleButton(CloseButton,Scale,ColdSteelWorkbenchTheme::EButtonKind::CloseEsc,ColdSteelWorkbenchTheme::AccentWood);
    ColdSteelWorkbenchTheme::StyleButton(RulesButton,Scale,ColdSteelWorkbenchTheme::EButtonKind::RulesPill,ColdSteelWorkbenchTheme::AccentWood);
    if(CloseButton)if(auto* CS=Cast<UButtonSlot>(CloseButton->GetContent()->Slot))CS->SetPadding(FMargin(6/Scale,4/Scale));
    if(RulesButton)if(auto* RS=Cast<UButtonSlot>(RulesButton->GetContent()->Slot))RS->SetPadding(FMargin(6/Scale,4/Scale));
    for(const auto& W:ButtonSizes)if(auto* S=W.Get())S->SetHeightOverride(ColdSteelUI::ActionHeight/Scale);
    if(CloseSize){CloseSize->SetWidthOverride(78.f/Scale);CloseSize->SetHeightOverride(32.f/Scale);}
    if(RulesSize){RulesSize->SetWidthOverride(64.f/Scale);RulesSize->SetHeightOverride(32.f/Scale);}
    ColdSteelWorkbenchTheme::UpdateCraftBadge(BadgeSize,BadgeBorder,BadgeGlyph,ColdSteelWorkbenchTheme::AccentWood,ColdSteelWorkbenchTheme::AccentWoodBg,ColdSteelWorkbenchTheme::AccentWoodBright,Scale);
    bLastInTownSupply=ColdSteelWorkbenchTheme::IsInTownSupply(this);
    bSupplyInit=true;
    if(SupplyPill&&SupplyPillLabel)ColdSteelWorkbenchTheme::UpdateSupplyPill(SupplyPill,SupplyPillLabel,bLastInTownSupply,Scale);
    if(auto* SourceLbl=MaterialSource.Get();SourceLbl&&SourceLbl->GetText().ToString().StartsWith(TEXT("材料来源")))
        SourceLbl->SetText(FText::FromString(ColdSteelWorkbenchTheme::MaterialSourceCaption(bLastInTownSupply)));
    auto ScaleChipGrid=[this](UGridPanel* Grid)
    {
        if(!Grid)return;
        for(UWidget* Child:Grid->GetAllChildren())
        {
            if(auto* GS=Cast<UGridSlot>(Child->Slot))
            {
                GS->SetPadding(FMargin(0.f,GS->GetRow()==0?0.f:6.f/Scale,0.f,0.f));
            }
        }
    };
    ScaleChipGrid(CoreChipsBox);
    ScaleChipGrid(LeatherChipsBox);
    for(const auto& Chip:CoreChips)
    {
        if(auto* S=Chip.BoxSize.Get()){S->ClearMinDesiredWidth();S->SetMinDesiredHeight(54.f/Scale);}
        if(auto* IS=Chip.IconSize.Get())
        {
            const UTexture2D* Tex=Chip.Icon.IsValid()?Cast<UTexture2D>(Chip.Icon->GetBrush().GetResourceObject()):nullptr;
            ColdSteelWorkbenchTheme::ResizeNaturalIcon(IS,Tex,54.f,27.f,Scale,true);
        }
    }
    for(const auto& Chip:LeatherChips)
    {
        if(auto* S=Chip.BoxSize.Get()){S->ClearMinDesiredWidth();S->SetMinDesiredHeight(54.f/Scale);}
        if(auto* IS=Chip.IconSize.Get())
        {
            const UTexture2D* Tex=Chip.Icon.IsValid()?Cast<UTexture2D>(Chip.Icon->GetBrush().GetResourceObject()):nullptr;
            ColdSteelWorkbenchTheme::ResizeNaturalIcon(IS,Tex,36.f,36.f,Scale,true);
        }
    }
    if(MasteryBarSize)MasteryBarSize->SetHeightOverride(10.f/Scale);
    DiscardActionSlot->SetPadding(FMargin(ColdSteelUI::ActionGap/Scale,0,0,0));
    ResultMetrics->SetInnerSlotPadding(FVector2D(12/Scale,4/Scale));
    BonusMetrics->SetInnerSlotPadding(FVector2D(12/Scale,4/Scale));
    auto ComboStyle=RecipeChoice->GetWidgetStyle();auto ComboButton=ComboStyle.ComboButtonStyle;
    ComboButton.SetButtonStyle(ColdSteelWorkbenchTheme::MakeButtonStyle(Scale,ColdSteelWorkbenchTheme::EButtonKind::Neutral,ColdSteelWorkbenchTheme::AccentWood));
    ComboButton.SetMenuBorderBrush(ColdSteelWorkbenchTheme::CardBrush(Scale));
    ComboButton.SetDownArrowImage(ColdSteelWorkbenchTheme::DownArrowBrush(Scale));
    ComboButton.SetDownArrowPadding(FMargin(4/Scale,0,0,0));ComboButton.SetShadowOffset(FVector2D::ZeroVector);
    ComboStyle.SetComboButtonStyle(ComboButton);RecipeChoice->SetWidgetStyle(ComboStyle);
    RecipeChoice->SetContentPadding(FMargin(22/Scale,4/Scale,10/Scale,4/Scale));
    RecipeChoice->SetMaxListHeight(240/Scale);
    auto ItemStyle=RecipeChoice->GetItemStyle();
    ItemStyle.SetEvenRowBackgroundBrush(ColdSteelWorkbenchTheme::InsetBrush(Scale));
    ItemStyle.SetOddRowBackgroundBrush(ItemStyle.EvenRowBackgroundBrush);
    ItemStyle.SetEvenRowBackgroundHoveredBrush(ColdSteelWorkbenchTheme::CardBrush(Scale,true,ColdSteelWorkbenchTheme::AccentWood));
    ItemStyle.SetOddRowBackgroundHoveredBrush(ItemStyle.EvenRowBackgroundHoveredBrush);
    ItemStyle.SetActiveBrush(ColdSteelWorkbenchTheme::CardBrush(Scale,true,ColdSteelWorkbenchTheme::AccentWood));
    ItemStyle.SetInactiveBrush(ItemStyle.ActiveBrush);RecipeChoice->SetItemStyle(ItemStyle);
    CoreChoice->SetWidgetStyle(ComboStyle);CoreChoice->SetItemStyle(ItemStyle);
    CoreChoice->SetContentPadding(FMargin(22/Scale,4/Scale,10/Scale,4/Scale));CoreChoice->SetMaxListHeight(240/Scale);
    LeatherChoice->SetWidgetStyle(ComboStyle);LeatherChoice->SetItemStyle(ItemStyle);
    LeatherChoice->SetContentPadding(FMargin(22/Scale,4/Scale,10/Scale,4/Scale));LeatherChoice->SetMaxListHeight(240/Scale);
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
    if(Chrome)Chrome->Configure(ColdSteelWorkbenchTheme::AccentWood,Scale,12.f);
    ColdSteelWorkbenchTheme::DisableRedundantBlur(Blur);
    Header->SetBrush(ColdSteelWorkbenchTheme::HeaderBrush(Scale));Header->SetPadding(FMargin(16/Scale,12/Scale));
    Body->SetPadding(FMargin(14/Scale,12/Scale));
    Footer->SetBrush(ColdSteelWorkbenchTheme::FooterBrush(Scale));Footer->SetPadding(FMargin(16/Scale,12/Scale));
    bMaterialsDirty=true;
}
void UColdSteelWoodworkingManagementWidget::NativeTick(const FGeometry& Geometry,float DeltaTime)
{
    Super::NativeTick(Geometry,DeltaTime);UpdateScale();
    const float Height=FMath::Clamp(float(Geometry.GetLocalSize().Y)*Scale-520.f,200.f,420.f)/Scale;
    if(!FMath::IsNearlyEqual(Height,BoardHeight,.5f)){BoardHeight=Height;BoardSize->SetHeightOverride(Height);}
    RefreshClock+=DeltaTime;
    if(RefreshClock>=.05f){RefreshClock=0;Refresh();}
}
void UColdSteelWoodworkingManagementWidget::Refresh()
{
    using ColdSteelWoodManagementPresentation::SetText;
    auto* Owner=OwnerWidget.Get();if(!System||!Model||!ActionButton)return;
    const int32 PlanRevision=EquipmentPlans::PickerRevision(Model);
    if(SeenPlanRevision!=PlanRevision)
    {
        SeenPlanRevision=PlanRevision;
        VisiblePlans.Reset();
        RecipeChoice->ClearOptions();
        auto* PlanCraft=GetGameInstance()->GetSubsystem<UColdSteelCraftingSystem>();
        for(const auto& Choice:System->Patterns())
        {
            if(!EquipmentPlans::Knows(Model,Choice.CraftRecipe))continue;
            const auto* Entry=PlanCraft->Find(Choice.CraftRecipe);
            VisiblePlans.Add(Choice.Id);
            RecipeChoice->AddOption(Entry?ColdSteelInventory::Text(Model->CreateItem(Entry->Output),TEXT("name")):Choice.Name);
        }
        bMaterialsDirty=true;
    }
    const auto& Job=System->Job();const bool Pending=System->HasPendingJob();
    const bool Free=Pending?Job.bMaterialsWaived:UDevelopmentTuningSubsystem::IsFreeCrafting(Model);
    const auto* Pattern=System->Pattern();const auto* Recipe=this->Recipe();
    const FName PatternId=Pattern?Pattern->Id:NAME_None;
    const bool Preparing=Owner&&Owner->IsPreparingProject(),Busy=System->TransactionPending(),InputReady=Owner&&Owner->ManagementInputReady();
    const bool NeedsSettlement=Pending&&!Job.bFinished&&(System->State()==EWoodworkingPhase::Complete||System->State()==EWoodworkingPhase::Failed);
    const FName LeatherId=System->Leather();
    if(ObservedLeather!=LeatherId){ObservedLeather=LeatherId;bMaterialsDirty=true;}
    if(ObservedCore!=System->Core()||ObservedPattern!=PatternId||ObservedJobId!=Job.Id||bObservedFinished!=Job.bFinished||bObservedBusy!=Busy||bObservedFree!=Free||ObservedPhase!=uint8(System->State()))
    {ObservedCore=System->Core();ObservedPattern=PatternId;ObservedJobId=Job.Id;bObservedFinished=Job.bFinished;bObservedBusy=Busy;bObservedFree=Free;ObservedPhase=uint8(System->State());bMaterialsDirty=true;}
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
    if(bMaterialsDirty)
    {
        RefreshProductPreview();
        const bool Metal=System->UsesMetal();
        const bool Paired=System->UsesLeather();
        if(!CoreChoice->GetOptionCount()||bShowingMetals!=Metal||bShowingLeather!=Paired)
        {
            bShowingMetals=Metal;bShowingLeather=Paired;
            LeatherChoice->ClearOptions();
            if(Paired)for(const auto& L:System->Leathers())
                LeatherChoice->AddOption(FString::Printf(TEXT("%s ×1 · 皮革 %+.0f%%"),*L.Name,L.Bonus*100));
            CoreChoice->ClearOptions();
            for(const auto& Choice:System->Cores())
                CoreChoice->AddOption(Paired?FString::Printf(TEXT("%s ×4 · 金属 %+.1f%%"),*Choice.Name,Choice.Bonus*100):
                    FString::Printf(TEXT("%s · 保底 %+.0f%%"),*Choice.Name,Choice.Bonus*100));
            RebuildMaterialChips(Metal,Paired);
            SetText(CoreCaption,Paired?TEXT("金属锭与皮革 · 组合决定防御保底"):Metal?TEXT("金属主材 · 选择主材决定品质保底"):TEXT("木芯主材 · 选择主材决定品质保底"));
            ColdSteelToolTip::Set(*CoreChoice,FText::FromString(Paired?
                TEXT("4 块金属锭须选同一种。金属最多提供 7%，皮革最多提供 3%，开工后锁定选材。"):Metal?
                TEXT("金属锭须选同一种。所选金属决定材质保底，无需木芯。开工后锁定材质。"):
                TEXT("每件投入木芯 ×1。原木芯可用 2 木材在普通工作台制作，其他木芯来自探索物资。开工后锁定材质。")));
        }
        if(Paired)
        {
            const int32 LeatherIndex=System->Leathers().IndexOfByPredicate([LeatherId](const auto& L){return L.Id==LeatherId;});
            if(LeatherChoice->GetSelectedIndex()!=LeatherIndex)LeatherChoice->SetSelectedIndex(LeatherIndex);
        }
        const int32 CoreIndex=System->Cores().IndexOfByPredicate([this](const auto& C){return C.Id==System->Core();});
        if(CoreChoice->GetSelectedIndex()!=CoreIndex)CoreChoice->SetSelectedIndex(CoreIndex);
        SetText(CoreInfo,Paired?
            FString::Printf(TEXT("合计保底 %+.1f%% · 加工最高 +15%% · 双防最高 %+.1f%%"),System->MaterialBonus()*100,(System->MaterialBonus()+.15)*100):
            Pending&&Job.QualityVersion<ColdSteelWoodQuality::Version?TEXT("旧工件 · 保留原工艺规则，无需补投木芯"):
            FString::Printf(TEXT("%s保底 %+.0f%% · 加工最高 +15%% · 成品最高 %+.0f%%"),Metal?TEXT("金属锭"):TEXT("木芯"),System->MaterialBonus()*100,(System->MaterialBonus()+.15)*100));
        const int32 Index=VisiblePlans.IndexOfByKey(PatternId);
        if(RecipeChoice->GetSelectedIndex()!=Index)RecipeChoice->SetSelectedIndex(Index);
        const FString ProductName=ColdSteelInventory::Text(Pending?Job.Item:Recipe?Model->CreateItem(Recipe->Output):FColdSteelItem{},TEXT("name"));
        SetText(RecipeTitle,Pending?Job.Name:Recipe?FString::Printf(TEXT("%d / %d · %s"),Index+1,VisiblePlans.Num(),*ProductName):TEXT("请选择木工配方"));
        TArray<FColdSteelCraftingInput> DisplayInputs;
        if(Pending)
        {
            auto Paid=Job.PaidMaterials;
            if(Recipe)for(const auto& Input:Recipe->Inputs)if(const auto* Count=Paid.Find(Input.Item))
            {DisplayInputs.Add({Input.Item,*Count});Paid.Remove(Input.Item);}
            TArray<FString> Definitions;Paid.GetKeys(Definitions);Definitions.Sort();
            for(const auto& Definition:Definitions)DisplayInputs.Add({Definition,Paid.FindRef(Definition)});
        }
        else System->InputsFor(DisplayInputs);
        SetText(Materials,Free?TEXT("免材料制作"):Pending?TEXT("本轮已投入材料"):TEXT("所需材料"));
        SetText(MaterialSource.Get(),Free?TEXT("本轮不扣材料 · 免费工件废弃不返料"):Pending?TEXT("本轮材料已扣除"):Recipe?ColdSteelWorkbenchTheme::MaterialSourceCaption(bLastInTownSupply):FString(TEXT("暂无可用配方")));
        SetText(MaterialQuantityHeader.Get(),Pending?TEXT("已投入数量"):Free?TEXT("库存 / 本次消耗"):TEXT("库存 / 需要"));
        EnsureMaterialRows(DisplayInputs.Num());
        for(int32 MaterialIndex=0;MaterialIndex<MaterialRows.Num();++MaterialIndex)
        {
            const auto& Row=MaterialRows[MaterialIndex];const bool Visible=DisplayInputs.IsValidIndex(MaterialIndex);
            const auto RowVisibility=Visible?ESlateVisibility::HitTestInvisible:ESlateVisibility::Collapsed;
            Row.Name->SetVisibility(RowVisibility);Row.Amount->SetVisibility(RowVisibility);Row.State->SetVisibility(RowVisibility);
            if(!Visible)continue;
            const auto& Input=DisplayInputs[MaterialIndex];const int64 Owned=Pending?Input.Count:Model->CountMaterial(Input.Item);
            SetText(Row.Name.Get(),ColdSteelInventory::Text(Model->CreateItem(Input.Item),TEXT("name")));
            SetText(Row.Owned.Get(),FString::Printf(TEXT("%lld"),Owned));
            SetText(Row.Required.Get(),FString::Printf(TEXT("%lld"),Free?int64(0):Input.Count));
            Row.Separator->SetVisibility(Pending?ESlateVisibility::Collapsed:ESlateVisibility::HitTestInvisible);
            Row.Required->SetVisibility(Pending?ESlateVisibility::Collapsed:ESlateVisibility::HitTestInvisible);
            const bool Enough=Free||Owned>=Input.Count;
            const FLinearColor Color=Pending?ColdSteelUI::TextPrimary:Enough?ColdSteelUI::Success:ColdSteelUI::Danger;
            Row.Owned->SetColorAndOpacity(Color);
            SetText(Row.State.Get(),Free?TEXT("免消耗"):Pending?TEXT("已投入"):Enough?TEXT("充足"):FString::Printf(TEXT("缺 %lld"),Input.Count-Owned));
            Row.State->SetColorAndOpacity(Pending?ColdSteelUI::TextSecondary:Color);
        }
        bCanStart=System->CanStart(false,StartReason);
        TArray<FColdSteelCraftingInput> Refund;FString Reason;bCanDiscard=System->GetDiscardRefund(Refund,Reason);
        if(bCanDiscard)
        {
            TArray<FString> Returned;
            for(const auto& Input:Refund)Returned.Add(FString::Printf(TEXT("%s × %lld"),*ColdSteelInventory::Text(Model->CreateItem(Input.Item),TEXT("name")),Input.Count));
            Reason=Job.bMaterialsWaived?TEXT("本轮免材料制作 · 废弃不返料"):Returned.IsEmpty()?TEXT("废弃返还：无（各项材料折半不足 1 个）"):TEXT("废弃返还至背包：")+FString::Join(Returned,TEXT("、"));
        }
        SetText(RefundPreview,Pending?((Job.bFinished&&Job.bPassed)||Job.Result.IsEmpty()?Reason:Job.Result+TEXT("\n")+Reason):TEXT(""));
        SetText(RulesText,Pattern?Pattern->Instructions+FString::Printf(TEXT("\nQ / E 每次 1° · Shift + Q / E 每次 0.25° · Ctrl + Z 撤销，最多 %d 次\n调整时暂停计时，关键连接必须完整；达到清除目标且损伤不超限才能领取成品。\n材质保底 0～10%%，加工 0～15%%，合计最高 +25%%。旧工件保留原规则。弓修正物理伤害，法杖修正本件魔法攻击，盾牌修正物理与魔法防御。\nEsc 或“暂停并返回”保留进度；“结束并返回”按当前进度结算。"),System->Settings().UndoLimit):TEXT("暂无加工说明"));
        bMaterialsDirty=false;
    }
    RefundPreview->SetVisibility(Pending?ESlateVisibility::HitTestInvisible:ESlateVisibility::Collapsed);
    const bool Finished=Pending&&Job.bFinished;
    const FLinearColor QualityColor=ColdSteelCraftingResultStyle::ScoreColor(Job.Quality);
    SetText(Stage,Preparing?TEXT("准备台面与工件"):NeedsSettlement?TEXT("加工已结束 · 等待保存结果"):Pending?(Job.bFinished?(Job.bPassed?TEXT("交付成品 · 已达标"):TEXT("加工结束 · 未达标")):TEXT("加工已暂停 · 进度保留")):TEXT("选择工件 · 准备加工"));
    Stage->SetColorAndOpacity(Finished?(Job.bPassed?QualityColor:ColdSteelUI::Danger):ColdSteelUI::TextPrimary);
    Stats->SetVisibility(Pending?ESlateVisibility::Collapsed:ESlateVisibility::HitTestInvisible);
    StatLegend->SetVisibility(Pending?ESlateVisibility::Collapsed:ESlateVisibility::HitTestInvisible);
    ResultMetrics->SetVisibility(Pending?ESlateVisibility::HitTestInvisible:ESlateVisibility::Collapsed);
    SetText(Stats,Pattern?FString::Printf(TEXT("%.0f 秒   ·   ≥%.1f%%   ·   ≤%.1f%%"),Pattern->Seconds,Pattern->RequiredClearance*100,Pattern->MaximumDamage*100):TEXT("—"));
    Stats->SetColorAndOpacity(ColdSteelUI::TextSecondary);
    if(Pending)
    {
        SetText(ScoreValue,Finished?FString::Printf(TEXT("%.0f 分"),Job.Quality):TEXT("待完成"));
        ScoreValue->SetColorAndOpacity(Finished?QualityColor:ColdSteelUI::TextTertiary);
        SetText(ClearanceValue,FString::Printf(TEXT("清除 %.1f%%"),Job.Clearance*100));ClearanceValue->SetColorAndOpacity(ColdSteelUI::TextPrimary);
        const int32 DamageTenths=FMath::RoundToInt(FMath::Clamp(1-Job.Integrity,0.,1.)*1000.);
        SetText(DamageValue,FString::Printf(TEXT("损伤 %.1f%%"),DamageTenths/10.));
        DamageValue->SetColorAndOpacity(DamageTenths>0?ColdSteelUI::Danger:ColdSteelUI::TextTertiary);
    }
    const bool ShowBonus=!Finished||Job.bPassed;
    const bool Legacy=Pending&&Job.QualityVersion<ColdSteelWoodQuality::Version;
    QualityBonusValue->SetVisibility(ESlateVisibility::HitTestInvisible);
    MaterialBonusValue->SetVisibility(ShowBonus&&!Legacy?ESlateVisibility::HitTestInvisible:ESlateVisibility::Collapsed);
    ProcessingBonusValue->SetVisibility(ShowBonus?ESlateVisibility::HitTestInvisible:ESlateVisibility::Collapsed);
    ColdSteelCraftingResultStyle::SetBonus(MaterialBonusValue,TEXT("材质"),System->MaterialBonus());
    ColdSteelCraftingResultStyle::SetBonus(ProcessingBonusValue,Legacy?TEXT("旧版工艺"):TEXT("加工"),System->ProcessingBonus());
    const auto PreviewItem=Pending?Job.Item:Recipe?Model->CreateItem(Recipe->Output):FColdSteelItem{};
    ColdSteelCraftingResultStyle::SetBonus(QualityBonusValue,*ColdSteelWoodQuality::StatLabel(PreviewItem),System->MaterialBonus()+System->ProcessingBonus());
    if(Finished)
    {
        if(!Job.bPassed)
        {SetText(QualityBonusValue,TEXT("未达标 · 无可领取成品"));QualityBonusValue->SetColorAndOpacity(ColdSteelUI::Danger);}
        else if(ColdSteelWoodQuality::Channel(Job.Item)==ColdSteelWoodQuality::EChannel::None)
        {SetText(QualityBonusValue,TEXT("此工件无属性修正"));QualityBonusValue->SetColorAndOpacity(ColdSteelUI::TextTertiary);}
        else ColdSteelCraftingResultStyle::SetBonus(QualityBonusValue,*ColdSteelWoodQuality::StatLabel(Job.Item),ColdSteelWoodQuality::FromJob(Job)-1);
    }
    Timer->SetPercent(Finished?1.f:Pending?FMath::Clamp(float(Job.Clearance),0.f,1.f):0.f);
    Timer->SetFillColorAndOpacity(Finished?(Job.bPassed?QualityColor:ColdSteelUI::Danger):ColdSteelWorkbenchTheme::AccentWood);
    if(MasteryBar)
    {
        const double MatB=System->MaterialBonus();
        const double ProcB=Pending?System->ProcessingBonus():0.15;
        const float BasePct=0.46f;
        const float FloorPct=FMath::Clamp(BasePct+float(MatB)*1.5f,BasePct,0.96f);
        const float CeilPct=FMath::Clamp(BasePct+float(MatB+ProcB)*1.5f,FloorPct,0.98f);
        MasteryBar->SetValues(BasePct,FloorPct,CeilPct,Scale);
    }
    SetText(ActionLabel,Preparing?TEXT("准备加工中"):NeedsSettlement?TEXT("重试结算"):Pending?(Job.bFinished?(Job.bPassed?TEXT("领取成品"):TEXT("未达标")):TEXT("继续加工")):TEXT("开始加工"));
    SetText(DiscardLabel,Finished?(Job.bPassed?TEXT("废弃成品"):TEXT("废弃工件")):TEXT("取消工件"));
    const bool bActionEnabled=InputReady&&!Preparing&&!Busy&&(Pending?(Job.bFinished?Job.bPassed:(NeedsSettlement||System->CanResume())):(bCanStart&&Owner&&Owner->CanConfirmProject()));
    ActionButton->SetIsEnabled(bActionEnabled);
    ColdSteelWorkbenchTheme::SyncPrimaryButtonInk(ActionButton,ActionLabel);
    const bool bCanPickMat=InputReady&&!Preparing&&!Busy&&System->CanSelect();
    CoreChoice->SetIsEnabled(bCanPickMat);
    LeatherChoice->SetIsEnabled(bShowingLeather&&bCanPickMat);
    UpdateMaterialChipStates(bCanPickMat,bShowingLeather);
    RecipeChoice->SetIsEnabled(InputReady&&!Preparing&&!Busy&&System->CanSelect()&&VisiblePlans.Num()>1);
    DiscardButton->SetIsEnabled(InputReady&&!Preparing&&!Busy&&Pending&&bCanDiscard);
    FString Reason;
    if(Preparing)Reason=(Owner&&!Owner->PresentationStatus().IsEmpty())?Owner->PresentationStatus():TEXT("正在准备台面与工件，准备完成后投入材料。");
    else if(Busy)Reason=TEXT("正在等待服务器结算…");
    else if(Owner&&!Owner->PresentationStatus().IsEmpty())Reason=Owner->PresentationStatus();
    else if(Pending)Reason=System->Message();
    else Reason=StartReason;
    if(auto* Coach=LessonHint.Get())
    {
        FString Guide;
        if(CarpenterApprenticeship::GuideActive(Model)&&!Preparing&&!Busy)
        {
            if(CarpenterApprenticeship::NeedsSupplies(Model->ProfileView()))
                Guide=TEXT("木工修炼 · 先找木匠领取剩余教学材料。");
            else if(CarpenterApprenticeship::LessonStep(Model->ProfileView())==1)
                Guide=TEXT("木工修炼 1/4 · 退出工作台，打开背包右键学习「制作图纸·学徒长杖」。");
            else if(Pending&&Job.Recipe!=CarpenterApprenticeship::TargetRecipe)
                Guide=TEXT("木工修炼 · 先处理台上的工件，再选择「学徒长杖」。");
            else if(Pending&&Job.bFinished)
                Guide=Job.bPassed?TEXT("木工修炼 4/4 · 点击「领取成品」，把学徒长杖放入背包。"):
                    TEXT("木工修炼 · 本次未达标。废弃工件后可重新备料，已学配方保留。");
            else if(Pending)Guide=NeedsSettlement?TEXT("木工修炼 · 点击「重试结算」保存结果。"):
                TEXT("木工修炼 3/4 · 点击「继续加工」，接着完成切割。");
            else if(!Pattern||Pattern->CraftRecipe!=CarpenterApprenticeship::TargetRecipe)
                Guide=TEXT("木工修炼 2/4 · 展开配方列表，选择「学徒长杖」。");
            else Guide=TEXT("木工修炼 2/4 · 木材 ×16、木芯 ×1。可选木匠赠送的原木芯，点击「开始加工」。");
        }
        SetText(Coach,Guide);
        Coach->SetVisibility(Guide.IsEmpty()?ESlateVisibility::Collapsed:ESlateVisibility::HitTestInvisible);
    }
    SetText(Status,Reason);
}
void UColdSteelWoodworkingManagementWidget::HandleAction()
{
    auto* Owner=OwnerWidget.Get();if(!Owner||!System||!Owner->ManagementInputReady()||Owner->IsPreparingProject()||System->TransactionPending()||!Owner->EnsureStation())return;
    if(System->HasPendingJob())
    {
        if(System->Job().bFinished)System->Claim();
        else if(System->State()==EWoodworkingPhase::Complete||System->State()==EWoodworkingPhase::Failed)System->Settle();
        else Owner->ConfirmProject();
    }
    else Owner->ConfirmProject();
    bMaterialsDirty=true;Refresh();
}
void UColdSteelWoodworkingManagementWidget::HandleClose(){if(auto* Owner=OwnerWidget.Get())if(Owner->ManagementInputReady())Owner->CloseConfirmed();}
void UColdSteelWoodworkingManagementWidget::HandleRulesToggle()
{
    bRulesExpanded=!bRulesExpanded;
    if(InstructionsCard)InstructionsCard->SetVisibility(bRulesExpanded?ESlateVisibility::HitTestInvisible:ESlateVisibility::Collapsed);
    if(RulesButtonLabel)RulesButtonLabel->SetText(FText::FromString(ColdSteelWorkbenchTheme::RulesButtonCaption(bRulesExpanded)));
}
void UColdSteelWoodworkingManagementWidget::HandleChipClicked(int32 Index,bool bLeather)
{
    auto* Owner=OwnerWidget.Get();
    if(!Owner||!System||!Owner->ManagementInputReady()||Owner->IsPreparingProject()||!System->CanSelect())return;
    if(bLeather)
    {
        if(!System->UsesLeather())return;
        ColdSteelUIAudio::Play(this,ColdSteelUIAudio::ECue::Slot);
        System->SelectLeather(Index+1);
    }
    else if(System->Cores().IsValidIndex(Index))
    {
        ColdSteelUIAudio::Play(this,ColdSteelUIAudio::ECue::Slot);
        System->SelectCore(System->Cores()[Index].Id);
    }
    bMaterialsDirty=true;Refresh();
}
void UColdSteelWoodworkingManagementWidget::RebuildMaterialChips(bool bMetal,bool bPaired)
{
    if(!CoreChipsBox||!Model||!System)return;
    CoreChipsBox->ClearChildren();
    if(LeatherChipsBox)LeatherChipsBox->ClearChildren();
    CoreChips.Reset();LeatherChips.Reset();ChipProxies.Reset();
    const float S=FMath::Max(0.1f,Scale);
    const auto& Cores=System->Cores();
    CoreChipsBox->SetColumnFill(0,1.f);
    const int32 CoreCount=Cores.Num();
    for(int32 I=0;I<CoreCount;++I)
    {
        const auto& C=Cores[I];
        auto* Btn=WidgetTree->ConstructWidget<UButton>();ColdSteelWorkbenchTheme::DisableButtonFocus(Btn);
        auto* BoxSz=WidgetTree->ConstructWidget<USizeBox>();BoxSz->SetMinDesiredHeight(54.f/S);BoxSz->SetContent(Btn);
        auto* Row=WidgetTree->ConstructWidget<UHorizontalBox>();Btn->SetContent(Row);
        if(auto* BS=Cast<UButtonSlot>(Row->Slot)){BS->SetHorizontalAlignment(HAlign_Fill);BS->SetVerticalAlignment(VAlign_Center);BS->SetPadding(FMargin(14.f/S,8.f/S));}
        const FString RelIcon=ColdSteelInventory::Text(Model->CreateItem(C.Id.ToString()),TEXT("ue_icon"));
        UTexture2D* Tex=ColdSteelWorkbenchTheme::LoadIcon(this,RelIcon);
        UImage* IconImg=nullptr;
        USizeBox* IconSz=ColdSteelWorkbenchTheme::BuildNaturalIcon(WidgetTree,Tex,54.f,27.f,S,IconImg,true);
        if(!Tex)IconSz->SetVisibility(ESlateVisibility::Collapsed);
        if(auto* IS=Row->AddChildToHorizontalBox(IconSz)){IS->SetVerticalAlignment(VAlign_Center);IS->SetPadding(FMargin(0,0,14.f/S,0));}
        auto* Col=WidgetTree->ConstructWidget<UVerticalBox>();
        if(auto* CS=Row->AddChildToHorizontalBox(Col)){CS->SetSize(FSlateChildSize(ESlateSizeRule::Fill));CS->SetVerticalAlignment(VAlign_Center);CS->SetPadding(FMargin(0,0,12.f/S,0));}
        auto* NameLbl=Text(C.Name,14.f,false,true);
        const FString BonusStr=C.Bonus<=0.001?TEXT("基础品质 +0%")
            :(bPaired?FString::Printf(TEXT("防御保底 %+.1f%%"),C.Bonus*100):FString::Printf(TEXT("品质保底 %+.0f%%"),C.Bonus*100));
        auto* BonusLbl=Text(BonusStr,12.5f,true,true);
        Col->AddChildToVerticalBox(NameLbl);
        Col->AddChildToVerticalBox(BonusLbl)->SetPadding(FMargin(0,2.f/S,0,0));
        auto* StockLbl=Text(TEXT(""),13.f,true,false);StockLbl->SetJustification(ETextJustify::Right);
        if(auto* StS=Row->AddChildToHorizontalBox(StockLbl)){StS->SetVerticalAlignment(VAlign_Center);StS->SetHorizontalAlignment(HAlign_Right);}
        auto* Proxy=NewObject<UColdSteelWoodChipProxy>(this);Proxy->Panel=this;Proxy->Index=I;Proxy->bLeather=false;
        Btn->OnClicked.AddDynamic(Proxy,&UColdSteelWoodChipProxy::Clicked);ChipProxies.Add(Proxy);
        if(auto* GS=CoreChipsBox->AddChildToGrid(BoxSz,I,0))
        {
            GS->SetHorizontalAlignment(HAlign_Fill);GS->SetVerticalAlignment(VAlign_Fill);
            GS->SetPadding(FMargin(0.f,I==0?0.f:6.f/S,0.f,0.f));
        }
        CoreChips.Add({Btn,BoxSz,nullptr,IconSz,IconImg,NameLbl,BonusLbl,StockLbl,C.Id,C.Bonus});
    }
    if(LeatherChipsBox)
    {
        LeatherChipsBox->SetVisibility(bPaired?ESlateVisibility::Visible:ESlateVisibility::Collapsed);
        LeatherChipsBox->SetColumnFill(0,1.f);
        if(bPaired)
        {
            const auto& Leathers=System->Leathers();
            const int32 LthCount=Leathers.Num();
            for(int32 I=0;I<LthCount;++I)
            {
                const auto& L=Leathers[I];
                auto* Btn=WidgetTree->ConstructWidget<UButton>();ColdSteelWorkbenchTheme::DisableButtonFocus(Btn);
                auto* BoxSz=WidgetTree->ConstructWidget<USizeBox>();BoxSz->SetMinDesiredHeight(54.f/S);BoxSz->SetContent(Btn);
                auto* Row=WidgetTree->ConstructWidget<UHorizontalBox>();Btn->SetContent(Row);
                if(auto* BS=Cast<UButtonSlot>(Row->Slot)){BS->SetHorizontalAlignment(HAlign_Fill);BS->SetVerticalAlignment(VAlign_Center);BS->SetPadding(FMargin(14.f/S,8.f/S));}
                const FString RelIcon=ColdSteelInventory::Text(Model->CreateItem(L.Id.ToString()),TEXT("ue_icon"));
                UTexture2D* Tex=ColdSteelWorkbenchTheme::LoadIcon(this,RelIcon);
                UImage* IconImg=nullptr;
                USizeBox* IconSz=ColdSteelWorkbenchTheme::BuildNaturalIcon(WidgetTree,Tex,36.f,36.f,S,IconImg,true);
                if(!Tex)IconSz->SetVisibility(ESlateVisibility::Collapsed);
                if(auto* IS=Row->AddChildToHorizontalBox(IconSz)){IS->SetVerticalAlignment(VAlign_Center);IS->SetPadding(FMargin(0,0,14.f/S,0));}
                auto* Col=WidgetTree->ConstructWidget<UVerticalBox>();
                if(auto* CS=Row->AddChildToHorizontalBox(Col)){CS->SetSize(FSlateChildSize(ESlateSizeRule::Fill));CS->SetVerticalAlignment(VAlign_Center);CS->SetPadding(FMargin(0,0,12.f/S,0));}
                auto* NameLbl=Text(L.Name,14.f,false,true);
                const FString BonusStr=L.Bonus<=0.001?TEXT("基础皮革 +0%"):FString::Printf(TEXT("皮革保底 %+.0f%%"),L.Bonus*100);
                auto* BonusLbl=Text(BonusStr,12.5f,true,true);
                Col->AddChildToVerticalBox(NameLbl);
                Col->AddChildToVerticalBox(BonusLbl)->SetPadding(FMargin(0,2.f/S,0,0));
                auto* StockLbl=Text(TEXT(""),13.f,true,false);StockLbl->SetJustification(ETextJustify::Right);
                if(auto* StS=Row->AddChildToHorizontalBox(StockLbl)){StS->SetVerticalAlignment(VAlign_Center);StS->SetHorizontalAlignment(HAlign_Right);}
                auto* Proxy=NewObject<UColdSteelWoodChipProxy>(this);Proxy->Panel=this;Proxy->Index=I;Proxy->bLeather=true;
                Btn->OnClicked.AddDynamic(Proxy,&UColdSteelWoodChipProxy::Clicked);ChipProxies.Add(Proxy);
                if(auto* GS=LeatherChipsBox->AddChildToGrid(BoxSz,I,0))
                {
                    GS->SetHorizontalAlignment(HAlign_Fill);GS->SetVerticalAlignment(VAlign_Fill);
                    GS->SetPadding(FMargin(0.f,I==0?0.f:6.f/S,0.f,0.f));
                }
                LeatherChips.Add({Btn,BoxSz,nullptr,IconSz,IconImg,NameLbl,BonusLbl,StockLbl,L.Id,L.Bonus});
            }
        }
    }
}
void UColdSteelWoodworkingManagementWidget::UpdateMaterialChipStates(bool bEnabled,bool bPaired)
{
    if(!Model||!System)return;
    const float S=FMath::Max(0.1f,Scale);
    const FName ActiveCore=System->Core();
    const FName ActiveLeather=System->Leather();
    for(const auto& Chip:CoreChips)
    {
        const bool bSel=(Chip.ItemId==ActiveCore);
        if(auto* B=Chip.Button.Get())
        {
            B->SetIsEnabled(bEnabled||bSel);
            ColdSteelWorkbenchTheme::StyleButton(B,S,bSel?ColdSteelWorkbenchTheme::EButtonKind::ChipSelected:ColdSteelWorkbenchTheme::EButtonKind::ChipIdle,ColdSteelWorkbenchTheme::AccentWood);
        }
        if(auto* N=Chip.Name.Get())N->SetColorAndOpacity(bSel?ColdSteelWorkbenchTheme::AccentWoodBright:ColdSteelUI::TextPrimary);
        if(auto* Bn=Chip.Bonus.Get())Bn->SetColorAndOpacity(Chip.BonusVal>0.001?ColdSteelUI::ItemTooltipPositive:ColdSteelUI::TextTertiary);
        if(auto* St=Chip.Stock.Get())
        {
            const int64 Owned=Model->CountMaterial(Chip.ItemId.ToString());
            const FString StockStr=FString::Printf(TEXT("库存 %lld"),Owned);
            if(St->GetText().ToString()!=StockStr)St->SetText(FText::FromString(StockStr));
            St->SetColorAndOpacity(Owned>0?ColdSteelUI::TextSecondary:ColdSteelUI::Danger);
        }
    }
    if(bPaired)
    {
        for(const auto& Chip:LeatherChips)
        {
            const bool bSel=(Chip.ItemId==ActiveLeather);
            if(auto* B=Chip.Button.Get())
            {
                B->SetIsEnabled(bEnabled||bSel);
                ColdSteelWorkbenchTheme::StyleButton(B,S,bSel?ColdSteelWorkbenchTheme::EButtonKind::ChipSelected:ColdSteelWorkbenchTheme::EButtonKind::ChipIdle,ColdSteelWorkbenchTheme::AccentWood);
            }
            if(auto* N=Chip.Name.Get())N->SetColorAndOpacity(bSel?ColdSteelWorkbenchTheme::AccentWoodBright:ColdSteelUI::TextPrimary);
            if(auto* Bn=Chip.Bonus.Get())Bn->SetColorAndOpacity(Chip.BonusVal>0.001?ColdSteelUI::ItemTooltipPositive:ColdSteelUI::TextTertiary);
            if(auto* St=Chip.Stock.Get())
            {
                const int64 Owned=Model->CountMaterial(Chip.ItemId.ToString());
                const FString StockStr=FString::Printf(TEXT("库存 %lld"),Owned);
                if(St->GetText().ToString()!=StockStr)St->SetText(FText::FromString(StockStr));
                St->SetColorAndOpacity(Owned>0?ColdSteelUI::TextSecondary:ColdSteelUI::Danger);
            }
        }
    }
}
void UColdSteelWoodworkingManagementWidget::HandleDiscard()
{
    auto* Owner=OwnerWidget.Get();if(!Owner||!System||!Owner->ManagementInputReady()||Owner->IsPreparingProject()||System->TransactionPending()||!Owner->EnsureStation())return;
    System->Discard();bMaterialsDirty=true;Refresh();SetKeyboardFocus();
}
UWidget* UColdSteelWoodworkingManagementWidget::GenerateRecipeOption(FString Option)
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
void UColdSteelWoodworkingManagementWidget::HandleCoreSelected(FString Option,ESelectInfo::Type SelectionType)
{
    if(SelectionType==ESelectInfo::Direct||!System)return;
    auto* Owner=OwnerWidget.Get();const int32 Index=CoreChoice->GetSelectedIndex();
    if(Owner&&Owner->ManagementInputReady()&&!Owner->IsPreparingProject()&&System->Cores().IsValidIndex(Index))
        System->SelectCore(System->Cores()[Index].Id);
    bMaterialsDirty=true;Refresh();SetKeyboardFocus();
}
void UColdSteelWoodworkingManagementWidget::HandleLeatherSelected(FString Option,ESelectInfo::Type SelectionType)
{
    if(SelectionType==ESelectInfo::Direct||!System)return;
    auto* Owner=OwnerWidget.Get();
    if(Owner&&Owner->ManagementInputReady()&&!Owner->IsPreparingProject()&&System->UsesLeather())
        System->SelectLeather(LeatherChoice->GetSelectedIndex()+1);
    bMaterialsDirty=true;Refresh();SetKeyboardFocus();
}
void UColdSteelWoodworkingManagementWidget::HandleRecipeSelected(FString Option,ESelectInfo::Type SelectionType)
{
    if(SelectionType==ESelectInfo::Direct||!System)return;
    auto* Owner=OwnerWidget.Get();if(!Owner)return;
    const auto& Catalog=VisiblePlans;const int32 Index=RecipeChoice->GetSelectedIndex();
    if(!Owner->ManagementInputReady()||Owner->IsPreparingProject()||!System->CanSelect()||!Catalog.IsValidIndex(Index))
    {bMaterialsDirty=true;Refresh();return;}
    Owner->SelectProject(Catalog[Index]);bMaterialsDirty=true;Refresh();SetKeyboardFocus();
}
FReply UColdSteelWoodworkingManagementWidget::NativeOnMouseButtonDown(const FGeometry&,const FPointerEvent&){return FReply::Handled();}
