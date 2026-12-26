#include "ColdSteelWorkbenchWidget.h"
#include "ColdSteelTextToolTip.h"
#include "ColdSteelGunRecipeOptionWidget.h"
#include "ColdSteelHUDWidget.h"
#include "ColdSteelStatusModel.h"
#include "ColdSteelInventoryTypes.h"
#include "ColdSteelUIStyle.h"
#include "ColdSteelWorkbenchTheme.h"
#include "ColdSteelItemTooltipData.h"
#include "GunsmithUIStyle.h"
#include "../Weapons/GunsmithSystem.h"
#include "../Building/CraftingSystem.h"
#include "../Building/VoxelBuildWorld.h"
#include "../Building/VoxelBuildPrefabActor.h"
#include "Blueprint/WidgetTree.h"
#include "Components/BackgroundBlur.h"
#include "Components/Border.h"
#include "Components/Button.h"
#include "Components/ButtonSlot.h"
#include "Components/CanvasPanel.h"
#include "Components/CanvasPanelSlot.h"
#include "Components/ComboBoxString.h"
#include "Components/GridPanel.h"
#include "Components/GridSlot.h"
#include "Components/HorizontalBox.h"
#include "Components/HorizontalBoxSlot.h"
#include "Components/Image.h"
#include "Components/Overlay.h"
#include "Components/OverlaySlot.h"
#include "Components/ScaleBox.h"
#include "Components/ScrollBox.h"
#include "ColdSteelScrollBar.h"
#include "Components/SizeBox.h"
#include "Components/SizeBoxSlot.h"
#include "Components/TextBlock.h"
#include "Components/VerticalBox.h"
#include "Components/VerticalBoxSlot.h"
#include "Engine/Texture2D.h"
#include "ImageUtils.h"
#include "Misc/Paths.h"

// 占位轴名（同冶炼 AxisNames 口径的三页签结构）：工作台升级轴后续设计时只换这张表和
// RefreshUpgrade 里的 Lv/效果/材料三处读数，控件结构与动画一概不动。
// 命名带文件前缀：unity 批量编译会把本文件与冶炼 .cpp 并进同一翻译单元，匿名 namespace 拦不住重名（2026-09-24 构建 C2374 教训）。
namespace { const TCHAR* const WorkbenchAxisNames[3]={TEXT("升级轴一"),TEXT("升级轴二"),TEXT("升级轴三")}; }

void UColdSteelWorkbenchWidget::NativeOnInitialized()
{
    Super::NativeOnInitialized();SetIsFocusable(true);
    Scale=ColdSteelUI::PixelScale(this);
    Model=GetGameInstance()?GetGameInstance()->GetSubsystem<UColdSteelStatusModel>():nullptr;
    Crafting=GetGameInstance()?GetGameInstance()->GetSubsystem<UColdSteelCraftingSystem>():nullptr;
    // 根＝Canvas：主题层把本 widget 槽位扩到屏幕左缘→面板右缘的全宽命中区（冶炼 §7.7 教训：
    // 挂在父边界外的负坐标子控件能绘制但收不到点击），Shell 用正偏移贴到面板位，
    // 页签/弹层坐标一律以屏幕像素折算、全部落在槽位内。
    RootCanvas=WidgetTree->ConstructWidget<UCanvasPanel>();WidgetTree->RootWidget=RootCanvas;
    // 本体/根画布均 SelfHitTestInvisible：透明区放行世界点击、子控件照常命中
    //（HitTestInvisible 会连子树屏蔽命中——冶炼 §7.8 已入档的根因）。
    SetVisibility(ESlateVisibility::SelfHitTestInvisible);
    RootCanvas->SetVisibility(ESlateVisibility::SelfHitTestInvisible);
    // 外壳三段式（Cold Steel V2）：外层 Border → Overlay(禁用多余 Blur + Gunsteel Shell + 曲面金属高光 Chrome)。
    auto* ShellOuter=WidgetTree->ConstructWidget<UBorder>();
    ShellOutline=ShellOuter;
    ShellOuter->SetBrush(ColdSteelUI::RoundedBrush(FLinearColor::Transparent,0.f,FLinearColor::Transparent,0.f));
    ShellOuter->SetPadding(FMargin(0));
    ShellSlot=RootCanvas->AddChildToCanvas(ShellOuter);
    ShellSlot->SetAnchors(FAnchors(0,0,1,1));ShellSlot->SetOffsets(FMargin(0));
    auto* Layers=WidgetTree->ConstructWidget<UOverlay>();
    ShellOuter->SetContent(Layers);
    Blur=WidgetTree->ConstructWidget<UBackgroundBlur>();
    ColdSteelWorkbenchTheme::DisableRedundantBlur(Blur);
    if(auto* BS=Layers->AddChildToOverlay(Blur)){BS->SetHorizontalAlignment(HAlign_Fill);BS->SetVerticalAlignment(VAlign_Fill);}
    auto* Tint=WidgetTree->ConstructWidget<UBorder>();
    Tint->SetBrush(ColdSteelWorkbenchTheme::ShellBrush(Scale));
    Tint->SetPadding(FMargin(0));
    if(auto* TS=Layers->AddChildToOverlay(Tint)){TS->SetHorizontalAlignment(HAlign_Fill);TS->SetVerticalAlignment(VAlign_Fill);}
    Shell=Tint;
    Chrome=WidgetTree->ConstructWidget<UColdSteelWorkbenchChrome>();
    Chrome->Configure(ColdSteelWorkbenchTheme::AccentGold,Scale);
    if(auto* CS=Layers->AddChildToOverlay(Chrome)){CS->SetHorizontalAlignment(HAlign_Fill);CS->SetVerticalAlignment(VAlign_Fill);}
    auto* Stack=WidgetTree->ConstructWidget<UVerticalBox>();Tint->SetContent(Stack);

    HeaderSurface=WidgetTree->ConstructWidget<UBorder>();
    HeaderSurface->SetBrush(ColdSteelWorkbenchTheme::HeaderBrush(Scale));
    Stack->AddChildToVerticalBox(HeaderSurface);
    HeaderSize=WidgetTree->ConstructWidget<USizeBox>();HeaderSurface->SetContent(HeaderSize);
    auto* Heading=WidgetTree->ConstructWidget<UHorizontalBox>();HeaderSize->SetContent(Heading);
    UBorder* OutBadgeBorder=nullptr;UTextBlock* OutBadgeGlyph=nullptr;
    BadgeSize=ColdSteelWorkbenchTheme::BuildCraftBadge(WidgetTree,TEXT("造"),ColdSteelWorkbenchTheme::AccentGold,ColdSteelWorkbenchTheme::AccentGoldBg,ColdSteelWorkbenchTheme::AccentGoldBright,Scale,OutBadgeBorder,OutBadgeGlyph);
    BadgeBorder=OutBadgeBorder;BadgeGlyph=OutBadgeGlyph;
    if(auto* BS=Heading->AddChildToHorizontalBox(BadgeSize)){BS->SetVerticalAlignment(VAlign_Center);BS->SetPadding(FMargin(0,0,10/Scale,0));}
    auto* TitleStack=WidgetTree->ConstructWidget<UVerticalBox>();
    TitleStack->SetClipping(EWidgetClipping::ClipToBounds);
    auto* TitleSlot=Heading->AddChildToHorizontalBox(TitleStack);
    TitleSlot->SetSize(FSlateChildSize(ESlateSizeRule::Fill));TitleSlot->SetVerticalAlignment(VAlign_Center);TitleSlot->SetPadding(FMargin(0,0,6/Scale,0));
    PanelTitle=Text(TEXT("制作·工作台"),18,ColdSteelUI::TextPrimary,false,true);
    PanelTitle->SetTextOverflowPolicy(ETextOverflowPolicy::Ellipsis);
    TitleStack->AddChildToVerticalBox(PanelTitle);
    UTextBlock* OutSupplyLabel=nullptr;
    SupplyPill=ColdSteelWorkbenchTheme::BuildPill(WidgetTree,ColdSteelWorkbenchTheme::SupplyBadgeText(false),ColdSteelWorkbenchTheme::SurfaceInset,ColdSteelWorkbenchTheme::CardBorder,ColdSteelUI::TextSecondary,Scale,OutSupplyLabel,10.5f,true);
    SupplyPillLabel=OutSupplyLabel;
    if(auto* SS=TitleStack->AddChildToVerticalBox(SupplyPill)){SS->SetHorizontalAlignment(HAlign_Left);SS->SetPadding(FMargin(0,3/Scale,0,0));}
    UTextBlock* OutRulesLabel=nullptr;RulesButton=Button(ColdSteelWorkbenchTheme::RulesButtonCaption(false),OutRulesLabel);RulesButtonLabel=OutRulesLabel;
    RulesButtonLabel->SetColorAndOpacity(ColdSteelWorkbenchTheme::AccentSteelBlue);
    RulesButton->OnClicked.AddDynamic(this,&ThisClass::HandleRulesToggle);
    RulesSize=WidgetTree->ConstructWidget<USizeBox>();RulesSize->SetContent(RulesButton);ButtonSizes.Add(RulesSize);
    if(auto* RS=Heading->AddChildToHorizontalBox(RulesSize)){RS->SetVerticalAlignment(VAlign_Center);RS->SetPadding(FMargin(6/Scale,0,6/Scale,0));}
    UTextBlock* CloseLabel=nullptr;CloseButton=Button(ColdSteelWorkbenchTheme::EscCloseCaption(),CloseLabel);
    CloseButton->OnClicked.AddDynamic(this,&ThisClass::HandleClose);
    CloseSize=WidgetTree->ConstructWidget<USizeBox>();CloseSize->SetContent(CloseButton);ButtonSizes.Add(CloseSize);
    Heading->AddChildToHorizontalBox(CloseSize)->SetVerticalAlignment(VAlign_Center);

    // —— 中段＝Scroll→Body→卡列（打铁/装配同款）：StatusCard 卡面 12px 内沿、卡距 8px、滚动条 6px。——
    Scroll=WidgetTree->ConstructWidget<UColdSteelScrollBox>();Scroll->SetConsumeMouseWheel(EConsumeMouseWheel::Always);ColdSteelUI::ConfigureGoldScrollBox(Scroll,6/Scale);
    BodySlot=Stack->AddChildToVerticalBox(Scroll);BodySlot->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
    Body=WidgetTree->ConstructWidget<UBorder>();Body->SetBrushColor(FLinearColor::Transparent);Scroll->AddChild(Body);
    auto* CardColumn=WidgetTree->ConstructWidget<UVerticalBox>();Body->SetContent(CardColumn);

    // 配方卡：标题 16 Medium＋打铁同款 ComboBox（36px、列表最高 240）＋材料三列表（材料|持有/需要|状态）。
    auto* RecipeCard=Card(CardColumn);
    auto* RecipeCaption=Text(TEXT("配方 · 制作"),12,ColdSteelUI::TextTertiary);
    Space(RecipeCard->AddChildToVerticalBox(RecipeCaption),FMargin(0,0,0,4));
    RecipeTitle=Text(TEXT("—"),15,ColdSteelUI::TextPrimary,false,true);Space(RecipeCard->AddChildToVerticalBox(RecipeTitle),FMargin(0,0,0,8));
    RecipeChoice=WidgetTree->ConstructWidget<UComboBoxString>();
    PRAGMA_DISABLE_DEPRECATION_WARNINGS
    RecipeChoice->ForegroundColor=FSlateColor(ColdSteelUI::TextPrimary);
    PRAGMA_ENABLE_DEPRECATION_WARNINGS
    RecipeChoice->OnGenerateWidgetEvent.BindDynamic(this,&ThisClass::GenerateRecipeOption);
    RecipeChoice->OnSelectionChanged.AddDynamic(this,&ThisClass::HandleRecipeSelected);
    ColdSteelToolTip::Set(*RecipeChoice, FText::FromString(TEXT("选择制作配方；材料取自背包与主仓库，制作即时结算。")));
    RecipeChoiceSize=WidgetTree->ConstructWidget<USizeBox>();RecipeChoiceSize->SetContent(RecipeChoice);ButtonSizes.Add(RecipeChoiceSize);
    Space(RecipeCard->AddChildToVerticalBox(RecipeChoiceSize),FMargin(0,0,0,10));
    Space(RecipeCard->AddChildToVerticalBox(ColdSteelWorkbenchTheme::BuildDivider(WidgetTree,Scale,Dividers,0.72f)),FMargin(0,0,0,10));
    auto* MatHeadRow=WidgetTree->ConstructWidget<UHorizontalBox>();
    Space(RecipeCard->AddChildToVerticalBox(MatHeadRow),FMargin(0,0,0,6));
    Materials=Text(TEXT("所需材料"),14,ColdSteelUI::TextPrimary,false,true);
    if(auto* TS=MatHeadRow->AddChildToHorizontalBox(Materials)){TS->SetSize(FSlateChildSize(ESlateSizeRule::Fill));TS->SetVerticalAlignment(VAlign_Center);}
    MaterialSource=Text(ColdSteelWorkbenchTheme::MaterialSourceCaption(false),11.5f,ColdSteelUI::TextTertiary);
    MaterialSource->SetJustification(ETextJustify::Right);MaterialSource->SetAutoWrapText(false);
    if(auto* SS=MatHeadRow->AddChildToHorizontalBox(MaterialSource)){SS->SetVerticalAlignment(VAlign_Center);SS->SetHorizontalAlignment(HAlign_Right);}
    auto* MatFrame=ColdSteelWorkbenchTheme::BuildInsetFrame(WidgetTree,Scale,InsetFrames,FMargin(12.f,8.f),0.72f,1.f);
    RecipeCard->AddChildToVerticalBox(MatFrame);
    MaterialGrid=WidgetTree->ConstructWidget<UGridPanel>();MaterialGrid->SetColumnFill(0,1.f);MatFrame->SetContent(MaterialGrid);
    auto* NameHeader=Text(TEXT("材料"),12,ColdSteelUI::TextSecondary);
    auto* QuantityHeader=Text(TEXT("库存 / 需要"),12,ColdSteelUI::TextSecondary);
    auto* StateHeader=Text(TEXT("状态"),12,ColdSteelUI::TextSecondary);
    MaterialQuantityHeader=QuantityHeader;
    for(auto* Label:{NameHeader,QuantityHeader,StateHeader})Label->SetAutoWrapText(false);
    AddMaterialCell(NameHeader,0,0);AddMaterialCell(QuantityHeader,0,1);AddMaterialCell(StateHeader,0,2);
    if(auto* TblDivSlot=MaterialGrid->AddChildToGrid(ColdSteelWorkbenchTheme::BuildDivider(WidgetTree,Scale,Dividers,0.55f),1,0))
    {
        TblDivSlot->SetColumnSpan(3);TblDivSlot->SetHorizontalAlignment(HAlign_Fill);TblDivSlot->SetVerticalAlignment(VAlign_Center);
        TblDivSlot->SetPadding(FMargin(0.f,3.f/Scale,0.f,4.f/Scale));
    }
    if(Crafting)
    {
        int32 MaterialRowCount=0;
        for(const FColdSteelCraftingRecipe& Recipe:Crafting->Catalog())MaterialRowCount=FMath::Max(MaterialRowCount,Recipe.Inputs.Num());
        EnsureMaterialRows(MaterialRowCount);
    }

    // The same status card hierarchy as forging, with equal-width inset KPI cards and a framed hint strip.
    auto* StateCard=Card(CardColumn);
    Stage=Text(TEXT("工作台空闲"),15,ColdSteelUI::TextTertiary,false,true);Space(StateCard->AddChildToVerticalBox(Stage),FMargin(0,0,0,8));
    Space(StateCard->AddChildToVerticalBox(ColdSteelWorkbenchTheme::BuildDivider(WidgetTree,Scale,Dividers,0.68f)),FMargin(0,0,0,10));
    auto* Summary=WidgetTree->ConstructWidget<UHorizontalBox>();
    Space(StateCard->AddChildToVerticalBox(Summary),FMargin(0,0,0,10));
    auto SummaryValue=[&](int32 ColIdx,const TCHAR* Caption,const FLinearColor& ValueTint)
    {
        auto* Tile=ColdSteelWorkbenchTheme::BuildInsetFrame(WidgetTree,Scale,InsetFrames,FMargin(10.f,8.f),0.65f,0.94f);
        if(auto* HS=Summary->AddChildToHorizontalBox(Tile))
        {
            HS->SetSize(FSlateChildSize(ESlateSizeRule::Fill));HS->SetVerticalAlignment(VAlign_Fill);
            HS->SetPadding(FMargin(ColIdx==0?0.f:6.f/Scale,0.f,0.f,0.f));
            KpiCardSlots.Add(HS);
        }
        auto* Column=WidgetTree->ConstructWidget<UVerticalBox>();
        Tile->SetContent(Column);
        auto* Value=Text(TEXT("0"),17.5f,ValueTint,true,true);
        Space(Column->AddChildToVerticalBox(Value),FMargin(0,0,0,3));
        Column->AddChildToVerticalBox(Text(Caption,11.5f,ColdSteelUI::TextSecondary,false,false,true));
        return Value;
    };
    Stats=SummaryValue(0,TEXT("材料可制作 / 份"),ColdSteelUI::TextPrimary);
    BatchStat=SummaryValue(1,TEXT("本次制作 / 份"),ColdSteelWorkbenchTheme::AccentGoldBright);
    OutputStat=SummaryValue(2,TEXT("本次产出 / 件"),ColdSteelUI::TextPrimary);
    auto* NoteFrame=ColdSteelWorkbenchTheme::BuildInsetFrame(WidgetTree,Scale,InsetFrames,FMargin(10.f,7.f),0.45f,0.68f);
    StateCard->AddChildToVerticalBox(NoteFrame);
    StatLegend=Text(TEXT("材料可制作份数不含背包容量限制，单批最多 99 份。"),12,ColdSteelUI::TextSecondary,false,false,true);
    NoteFrame->SetContent(StatLegend);

    // 成品预览：左产物图标（ScaleToFit 等比居中，不拉伸）｜右参数卡（浮窗摘要同口径两列表）。
    auto* PreviewCaption=Text(TEXT("成品预览 · 参数"),14,ColdSteelUI::TextPrimary,false,true);
    Space(CardColumn->AddChildToVerticalBox(PreviewCaption),FMargin(0,4,0,8));
    BoardSize=WidgetTree->ConstructWidget<USizeBox>();
    PreviewLayout=WidgetTree->ConstructWidget<UGridPanel>();BoardSize->SetContent(PreviewLayout);
    PreviewLayout->SetColumnFill(0,1.f);PreviewLayout->SetColumnFill(1,1.f);PreviewLayout->SetRowFill(0,1.f);
    Space(CardColumn->AddChildToVerticalBox(BoardSize),FMargin(0,0,0,8));
    auto* IconFrame=WidgetTree->ConstructWidget<UBorder>();IconFrameBorder=IconFrame;Cards.Add(IconFrame);
    PreviewIconSlot=PreviewLayout->AddChildToGrid(IconFrame,0,0);
    PreviewIconSlot->SetHorizontalAlignment(HAlign_Fill);PreviewIconSlot->SetVerticalAlignment(VAlign_Fill);
    IconFrameSize=WidgetTree->ConstructWidget<USizeBox>();IconFrame->SetContent(IconFrameSize);
    auto* IconContent=WidgetTree->ConstructWidget<UVerticalBox>();IconFrameSize->SetContent(IconContent);
    IconScale=WidgetTree->ConstructWidget<UScaleBox>();IconScale->SetStretch(EStretch::ScaleToFit);
    IconContent->AddChildToVerticalBox(IconScale)->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
    PreviewIcon=WidgetTree->ConstructWidget<UImage>();PreviewIcon->SetVisibility(ESlateVisibility::Collapsed);IconScale->SetContent(PreviewIcon);
    PreviewEmpty=Text(TEXT("暂无物品图像"),12,ColdSteelUI::TextTertiary,false,false,true);
    PreviewEmpty->SetJustification(ETextJustify::Center);IconContent->AddChildToVerticalBox(PreviewEmpty);
    PreviewParameterCard=WidgetTree->ConstructWidget<UBorder>();Cards.Add(PreviewParameterCard);
    PreviewDetailsSlot=PreviewLayout->AddChildToGrid(PreviewParameterCard,0,1);
    PreviewDetailsSlot->SetHorizontalAlignment(HAlign_Fill);PreviewDetailsSlot->SetVerticalAlignment(VAlign_Fill);
    PreviewScroll=WidgetTree->ConstructWidget<UColdSteelScrollBox>();ColdSteelUI::ConfigureGoldScrollBox(PreviewScroll,6/Scale);PreviewParameterCard->SetContent(PreviewScroll);
    PreviewScroll->SetConsumeMouseWheel(EConsumeMouseWheel::WhenScrollingPossible);
    auto* ParameterContent=WidgetTree->ConstructWidget<UVerticalBox>();PreviewScroll->AddChild(ParameterContent);
    PreviewName=Text(TEXT("—"),15,ColdSteelUI::TextPrimary,false,true,true);Space(ParameterContent->AddChildToVerticalBox(PreviewName),FMargin(0,0,0,4));
    PreviewStage=Text(TEXT("全新成品 · 基础品质"),12,ColdSteelUI::TextSecondary,false,false,true);
    Space(ParameterContent->AddChildToVerticalBox(PreviewStage),FMargin(0,0,0,8));
    Space(ParameterContent->AddChildToVerticalBox(ColdSteelWorkbenchTheme::BuildDivider(WidgetTree,Scale,Dividers,0.65f)),FMargin(0,0,0,8));
    PreviewParameterGrid=WidgetTree->ConstructWidget<UGridPanel>();PreviewParameterGrid->SetColumnFill(0,1.f);
    ParameterContent->AddChildToVerticalBox(PreviewParameterGrid);
    Space(ParameterContent->AddChildToVerticalBox(ColdSteelWorkbenchTheme::BuildDivider(WidgetTree,Scale,Dividers,0.50f)),FMargin(0,8,0,8));
    PreviewScope=Text(TEXT(""),12,ColdSteelUI::TextTertiary,false,false,true);ParameterContent->AddChildToVerticalBox(PreviewScope);

    // 操作说明卡（默认收起，由顶栏「规则 ?」开关展开）
    auto* Instructions=Card(CardColumn);
    InstructionsCard=Cards.Last().Get();
    if(InstructionsCard)InstructionsCard->SetVisibility(ESlateVisibility::Collapsed);
    Space(Instructions->AddChildToVerticalBox(Text(TEXT("操作说明"),15,ColdSteelUI::TextPrimary,false,true)),FMargin(0,0,0,8));
    Space(Instructions->AddChildToVerticalBox(Text(TEXT("选择配方和制作份数，点击「直接制作」，成品立即放入背包。"),14,ColdSteelUI::TextPrimary,false,false,true)),FMargin(0,0,0,8));
    Space(Instructions->AddChildToVerticalBox(Text(TEXT("优先消耗背包材料，再使用主仓库。材料不足或背包放不下时不扣除材料。"),12,ColdSteelUI::TextSecondary,false,false,true)),FMargin(0,0,0,8));
    Instructions->AddChildToVerticalBox(Text(TEXT("Esc 或关闭按钮退出面板"),12,ColdSteelUI::TextTertiary,false,false,true));

    // 页脚带（Cold Steel V2 FooterBrush）：状态行＋居中批量步进与快捷档位＋整宽主操作
    FooterBand=WidgetTree->ConstructWidget<UBorder>();FooterBand->SetBrush(ColdSteelWorkbenchTheme::FooterBrush(Scale));
    Stack->AddChildToVerticalBox(FooterBand);
    auto* Foot=WidgetTree->ConstructWidget<UVerticalBox>();FooterBand->SetContent(Foot);
    StatusLine=Text(TEXT(""),14,ColdSteelUI::TextSecondary,false,false,true);
    Space(Foot->AddChildToVerticalBox(StatusLine),FMargin(0,0,0,8));
    StatusLine->SetVisibility(ESlateVisibility::Collapsed);
    CraftHint=Text(TEXT("选择配方后直接制作"),12,ColdSteelUI::TextSecondary,false,false,true);
    Space(Foot->AddChildToVerticalBox(CraftHint),FMargin(0,0,0,8));
    BatchRow=WidgetTree->ConstructWidget<UHorizontalBox>();
    BatchRowSlot=Foot->AddChildToVerticalBox(BatchRow);
    BatchRowSlot->SetPadding(FMargin(0,0,0,8/Scale));
    BatchRowSlot->SetHorizontalAlignment(HAlign_Fill);
    auto Small=[&](const FString& Caption,float WidthPx=36.f,float LeftPad=0.f,bool bFill=false)->UButton*
    {
        UTextBlock* Label=nullptr;auto* B=Button(Caption,Label);
        auto* SZ=WidgetTree->ConstructWidget<USizeBox>();
        if(!bFill)SZ->SetWidthOverride(WidthPx/Scale);
        ButtonSizes.Add(SZ);
        SZ->SetContent(B);
        if(auto* SlotH=BatchRow->AddChildToHorizontalBox(SZ))
        {
            SlotH->SetVerticalAlignment(VAlign_Center);
            if(bFill)SlotH->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
            if(LeftPad>0.f)SlotH->SetPadding(FMargin(LeftPad/Scale,0,0,0));
        }
        return B;
    };
    BatchMinus=Small(TEXT("−"),ColdSteelUI::ActionHeight);BatchMinus->OnClicked.AddDynamic(this,&ThisClass::HandleBatchMinus);
    BatchText=Text(TEXT("1 份"),14,ColdSteelUI::TextPrimary,true);BatchText->SetJustification(ETextJustify::Center);
    auto* BatchTextBox=WidgetTree->ConstructWidget<USizeBox>();BatchTextBox->SetMinDesiredWidth(56.f/Scale);BatchTextBox->SetContent(BatchText);
    auto* BatchTextSlot=BatchRow->AddChildToHorizontalBox(BatchTextBox);
    BatchTextSlot->SetPadding(FMargin(6/Scale,0,6/Scale,0));
    BatchTextSlot->SetHorizontalAlignment(HAlign_Center);BatchTextSlot->SetVerticalAlignment(VAlign_Center);
    BatchPlus=Small(TEXT("+"),ColdSteelUI::ActionHeight);BatchPlus->OnClicked.AddDynamic(this,&ThisClass::HandleBatchPlus);
    BatchQuick1=Small(TEXT("×1"),44.f,10.f,true);BatchQuick1->OnClicked.AddDynamic(this,&ThisClass::HandleBatch1);
    BatchQuick5=Small(TEXT("×5"),44.f,4.f,true);BatchQuick5->OnClicked.AddDynamic(this,&ThisClass::HandleBatch5);
    BatchQuick10=Small(TEXT("×10"),48.f,4.f,true);BatchQuick10->OnClicked.AddDynamic(this,&ThisClass::HandleBatch10);
    BatchQuickMax=Small(TEXT("最大"),52.f,4.f,true);BatchQuickMax->OnClicked.AddDynamic(this,&ThisClass::HandleBatchMax);
    BatchRow->SetVisibility(ESlateVisibility::Collapsed);   // 有工作台上下文且目录非空时由 RefreshJob 打开
    StartSize=WidgetTree->ConstructWidget<USizeBox>();StartSize->SetHeightOverride(ColdSteelUI::ActionHeight/Scale);
    Foot->AddChildToVerticalBox(StartSize);
    UTextBlock* StartLabel=nullptr;StartButton=Button(TEXT("直接制作"),StartLabel);StartSize->SetContent(StartButton);
    StartButton->SetIsEnabled(false);
    StartButton->OnClicked.AddDynamic(this,&ThisClass::HandleCraft);

    // —— 左缘「升级」页签（冶炼 v12b 同款）：36×60 方片，竖排两字逐行居中；无描边并入主体，
    //    颜色跟随所贴主体（收起=制作栏 GlassTint，展开=升级栏 Content），只圆左两角 8px；
    //    收起态右缘压面板左缘缝 1px，展开态随弹层左缘推到最左、文案换"收回"（点击＝关闭）。——
    UpgradeTab=WidgetTree->ConstructWidget<UBorder>();
    UpgradeTab->SetPadding(FMargin(0));   // v12：无描边并入主体，不再需要卡片内衬
    UpgradeTabBtn=WidgetTree->ConstructWidget<UButton>();
    ColdSteelWorkbenchTheme::DisableButtonFocus(UpgradeTabBtn);
    UpgradeTabText=Text(TEXT("升级"),14,ColdSteelUI::TextPrimary,false,true);
    UpgradeTabText->SetJustification(ETextJustify::Center);   // 块内每行默认左对齐——居中修正（冶炼 v11c 根因）
    UpgradeTabText->SetAutoWrapText(false);UpgradeTabText->SetWrapTextAt(0); // 横向单行页签。
    UpgradeTabBtn->SetContent(UpgradeTabText);
    // v12：不进 StyledButtons（共享样式带描边），外观由 ApplyUpgradeTabVisual 统一给无描边样式。
    UpgradeTabBtn->OnClicked.AddDynamic(this,&ThisClass::HandleUpgradeToggled);   // 收回态点击＝关闭升级栏（互斥翻转）
    UpgradeTab->SetContent(UpgradeTabBtn);
    ApplyUpgradeTabVisual();
    UpgradeTabSlot=RootCanvas->AddChildToCanvas(UpgradeTab);
    UpgradeTabSlot->SetAnchors(FAnchors(0,.5f));UpgradeTabSlot->SetAlignment(FVector2D(0,.5f));
    UpgradeTabSlot->SetSize(FVector2D(64/Scale,36/Scale));
    UpgradeTabSlot->SetPosition(FVector2D(8/Scale,0.f));
    UpgradeTabSlot->SetZOrder(1);
    UpgradeTab->SetVisibility(ESlateVisibility::Collapsed);   // 有工作台上下文时由 SetWorkbench 打开

    // —— 升级弹层（冶炼 v9/v10 同构）：与面板同尺寸的独立页面，右缘钉在面板左缘那条缝上；
    //    横向缩放 0→1 向左展开/收回（枢纽右中；不从磨砂玻璃背后滑出——半透明会漏穿帮）。
    //    版面＝头部底色条（20px 标题＋标准 ×）＋三页签卡列（整行可点）＋下方详情带＋垫底说明行。——
    UpgradeFlyout=WidgetTree->ConstructWidget<UBorder>();
    UpgradeFlyout->SetBrush(ColdSteelUI::RoundedBrush(ColdSteelUI::Content,10/Scale,GunsmithUI::Edge,1/Scale));
    UpgradeFlyout->SetPadding(FMargin(0));   // 版面结构照抄面板：头部底色＋内容各自带内边距
    UpgradeFlySlot=RootCanvas->AddChildToCanvas(UpgradeFlyout);
    UpgradeFlySlot->SetAnchors(FAnchors(0,0,1,1));UpgradeFlySlot->SetAlignment(FVector2D::ZeroVector);
    UpgradeFlySlot->SetOffsets(FMargin(8/Scale,0.f,0.f,0.f));
    UpgradeFlyout->SetRenderTransformPivot(FVector2D(1.f,.5f));
    auto* FlyStack=WidgetTree->ConstructWidget<UVerticalBox>();UpgradeFlyout->SetContent(FlyStack);
    FlyHeadSurf=WidgetTree->ConstructWidget<UBorder>();
    FlyHeadSurf->SetBrush(ColdSteelUI::RoundedBrush(ColdSteelUI::HeaderTint,ColdSteelUI::PanelRadius/Scale));
    FlyHeadSurf->SetPadding(FMargin(18/Scale,12/Scale));
    FlyStack->AddChildToVerticalBox(FlyHeadSurf);
    FlyHeadSize=WidgetTree->ConstructWidget<USizeBox>();FlyHeadSize->SetHeightOverride(36/Scale);FlyHeadSurf->SetContent(FlyHeadSize);
    auto* FlyHead=WidgetTree->ConstructWidget<UHorizontalBox>();FlyHeadSize->SetContent(FlyHead);
    if(auto* FTS=FlyHead->AddChildToHorizontalBox(Text(TEXT("工作台升级"),17.5f,ColdSteelUI::TextPrimary,false,true)))
    {   FTS->SetSize(FSlateChildSize(ESlateSizeRule::Fill));FTS->SetVerticalAlignment(VAlign_Center);   }
    auto* FlyClose=Action(TEXT("×"));
    StyledButtons.Add(FlyClose);FlyClose->OnClicked.AddDynamic(this,&ThisClass::HandleUpgradeClose);
    if(auto* CS=FlyHead->AddChildToHorizontalBox(FlyClose))CS->SetVerticalAlignment(VAlign_Center);
    // 三页签（v10：整行可选，名称 14（选中 Medium）＋Lv 12；选中样式＝配方行同款 ButtonHover 底＋Accent 细边）
    auto* FlyBody=WidgetTree->ConstructWidget<UVerticalBox>();
    if(auto* BS=FlyStack->AddChildToVerticalBox(FlyBody))
    {   BS->SetSize(FSlateChildSize(ESlateSizeRule::Fill));BS->SetPadding(FMargin(12/Scale,10/Scale,12/Scale,0));   }
    for(int32 A=0;A<3;++A)
    {
        auto* Surf=WidgetTree->ConstructWidget<UBorder>();
        Surf->SetBrush(ColdSteelUI::RoundedBrush(ColdSteelUI::StatusCard,ColdSteelUI::CardRadius/Scale,ColdSteelUI::Border,1.f/Scale));
        Surf->SetPadding(FMargin(12/Scale,8/Scale));
        if(auto* KS=FlyBody->AddChildToVerticalBox(Surf))KS->SetPadding(FMargin(0,0,0,6/Scale));
        auto* Tab=WidgetTree->ConstructWidget<UButton>();
        ColdSteelWorkbenchTheme::DisableButtonFocus(Tab);
        Tab->SetStyle(FButtonStyle()
            .SetNormal(ColdSteelUI::RoundedBrush(FLinearColor::Transparent,0,FLinearColor::Transparent,0))
            .SetHovered(ColdSteelUI::RoundedBrush(ColdSteelUI::ButtonHover,ColdSteelUI::CardRadius/Scale,FLinearColor::Transparent,0))
            .SetPressed(ColdSteelUI::RoundedBrush(ColdSteelUI::ButtonPressed,ColdSteelUI::CardRadius/Scale,FLinearColor::Transparent,0)));
        Surf->SetContent(Tab);
        auto* Content=WidgetTree->ConstructWidget<UHorizontalBox>();Tab->SetContent(Content);
        if(auto* CBS=Cast<UButtonSlot>(Content->Slot))   // UButtonSlot 默认居中收缩（配方行 2026-09-23 的坑）：铺满才撑得开 Fill
            {CBS->SetPadding(FMargin(0));CBS->SetHorizontalAlignment(HAlign_Fill);CBS->SetVerticalAlignment(VAlign_Center);}
        UpgTabs.Add(Tab);UpgTabSurfs.Add(Surf);
        auto* Name=Text(WorkbenchAxisNames[A],14,ColdSteelUI::TextPrimary,false,A==UpgSel);
        if(auto* NS=Content->AddChildToHorizontalBox(Name))
        {   NS->SetSize(FSlateChildSize(ESlateSizeRule::Fill));NS->SetVerticalAlignment(VAlign_Center);   }
        UpgTabNames.Add(Name);
        auto* Lv=Text(TEXT("Lv.—"),12,ColdSteelUI::TextSecondary,false,true);   // 占位读数：升级轴上线后＝"Lv.N / Max"
        Content->AddChildToHorizontalBox(Lv)->SetVerticalAlignment(VAlign_Center);
        UpgTabLv.Add(Lv);
        auto* Proxy=NewObject<UColdSteelWorkbenchRowProxy>(this);   // 点击代理（v10c：专用数组常驻引用，与行缓存分家）
        Proxy->Panel=this;Proxy->Axis=A;
        Tab->OnClicked.AddDynamic(Proxy,&UColdSteelWorkbenchRowProxy::AxisClicked);
        UpgProxies.Add(Proxy);
    }
    // —— 详情带（v10）：字号吃正式规则 §4 四档——分区标题 16／正文 14／数值 16 NumberFont／辅助 12。——
    FlyDetail=WidgetTree->ConstructWidget<UBorder>();
    FlyDetail->SetBrush(ColdSteelUI::RoundedBrush(ColdSteelUI::StatusCard,ColdSteelUI::CardRadius/Scale,ColdSteelUI::Border,1.f/Scale));
    FlyDetail->SetPadding(FMargin(12/Scale));
    if(auto* DS=FlyStack->AddChildToVerticalBox(FlyDetail))DS->SetPadding(FMargin(12/Scale,2/Scale,12/Scale,0));
    auto* DCol=WidgetTree->ConstructWidget<UVerticalBox>();FlyDetail->SetContent(DCol);
    auto* DHead=WidgetTree->ConstructWidget<UHorizontalBox>();DCol->AddChildToVerticalBox(DHead);
    FlyDetailName=Text(WorkbenchAxisNames[0],16,ColdSteelUI::TextPrimary,false,true);
    DHead->AddChildToHorizontalBox(FlyDetailName)->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
    FlyDetailLv=Text(TEXT("Lv.—"),12,ColdSteelUI::TextSecondary,false,true);
    DHead->AddChildToHorizontalBox(FlyDetailLv)->SetVerticalAlignment(VAlign_Center);
    FlyRuleSize=WidgetTree->ConstructWidget<USizeBox>();FlyRuleSize->SetHeightOverride(1.f/Scale);
    if(auto* RS=DCol->AddChildToVerticalBox(FlyRuleSize))RS->SetPadding(FMargin(0,8/Scale,0,6/Scale));
    auto* Rule=WidgetTree->ConstructWidget<UImage>();
    Rule->SetBrush(ColdSteelUI::RoundedBrush(ColdSteelUI::Border,0.f));FlyRuleSize->SetContent(Rule);   // §4 细线分区
    DCol->AddChildToVerticalBox(Text(TEXT("升级效果"),12,ColdSteelUI::TextTertiary));
    FlyFx=Text(TEXT("效果数值后续设计"),16,ColdSteelUI::TextSecondary,true,false);   // 上线后＝"30 分钟 → 40 分钟"类
    if(auto* XS=DCol->AddChildToVerticalBox(FlyFx))XS->SetPadding(FMargin(0,2/Scale,0,8/Scale));
    DCol->AddChildToVerticalBox(Text(TEXT("所需材料"),12,ColdSteelUI::TextTertiary));
    FlyMatRow=WidgetTree->ConstructWidget<UHorizontalBox>();
    if(auto* MS=DCol->AddChildToVerticalBox(FlyMatRow))MS->SetPadding(FMargin(0,2/Scale,0,0));
    FlyMatIconSize=WidgetTree->ConstructWidget<USizeBox>();
    FlyMatIconSize->SetWidthOverride(44/Scale);FlyMatIconSize->SetHeightOverride(26/Scale);
    FlyMatIcon=WidgetTree->ConstructWidget<UImage>();
    FlyMatIconSize->SetContent(ColdSteelWorkbenchTheme::WrapNaturalIcon(WidgetTree,FlyMatIcon));
    FlyMatIcon->SetVisibility(ESlateVisibility::Collapsed);
    FlyMatRow->AddChildToHorizontalBox(FlyMatIconSize)->SetVerticalAlignment(VAlign_Center);
    if(auto* NS=FlyMatRow->AddChildToHorizontalBox(Text(TEXT("材料"),14,ColdSteelUI::TextPrimary,false,true)))
    {   NS->SetPadding(FMargin(8/Scale,0,0,0));NS->SetVerticalAlignment(VAlign_Center);   }
    FlyMatValue=Text(TEXT("×—"),15,ColdSteelUI::TextPrimary,true,true);
    if(auto* VS=FlyMatRow->AddChildToHorizontalBox(FlyMatValue))
    {   VS->SetPadding(FMargin(8/Scale,0,0,0));VS->SetVerticalAlignment(VAlign_Center);   }
    FlyMatOwned=Text(TEXT(""),12.5f,ColdSteelUI::TextSecondary,true,false,false);
    FlyMatOwned->SetJustification(ETextJustify::Right);
    if(auto* OS=FlyMatRow->AddChildToHorizontalBox(FlyMatOwned))
    {   OS->SetSize(FSlateChildSize(ESlateSizeRule::Fill));OS->SetHorizontalAlignment(HAlign_Fill);OS->SetPadding(FMargin(8/Scale,0,0,0));OS->SetVerticalAlignment(VAlign_Center);   }
    FlyMatRow->SetVisibility(ESlateVisibility::Collapsed);   // 占位期材料行不显——上线后随选中轴数据开
    FlyNoMat=Text(TEXT("升级内容与消耗后续设计"),12,ColdSteelUI::TextTertiary);
    DCol->AddChildToVerticalBox(FlyNoMat);
    FlyBtnSize=WidgetTree->ConstructWidget<USizeBox>();FlyBtnSize->SetHeightOverride(ColdSteelUI::ActionHeight/Scale);
    if(auto* SS=DCol->AddChildToVerticalBox(FlyBtnSize))SS->SetPadding(FMargin(0,10/Scale,0,0));
    FlyBtn=Action(TEXT("升级"));FlyBtn->OnClicked.AddDynamic(this,&ThisClass::HandleUpgradeClicked);
    FlyBtnText=Cast<UTextBlock>(FlyBtn->GetContent());
    FlyBtn->SetIsEnabled(false);   // 工作台升级事务后续设计
    FlyBtnSize->SetContent(FlyBtn);
    if(auto* NS=FlyStack->AddChildToVerticalBox(Text(TEXT("升级只对这台工作台生效 · 升级轴与数值后续设计"),12,ColdSteelUI::TextTertiary,false,false,true)))
        NS->SetPadding(FMargin(12/Scale,0,12/Scale,10/Scale));   // Body 占 Fill，说明行自然垫底＝面板页脚同一位置语义
    UpgradeFlyout->SetVisibility(ESlateVisibility::Collapsed);
    UpdateScale();
}

