#include "ColdSteelFlourMillingWidget.h"
#include "ColdSteelHUDWidget.h"
#include "ColdSteelInventoryTypes.h"
#include "ColdSteelScrollBar.h"
#include "ColdSteelSmeltingPresentation.h"
#include "ColdSteelStatusModel.h"
#include "ColdSteelUIAudio.h"
#include "ColdSteelUIStyle.h"
#include "GunsmithUIStyle.h"
#include "../Building/FlourMillingSystem.h"
#include "Blueprint/WidgetTree.h"
#include "Components/BackgroundBlur.h"
#include "Components/Border.h"
#include "Components/Button.h"
#include "Components/ButtonSlot.h"
#include "Components/CanvasPanel.h"
#include "Components/CanvasPanelSlot.h"
#include "Components/GridPanel.h"
#include "Components/GridSlot.h"
#include "Components/HorizontalBox.h"
#include "Components/HorizontalBoxSlot.h"
#include "Components/Image.h"
#include "Components/Overlay.h"
#include "Components/OverlaySlot.h"
#include "Components/ProgressBar.h"
#include "Components/ScaleBox.h"
#include "Components/ScrollBox.h"
#include "Components/SizeBox.h"
#include "Components/TextBlock.h"
#include "Components/VerticalBox.h"
#include "Components/VerticalBoxSlot.h"
#include "Engine/GameInstance.h"
#include "Engine/Texture2D.h"
#include "ImageUtils.h"
#include "Misc/Paths.h"

void UColdSteelFlourMillingWidget::Configure(UColdSteelHUDWidget* Owner)
{
    HUD = Owner;
}

UTextBlock* UColdSteelFlourMillingWidget::Text(const FString& Caption, float Pixels, const FLinearColor& Color,
                                               bool Numeric, bool Medium, bool bWrap)
{
    auto* Label = WidgetTree->ConstructWidget<UTextBlock>();
    Label->SetText(FText::FromString(Caption));
    Label->SetColorAndOpacity(Color);
    Label->SetFont(Numeric ? GunsmithUI::NumberFont(Pixels / Scale, Medium) : GunsmithUI::TextFont(Pixels / Scale, Medium));
    if (bWrap) Label->SetAutoWrapText(true);
    Label->SetVisibility(ESlateVisibility::HitTestInvisible);
    Labels.Add({ Label, Pixels, Numeric, Medium });
    return Label;
}

UButton* UColdSteelFlourMillingWidget::Button(const FString& Caption, UTextBlock*& OutLabel)
{
    auto* B = WidgetTree->ConstructWidget<UButton>();
    OutLabel = Text(Caption, 14, ColdSteelUI::TextPrimary, false, true);
    OutLabel->SetJustification(ETextJustify::Center);
    OutLabel->SetAutoWrapText(false);
    OutLabel->SetWrapTextAt(0);
    B->SetContent(OutLabel);
    if (auto* BtnSlot = Cast<UButtonSlot>(OutLabel->Slot))
    {
        BtnSlot->SetHorizontalAlignment(HAlign_Fill);
        BtnSlot->SetVerticalAlignment(VAlign_Center);
    }
    Buttons.Add(B);
    return B;
}

UVerticalBox* UColdSteelFlourMillingWidget::Card(UVerticalBox* Parent)
{
    auto* Border = WidgetTree->ConstructWidget<UBorder>();
    Cards.Add(Border);
    Space(Parent->AddChildToVerticalBox(Border), FMargin(0, 0, 0, 8));
    auto* Column = WidgetTree->ConstructWidget<UVerticalBox>();
    Border->SetContent(Column);
    return Column;
}

void UColdSteelFlourMillingWidget::Space(UVerticalBoxSlot* RowSlot, FMargin RowPadding)
{
    RowSpacings.Add({ RowSlot, RowPadding });
}

void UColdSteelFlourMillingWidget::AddMaterialCell(UWidget* Widget, int32 Row, int32 Column)
{
    auto* CellSlot = MaterialGrid->AddChildToGrid(Widget, Row, Column);
    CellSlot->SetHorizontalAlignment(Column == 0 ? HAlign_Fill : HAlign_Right);
    CellSlot->SetVerticalAlignment(VAlign_Center);
    const float S = Scale > 0.f ? Scale : 1.f;
    CellSlot->SetPadding(FMargin(Column == 0 ? 0.f : 12.f / S, 4.f / S, 0.f, 4.f / S));
    MaterialCellSlots.Add(CellSlot);
}

void UColdSteelFlourMillingWidget::AddPreviewRow(int32 Row, const FString& Label, const FString& Value)
{
    const float S = Scale > 0.f ? Scale : 1.f;
    auto* L = Text(Label, 12, ColdSteelUI::TextSecondary, false, false, true);
    auto* V = Text(Value, 12, ColdSteelUI::TextPrimary, false, true, true);
    V->SetJustification(ETextJustify::Right);
    auto* LS = PreviewParameterGrid->AddChildToGrid(L, Row, 0);
    LS->SetHorizontalAlignment(HAlign_Fill);
    LS->SetVerticalAlignment(VAlign_Center);
    LS->SetPadding(FMargin(0.f, 5.f / S, 0.f, 5.f / S));
    PreviewCellSlots.Add(LS);
    auto* VS = PreviewParameterGrid->AddChildToGrid(V, Row, 1);
    VS->SetHorizontalAlignment(HAlign_Right);
    VS->SetVerticalAlignment(VAlign_Center);
    VS->SetPadding(FMargin(12.f / S, 5.f / S, 0.f, 5.f / S));
    PreviewCellSlots.Add(VS);
}

void UColdSteelFlourMillingWidget::NativeOnInitialized()
{
    Super::NativeOnInitialized();
    SetIsFocusable(true);
    Scale = ColdSteelUI::PixelScale(this);
    if (UGameInstance* GI = GetGameInstance())
    {
        Model = GI->GetSubsystem<UColdSteelStatusModel>();
        MillSystem = GI->GetSubsystem<UFlourMillingSystem>();
    }

    // Workbench-template 3-layer Cold-Steel glass shell: Border -> UBackgroundBlur -> GlassTint -> Stack
    ShellOutline = WidgetTree->ConstructWidget<UBorder>();
    WidgetTree->RootWidget = ShellOutline;
    ShellOutline->SetBrush(ColdSteelUI::RoundedBrush(FLinearColor::Transparent, ColdSteelUI::PanelRadius / Scale, GunsmithUI::Edge, 1.f / Scale));
    ShellOutline->SetPadding(FMargin(1.f / Scale));

    Blur = WidgetTree->ConstructWidget<UBackgroundBlur>();
    Blur->SetBlurStrength(ColdSteelUI::GlassBlurStrength);
    Blur->SetOverrideAutoRadiusCalculation(true);
    Blur->SetBlurRadius(ColdSteelUI::GlassBlurRadius);
    Blur->SetCornerRadius(FVector4(10, 10, 10, 10) / Scale);
    Blur->SetLowQualityFallbackBrush(ColdSteelUI::RoundedBrush(ColdSteelUI::GlassFallback, ColdSteelUI::PanelRadius / Scale));
    ShellOutline->SetContent(Blur);

    Shell = WidgetTree->ConstructWidget<UBorder>();
    Shell->SetBrush(ColdSteelUI::RoundedBrush(ColdSteelUI::GlassTint, ColdSteelUI::PanelRadius / Scale));
    Shell->SetPadding(FMargin(0));
    Blur->SetContent(Shell);

    auto* Stack = WidgetTree->ConstructWidget<UVerticalBox>();
    Shell->SetContent(Stack);

    // —— 顶栏（工作台标准模板：HeaderTint + 20px Medium 标题 + 36px × 按钮）——
    HeaderSurface = WidgetTree->ConstructWidget<UBorder>();
    HeaderSurface->SetBrush(ColdSteelUI::RoundedBrush(ColdSteelUI::HeaderTint, ColdSteelUI::PanelRadius / Scale));
    Stack->AddChildToVerticalBox(HeaderSurface);
    HeaderSize = WidgetTree->ConstructWidget<USizeBox>();
    HeaderSurface->SetContent(HeaderSize);
    auto* Heading = WidgetTree->ConstructWidget<UHorizontalBox>();
    HeaderSize->SetContent(Heading);

    auto* TitleLabel = Text(TEXT("制作 · 风车磨坊"), 20, ColdSteelUI::TextPrimary, false, true);
    auto* TitleSlot = Heading->AddChildToHorizontalBox(TitleLabel);
    TitleSlot->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
    TitleSlot->SetVerticalAlignment(VAlign_Center);

    UTextBlock* CloseLabel = nullptr;
    auto* PanelClose = Button(TEXT("×"), CloseLabel);
    PanelClose->OnClicked.AddDynamic(this, &ThisClass::HandleClose);
    CloseSize = WidgetTree->ConstructWidget<USizeBox>();
    CloseSize->SetContent(PanelClose);
    ButtonSizes.Add(CloseSize);
    Heading->AddChildToHorizontalBox(CloseSize)->SetVerticalAlignment(VAlign_Center);

    // —— 中段滚动区（工作台标准模板：Gold ScrollBox + Body 12px 内距 + StatusCard 列）——
    Scroll = WidgetTree->ConstructWidget<UColdSteelScrollBox>();
    Scroll->SetConsumeMouseWheel(EConsumeMouseWheel::Always);
    ColdSteelUI::ConfigureGoldScrollBox(Scroll, 6.f / Scale);
    auto* ScrollSlot = Stack->AddChildToVerticalBox(Scroll);
    ScrollSlot->SetSize(FSlateChildSize(ESlateSizeRule::Fill));

    Body = WidgetTree->ConstructWidget<UBorder>();
    Body->SetBrushColor(FLinearColor::Transparent);
    Scroll->AddChild(Body);
    auto* CardColumn = WidgetTree->ConstructWidget<UVerticalBox>();
    Body->SetContent(CardColumn);

    // =========================================================================
    // 卡片 1：磨粉进度卡（严格复刻高炉冶炼 JobCard + 12px 四色渐变进度条 + 光环 Showcase）
    // =========================================================================
    auto* JobCardCol = Card(CardColumn);
    auto* JobHeader = WidgetTree->ConstructWidget<UHorizontalBox>();
    Space(JobCardCol->AddChildToVerticalBox(JobHeader), FMargin(0, 0, 0, 6));

    JobIconSize = WidgetTree->ConstructWidget<USizeBox>();
    JobIconSize->SetWidthOverride(28.f / Scale);
    JobIconSize->SetHeightOverride(28.f / Scale);
    JobHeader->AddChildToHorizontalBox(JobIconSize)->SetVerticalAlignment(VAlign_Center);
    JobIcon = WidgetTree->ConstructWidget<UImage>();
    JobIcon->SetVisibility(ESlateVisibility::Collapsed);
    JobIconSize->SetContent(JobIcon);

    JobTitle = Text(TEXT("磨坊空闲"), 16, ColdSteelUI::TextTertiary, false, true);
    auto* JobTitleSlot = JobHeader->AddChildToHorizontalBox(JobTitle);
    JobTitleSlot->SetPadding(FMargin(10.f / Scale, 0.f, 0.f, 0.f));
    JobTitleSlot->SetVerticalAlignment(VAlign_Center);

    JobDetail = Text(TEXT("小麦 ×10 → 面粉 ×1 · 游戏时间 12 小时"), 12, ColdSteelUI::TextTertiary, false, false, true);
    Space(JobCardCol->AddChildToVerticalBox(JobDetail), FMargin(0, 0, 0, 8));

    auto* ProgressCaption = Text(TEXT("磨粉进度"), 12, ColdSteelUI::TextTertiary);
    Space(JobCardCol->AddChildToVerticalBox(ProgressCaption), FMargin(0, 0, 0, 4));

    BarSize = WidgetTree->ConstructWidget<USizeBox>();
    BarSize->SetHeightOverride(12.f / Scale);
    Space(JobCardCol->AddChildToVerticalBox(BarSize), FMargin(0, 0, 0, 6));

    MillOverlay = WidgetTree->ConstructWidget<UOverlay>();
    MillOverlay->SetVisibility(ESlateVisibility::HitTestInvisible);
    BarSize->SetContent(MillOverlay);

    MillBar = WidgetTree->ConstructWidget<UProgressBar>();
    {
        FProgressBarStyle BarStyle;
        BarStyle.SetBackgroundImage(ColdSteelUI::RoundedBrush(ColdSteelUI::Content, 6.f / Scale, FLinearColor::Transparent, 0));
        BarStyle.SetFillImage(ColdSteelUI::RoundedBrush(FLinearColor::White, 6.f / Scale, FLinearColor::Transparent, 0));
        MillBar->SetWidgetStyle(BarStyle);
    }
    MillBar->SetFillColorAndOpacity(ColdSteelSmeltingPresentation::SmeltingProgressColor(0.f));
    MillBar->SetPercent(0.f);
    MillBar->SetVisibility(ESlateVisibility::HitTestInvisible);
    if (auto* BarOvSlot = MillOverlay->AddChildToOverlay(MillBar))
    {
        BarOvSlot->SetHorizontalAlignment(HAlign_Fill);
        BarOvSlot->SetVerticalAlignment(VAlign_Fill);
    }

    MillCanvas = WidgetTree->ConstructWidget<UCanvasPanel>();
    MillCanvas->SetVisibility(ESlateVisibility::HitTestInvisible);
    if (auto* CvSlot = MillOverlay->AddChildToOverlay(MillCanvas))
    {
        CvSlot->SetHorizontalAlignment(HAlign_Fill);
        CvSlot->SetVerticalAlignment(VAlign_Fill);
    }

    Head = WidgetTree->ConstructWidget<UImage>();
    Head->SetBrush(ColdSteelUI::RoundedBrush(FLinearColor::White, 3.f / Scale, FLinearColor::Transparent, 0));
    Head->SetColorAndOpacity(FLinearColor(1, 1, 1, 0));
    Head->SetVisibility(ESlateVisibility::Collapsed);
    if (auto* HS = MillCanvas->AddChildToCanvas(Head)) HS->SetSize(FVector2D(7.f / Scale, 12.f / Scale));

    auto MakeBand = [&](float Alpha) -> UImage*
    {
        auto* B = WidgetTree->ConstructWidget<UImage>();
        B->SetBrush(ColdSteelUI::RoundedBrush(FLinearColor::White, 3.f / Scale, FLinearColor::Transparent, 0));
        B->SetColorAndOpacity(FLinearColor(1, 1, 1, Alpha));
        B->SetVisibility(ESlateVisibility::Collapsed);
        MillCanvas->AddChildToCanvas(B);
        return B;
    };
    SweepA = MakeBand(.06f);
    SweepB = MakeBand(.16f);
    SweepC = MakeBand(.06f);
    FlashBand = MakeBand(0.f);
    HeadGlow = MakeBand(0.f);

    for (int32 i = 0; i < 3; ++i)
    {
        auto* Tick = WidgetTree->ConstructWidget<UImage>();
        Tick->SetBrush(ColdSteelUI::RoundedBrush(FLinearColor::White, 0.f, FLinearColor::Transparent, 0));
        Tick->SetColorAndOpacity(FLinearColor(1, 1, 1, .10f));
        Tick->SetVisibility(ESlateVisibility::HitTestInvisible);
        MillCanvas->AddChildToCanvas(Tick);
        BarTicks.Add(Tick);
    }

    JobTime = Text(TEXT("待投料磨粉 · 风力石磨就绪"), 12, ColdSteelUI::TextTertiary, true);
    Space(JobCardCol->AddChildToVerticalBox(JobTime), FMargin(0, 0, 0, 8));

    // 高炉同款视觉展示带 Showcase（磨粉中 / 待领取时亮起：48px 小麦 → 48px 光环面粉）
    Showcase = WidgetTree->ConstructWidget<UBorder>();
    Showcase->SetBrush(ColdSteelUI::RoundedBrush(ColdSteelUI::Content, 8.f / Scale, ColdSteelUI::Border, 1.f / Scale));
    Showcase->SetPadding(FMargin(12.f / Scale, 10.f / Scale));
    Showcase->SetVisibility(ESlateVisibility::Collapsed);
    JobCardCol->AddChildToVerticalBox(Showcase);

    auto* ShowStack = WidgetTree->ConstructWidget<UVerticalBox>();
    Showcase->SetContent(ShowStack);
    auto* ShowRow = WidgetTree->ConstructWidget<UHorizontalBox>();
    auto* ShowRowSlot = ShowStack->AddChildToVerticalBox(ShowRow);
    ShowRowSlot->SetHorizontalAlignment(HAlign_Center);
    ShowRowSlot->SetPadding(FMargin(0, 0, 0, 6.f / Scale));

    ShowInSize = WidgetTree->ConstructWidget<USizeBox>();
    ShowInSize->SetWidthOverride(48.f / Scale);
    ShowInSize->SetHeightOverride(48.f / Scale);
    ShowRow->AddChildToHorizontalBox(ShowInSize)->SetVerticalAlignment(VAlign_Center);
    ShowInIcon = WidgetTree->ConstructWidget<UImage>();
    ShowInSize->SetContent(ShowInIcon);

    auto* ArrowLabel = Text(TEXT("→"), 18, ColdSteelUI::TextSecondary, false, true);
    auto* ArrowSlot = ShowRow->AddChildToHorizontalBox(ArrowLabel);
    ArrowSlot->SetPadding(FMargin(18.f / Scale, 0.f, 18.f / Scale, 0.f));
    ArrowSlot->SetVerticalAlignment(VAlign_Center);

    ShowRing = WidgetTree->ConstructWidget<UBorder>();
    ShowRing->SetBrush(ColdSteelUI::RoundedBrush(FLinearColor::Transparent, 12.f / Scale, ColdSteelUI::Warning, 1.5f / Scale));
    ShowRing->SetPadding(FMargin(5.f / Scale));
    ShowRow->AddChildToHorizontalBox(ShowRing)->SetVerticalAlignment(VAlign_Center);
    ShowOutSize = WidgetTree->ConstructWidget<USizeBox>();
    ShowOutSize->SetWidthOverride(48.f / Scale);
    ShowOutSize->SetHeightOverride(48.f / Scale);
    ShowRing->SetContent(ShowOutSize);
    ShowOutIcon = WidgetTree->ConstructWidget<UImage>();
    ShowOutSize->SetContent(ShowOutIcon);

    ShowCaption = Text(TEXT(""), 12, ColdSteelUI::TextSecondary, false, true);
    ShowCaption->SetJustification(ETextJustify::Center);
    ShowStack->AddChildToVerticalBox(ShowCaption)->SetHorizontalAlignment(HAlign_Center);

    // =========================================================================
    // 卡片 2：配方与所需材料卡（工作台标准模板：三列表 + 摘要三项数据）
    // =========================================================================
    auto* RecipeCard = Card(CardColumn);
    Space(RecipeCard->AddChildToVerticalBox(Text(TEXT("配方 · 磨粉"), 12, ColdSteelUI::TextTertiary)), FMargin(0, 0, 0, 4));
    RecipeTitle = Text(TEXT("面粉 ×1（每袋需 10 份小麦 · 游戏时间 12 小时）"), 16, ColdSteelUI::TextPrimary, false, true, true);
    Space(RecipeCard->AddChildToVerticalBox(RecipeTitle), FMargin(0, 0, 0, 8));

    Space(RecipeCard->AddChildToVerticalBox(Text(TEXT("所需材料"), 14, ColdSteelUI::TextPrimary, false, true)), FMargin(0, 0, 0, 4));
    Space(RecipeCard->AddChildToVerticalBox(Text(TEXT("材料来源 · 背包 + 主仓库"), 12, ColdSteelUI::TextTertiary)), FMargin(0, 0, 0, 4));

    MaterialGrid = WidgetTree->ConstructWidget<UGridPanel>();
    MaterialGrid->SetColumnFill(0, 1.f);
    Space(RecipeCard->AddChildToVerticalBox(MaterialGrid), FMargin(0, 0, 0, 10));

    auto* NameHdr = Text(TEXT("材料"), 12, ColdSteelUI::TextSecondary);
    auto* QtyHdr = Text(TEXT("持有 / 需要"), 12, ColdSteelUI::TextSecondary);
    auto* StateHdr = Text(TEXT("状态"), 12, ColdSteelUI::TextSecondary);
    for (auto* H : { NameHdr, QtyHdr, StateHdr }) H->SetAutoWrapText(false);
    AddMaterialCell(NameHdr, 0, 0);
    AddMaterialCell(QtyHdr, 0, 1);
    AddMaterialCell(StateHdr, 0, 2);

    auto* WheatName = Text(TEXT("小麦"), 14, ColdSteelUI::TextPrimary, false, false, true);
    auto* AmtBox = WidgetTree->ConstructWidget<UHorizontalBox>();
    WheatOwnedText = Text(TEXT("0"), 14, ColdSteelUI::TextPrimary, true);
    auto* SepText = Text(TEXT(" / "), 14, ColdSteelUI::TextSecondary, true);
    WheatNeedText = Text(TEXT("10"), 14, ColdSteelUI::TextSecondary, true);
    for (auto* N : { WheatOwnedText.Get(), SepText, WheatNeedText.Get() })
    {
        N->SetAutoWrapText(false);
        N->SetJustification(ETextJustify::Right);
        AmtBox->AddChildToHorizontalBox(N)->SetVerticalAlignment(VAlign_Center);
    }
    WheatStateText = Text(TEXT("—"), 14, ColdSteelUI::TextPrimary);
    WheatStateText->SetAutoWrapText(false);
    WheatStateText->SetJustification(ETextJustify::Right);
    AddMaterialCell(WheatName, 1, 0);
    AddMaterialCell(AmtBox, 1, 1);
    AddMaterialCell(WheatStateText, 1, 2);

    // 工作台同款三列 KPI 摘要行
    auto* Summary = WidgetTree->ConstructWidget<UHorizontalBox>();
    Space(RecipeCard->AddChildToVerticalBox(Summary), FMargin(0, 0, 0, 6));
    auto AddStatCol = [&](const TCHAR* Caption) -> UTextBlock*
    {
        auto* Col = WidgetTree->ConstructWidget<UVerticalBox>();
        Summary->AddChildToHorizontalBox(Col)->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
        auto* Val = Text(TEXT("0"), 16, ColdSteelUI::TextPrimary, true);
        Space(Col->AddChildToVerticalBox(Val), FMargin(0, 0, 0, 4));
        Col->AddChildToVerticalBox(Text(Caption, 12, ColdSteelUI::TextSecondary, false, false, true));
        return Val;
    };
    StatAffordable = AddStatCol(TEXT("材料可磨 / 袋"));
    StatBatch = AddStatCol(TEXT("本次磨制 / 袋"));
    StatDuration = AddStatCol(TEXT("预计耗时 / 游戏小时"));

    RecipeCard->AddChildToVerticalBox(Text(TEXT("风车石磨单批最多投入 20 袋；磨制期间无需看守，可随时离开。"), 12, ColdSteelUI::TextTertiary, false, false, true));

    // =========================================================================
    // 卡片 3：成品预览 · 参数（工作台标准模板：左等比成品图标 + 右双列参数卡）
    // =========================================================================
    Space(CardColumn->AddChildToVerticalBox(Text(TEXT("成品预览 · 参数"), 14, ColdSteelUI::TextPrimary, false, true)), FMargin(0, 4, 0, 8));
    BoardSize = WidgetTree->ConstructWidget<USizeBox>();
    PreviewLayout = WidgetTree->ConstructWidget<UGridPanel>();
    BoardSize->SetContent(PreviewLayout);
    PreviewLayout->SetColumnFill(0, 1.f);
    PreviewLayout->SetColumnFill(1, 1.f);
    PreviewLayout->SetRowFill(0, 1.f);
    Space(CardColumn->AddChildToVerticalBox(BoardSize), FMargin(0, 0, 0, 8));

    auto* IconFrame = WidgetTree->ConstructWidget<UBorder>();
    Cards.Add(IconFrame);
    PreviewIconSlot = PreviewLayout->AddChildToGrid(IconFrame, 0, 0);
    PreviewIconSlot->SetHorizontalAlignment(HAlign_Fill);
    PreviewIconSlot->SetVerticalAlignment(VAlign_Fill);
    IconFrameSize = WidgetTree->ConstructWidget<USizeBox>();
    IconFrame->SetContent(IconFrameSize);
    auto* IconContent = WidgetTree->ConstructWidget<UVerticalBox>();
    IconFrameSize->SetContent(IconContent);
    IconScale = WidgetTree->ConstructWidget<UScaleBox>();
    IconScale->SetStretch(EStretch::ScaleToFit);
    IconContent->AddChildToVerticalBox(IconScale)->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
    PreviewIcon = WidgetTree->ConstructWidget<UImage>();
    PreviewIcon->SetVisibility(ESlateVisibility::Collapsed);
    IconScale->SetContent(PreviewIcon);
    PreviewEmpty = Text(TEXT("暂无物品图像"), 12, ColdSteelUI::TextTertiary, false, false, true);
    PreviewEmpty->SetJustification(ETextJustify::Center);
    IconContent->AddChildToVerticalBox(PreviewEmpty);

    auto* ParamCard = WidgetTree->ConstructWidget<UBorder>();
    Cards.Add(ParamCard);
    PreviewDetailsSlot = PreviewLayout->AddChildToGrid(ParamCard, 0, 1);
    PreviewDetailsSlot->SetHorizontalAlignment(HAlign_Fill);
    PreviewDetailsSlot->SetVerticalAlignment(VAlign_Fill);
    PreviewScroll = WidgetTree->ConstructWidget<UColdSteelScrollBox>();
    ColdSteelUI::ConfigureGoldScrollBox(PreviewScroll, 6.f / Scale);
    PreviewScroll->SetConsumeMouseWheel(EConsumeMouseWheel::WhenScrollingPossible);
    ParamCard->SetContent(PreviewScroll);

    auto* ParamCol = WidgetTree->ConstructWidget<UVerticalBox>();
    PreviewScroll->AddChild(ParamCol);
    Space(ParamCol->AddChildToVerticalBox(Text(TEXT("面粉"), 16, ColdSteelUI::TextPrimary, false, true, true)), FMargin(0, 0, 0, 4));
    Space(ParamCol->AddChildToVerticalBox(Text(TEXT("食材 · 石碾精磨粗麻袋装"), 12, ColdSteelUI::TextSecondary, false, false, true)), FMargin(0, 0, 0, 10));

    PreviewParameterGrid = WidgetTree->ConstructWidget<UGridPanel>();
    PreviewParameterGrid->SetColumnFill(0, 1.f);
    ParamCol->AddChildToVerticalBox(PreviewParameterGrid);
    AddPreviewRow(0, TEXT("磨制配方"), TEXT("10 份小麦 → 1 袋"));
    AddPreviewRow(1, TEXT("单袋耗时"), TEXT("游戏时间 12 小时"));
    AddPreviewRow(2, TEXT("背包占格"), TEXT("2 × 2 格"));
    AddPreviewRow(3, TEXT("单格堆叠"), TEXT("最多 10 袋"));
    AddPreviewRow(4, TEXT("物品用途"), TEXT("面食与烘焙核心食材"));

    Space(ParamCol->AddChildToVerticalBox(Text(TEXT("由林溪镇风车磨坊慢碾筛制，粉质细白蓬松，是后续面点与炊事烹饪的基础原料。"), 12, ColdSteelUI::TextTertiary, false, false, true)), FMargin(0, 10, 0, 0));

    // =========================================================================
    // 卡片 4：操作说明卡（工作台标准模板）
    // =========================================================================
    auto* Instructions = Card(CardColumn);
    Space(Instructions->AddChildToVerticalBox(Text(TEXT("操作说明"), 16, ColdSteelUI::TextPrimary, false, true)), FMargin(0, 0, 0, 8));
    Space(Instructions->AddChildToVerticalBox(Text(TEXT("调整份数后点击「开始磨粉」，投入小麦即由风车自动磨制，每袋需游戏时间 12 小时。"), 14, ColdSteelUI::TextPrimary, false, false, true)), FMargin(0, 0, 0, 8));
    Space(Instructions->AddChildToVerticalBox(Text(TEXT("优先消耗背包小麦，再使用主仓库；磨好后面粉暂存磨坊，随时可回风车管理员处领取（每袋占 2×2 格）。"), 12, ColdSteelUI::TextSecondary, false, false, true)), FMargin(0, 0, 0, 8));
    Instructions->AddChildToVerticalBox(Text(TEXT("Esc 或 × 关闭并返回交谈 · 游戏时间推进与休息均同步计入进度"), 12, ColdSteelUI::TextTertiary, false, false, true));

    // =========================================================================
    // 页脚带（工作台标准模板 HeaderTint + 批量步进 + 高炉同款 CollectGlow 领取按钮）
    // =========================================================================
    FooterBand = WidgetTree->ConstructWidget<UBorder>();
    FooterBand->SetBrushColor(ColdSteelUI::HeaderTint);
    Stack->AddChildToVerticalBox(FooterBand);
    auto* Foot = WidgetTree->ConstructWidget<UVerticalBox>();
    FooterBand->SetContent(Foot);

    StatusLine = Text(TEXT(""), 14, ColdSteelUI::TextSecondary, false, false, true);
    Space(Foot->AddChildToVerticalBox(StatusLine), FMargin(0, 0, 0, 8));
    StatusLine->SetVisibility(ESlateVisibility::Collapsed);

    ActionHint = Text(TEXT("投入 10 份小麦开始磨制 1 袋面粉"), 12, ColdSteelUI::TextSecondary, false, false, true);
    Space(Foot->AddChildToVerticalBox(ActionHint), FMargin(0, 0, 0, 8));

    BatchRow = WidgetTree->ConstructWidget<UHorizontalBox>();
    BatchRowSlot = Foot->AddChildToVerticalBox(BatchRow);
    BatchRowSlot->SetPadding(FMargin(0, 0, 0, 8.f / Scale));
    BatchRowSlot->SetHorizontalAlignment(HAlign_Center);

    auto MakeStepBtn = [&](const FString& Cap) -> UButton*
    {
        UTextBlock* Lbl = nullptr;
        auto* B = Button(Cap, Lbl);
        auto* SZ = WidgetTree->ConstructWidget<USizeBox>();
        SZ->SetWidthOverride(ColdSteelUI::ActionHeight / Scale);
        ButtonSizes.Add(SZ);
        SZ->SetContent(B);
        BatchRow->AddChildToHorizontalBox(SZ)->SetVerticalAlignment(VAlign_Center);
        return B;
    };
    BatchMinus = MakeStepBtn(TEXT("−"));
    BatchMinus->OnClicked.AddDynamic(this, &ThisClass::HandleBatchMinus);
    BatchText = Text(TEXT("1 袋"), 14, ColdSteelUI::TextPrimary, true);
    auto* BatchTextSlot = BatchRow->AddChildToHorizontalBox(BatchText);
    BatchTextSlot->SetPadding(FMargin(10.f / Scale, 0.f, 10.f / Scale, 0.f));
    BatchTextSlot->SetHorizontalAlignment(HAlign_Center);
    BatchTextSlot->SetVerticalAlignment(VAlign_Center);
    BatchPlus = MakeStepBtn(TEXT("+"));
    BatchPlus->OnClicked.AddDynamic(this, &ThisClass::HandleBatchPlus);

    StartSize = WidgetTree->ConstructWidget<USizeBox>();
    StartSize->SetHeightOverride(ColdSteelUI::ActionHeight / Scale);
    Foot->AddChildToVerticalBox(StartSize);
    UTextBlock* StartLbl = nullptr;
    StartButton = Button(TEXT("开始磨粉 ×1"), StartLbl);
    StartButtonLabel = StartLbl;
    StartButton->OnClicked.AddDynamic(this, &ThisClass::HandleStart);
    StartSize->SetContent(StartButton);

    CollectGlow = WidgetTree->ConstructWidget<UBorder>();
    CollectGlow->SetPadding(FMargin(2.f / Scale));
    CollectGlow->SetBrush(ColdSteelUI::RoundedBrush(FLinearColor::Transparent, (ColdSteelUI::ButtonRadius + 2.f) / Scale, ColdSteelUI::Success, 1.5f / Scale));
    CollectGlow->SetVisibility(ESlateVisibility::Collapsed);
    Foot->AddChildToVerticalBox(CollectGlow);
    CollectSize = WidgetTree->ConstructWidget<USizeBox>();
    CollectSize->SetHeightOverride(ColdSteelUI::ActionHeight / Scale);
    CollectGlow->SetContent(CollectSize);
    UTextBlock* CollectLbl = nullptr;
    CollectButton = Button(TEXT("取出面粉"), CollectLbl);
    CollectButtonLabel = CollectLbl;
    CollectButton->OnClicked.AddDynamic(this, &ThisClass::HandleCollect);
    CollectSize->SetContent(CollectButton);

    UpdateScale();
}

void UColdSteelFlourMillingWidget::NativeConstruct()
{
    Super::NativeConstruct();
    if (Model && !ModelChangedHandle.IsValid())
    {
        ModelChangedHandle = Model->OnChanged.AddUObject(this, &ThisClass::HandleModelChanged);
    }
    if (MillSystem && !NetResultHandle.IsValid())
    {
        NetResultHandle = MillSystem->OnNetworkResult.AddUObject(this, &ThisClass::HandleNetworkResult);
    }
    RefreshAll();
}

void UColdSteelFlourMillingWidget::NativeDestruct()
{
    if (Model && ModelChangedHandle.IsValid())
    {
        Model->OnChanged.Remove(ModelChangedHandle);
        ModelChangedHandle.Reset();
    }
    if (MillSystem && NetResultHandle.IsValid())
    {
        MillSystem->OnNetworkResult.Remove(NetResultHandle);
        NetResultHandle.Reset();
    }
    Super::NativeDestruct();
}

void UColdSteelFlourMillingWidget::OpenForKeeper(AActor* Keeper)
{
    MillKeeper = Keeper;
    Batch = 1;
    bInputReady = false;
    bWasDone = MillSystem ? MillSystem->IsJobComplete(Model) : false;
    FlashT = -1.f;
    SetStatus(FString());
    RefreshAll();
}

void UColdSteelFlourMillingWidget::SetLayoutWidth(float PixelsX)
{
    if (FMath::IsNearlyEqual(LayoutWidth, PixelsX, 0.5f)) return;
    LayoutWidth = FMath::Max(280.f, PixelsX);
    UpdatePreviewLayout();
}

void UColdSteelFlourMillingWidget::UpdateScale()
{
    Scale = FMath::Max(0.25f, ColdSteelUI::PixelScale(this));
    if (ShellOutline)
    {
        ShellOutline->SetBrush(ColdSteelUI::RoundedBrush(FLinearColor::Transparent, ColdSteelUI::PanelRadius / Scale, ColdSteelUI::Border, 1.f / Scale));
        ShellOutline->SetPadding(FMargin(1.f / Scale));
    }
    if (Shell) Shell->SetBrush(ColdSteelUI::RoundedBrush(ColdSteelUI::GlassTint, ColdSteelUI::PanelRadius / Scale));
    if (HeaderSurface)
    {
        HeaderSurface->SetBrush(ColdSteelUI::RoundedBrush(ColdSteelUI::HeaderTint, ColdSteelUI::PanelRadius / Scale));
        HeaderSurface->SetPadding(FMargin(18.f / Scale, 12.f / Scale));
    }
    if (HeaderSize) HeaderSize->SetHeightOverride(36.f / Scale);
    if (CloseSize) CloseSize->SetWidthOverride(ColdSteelUI::ActionHeight / Scale);
    if (Blur)
    {
        Blur->SetCornerRadius(FVector4(10, 10, 10, 10) / Scale);
        Blur->SetLowQualityFallbackBrush(ColdSteelUI::RoundedBrush(ColdSteelUI::GlassFallback, ColdSteelUI::PanelRadius / Scale));
    }
    if (Scroll)
    {
        Scroll->SetScrollbarThickness(FVector2D(6.f / Scale, 6.f / Scale));
        Scroll->SetScrollbarPadding(FMargin(4.f / Scale, 0.f, 0.f, 0.f));
    }
    if (PreviewScroll)
    {
        PreviewScroll->SetScrollbarThickness(FVector2D(6.f / Scale, 6.f / Scale));
        PreviewScroll->SetScrollbarPadding(FMargin(4.f / Scale, 0.f, 0.f, 0.f));
    }
    if (Body) Body->SetPadding(FMargin(12.f / Scale));
    if (FooterBand) FooterBand->SetPadding(FMargin(12.f / Scale));

    if (JobIconSize) { JobIconSize->SetWidthOverride(28.f / Scale); JobIconSize->SetHeightOverride(28.f / Scale); }
    if (BarSize) BarSize->SetHeightOverride(12.f / Scale);
    if (MillBar)
    {
        FProgressBarStyle BarStyle;
        BarStyle.SetBackgroundImage(ColdSteelUI::RoundedBrush(ColdSteelUI::Content, 6.f / Scale, FLinearColor::Transparent, 0));
        BarStyle.SetFillImage(ColdSteelUI::RoundedBrush(FLinearColor::White, 6.f / Scale, FLinearColor::Transparent, 0));
        MillBar->SetWidgetStyle(BarStyle);
    }
    if (Showcase)
    {
        Showcase->SetBrush(ColdSteelUI::RoundedBrush(ColdSteelUI::Content, 8.f / Scale, ColdSteelUI::Border, 1.f / Scale));
        Showcase->SetPadding(FMargin(12.f / Scale, 10.f / Scale));
    }
    if (ShowInSize) { ShowInSize->SetWidthOverride(48.f / Scale); ShowInSize->SetHeightOverride(48.f / Scale); }
    if (ShowOutSize) { ShowOutSize->SetWidthOverride(48.f / Scale); ShowOutSize->SetHeightOverride(48.f / Scale); }
    if (ShowRing) ShowRing->SetPadding(FMargin(5.f / Scale));

    if (BatchRowSlot)
    {
        BatchRowSlot->SetPadding(FMargin(0, 0, 0, 8.f / Scale));
        BatchRowSlot->SetHorizontalAlignment(HAlign_Center);
    }
    if (BatchText)
    {
        if (auto* TS = Cast<UHorizontalBoxSlot>(BatchText->Slot))
            TS->SetPadding(FMargin(10.f / Scale, 0.f, 10.f / Scale, 0.f));
    }
    for (auto* B : { BatchMinus.Get(), BatchPlus.Get() })
    {
        if (B) if (auto* SZ = Cast<USizeBox>(B->GetParent()))
        {
            SZ->SetWidthOverride(ColdSteelUI::ActionHeight / Scale);
            SZ->SetHeightOverride(ColdSteelUI::ActionHeight / Scale);
        }
    }
    if (StartSize) StartSize->SetHeightOverride(ColdSteelUI::ActionHeight / Scale);
    if (CollectSize) CollectSize->SetHeightOverride(ColdSteelUI::ActionHeight / Scale);
    if (CollectGlow)
    {
        CollectGlow->SetPadding(FMargin(2.f / Scale));
        CollectGlow->SetBrush(ColdSteelUI::RoundedBrush(FLinearColor::Transparent, (ColdSteelUI::ButtonRadius + 2.f) / Scale, ColdSteelUI::Success, 1.5f / Scale));
    }

    for (const auto& Weak : Buttons)
    {
        if (auto* B = Weak.Get())
        {
            B->SetStyle(ColdSteelUI::ButtonStyle(Scale));
            if (auto* Content = B->GetContent())
                if (auto* ContentSlot = Cast<UButtonSlot>(Content->Slot))
                    ContentSlot->SetPadding(FMargin(12.f / Scale, 4.f / Scale));
        }
    }
    for (const auto& W : ButtonSizes)
        if (auto* S = W.Get()) S->SetHeightOverride(ColdSteelUI::ActionHeight / Scale);
    for (const auto& C : Cards)
        if (auto* Border = C.Get())
        {
            Border->SetBrush(ColdSteelUI::RoundedBrush(ColdSteelUI::StatusCard, ColdSteelUI::CardRadius / Scale, ColdSteelUI::Border, 1.f / Scale));
            Border->SetPadding(FMargin(12.f / Scale));
        }
    for (const auto& Row : RowSpacings)
        if (auto* RS = Row.Slot.Get()) RS->SetPadding(Row.Padding * (1.f / Scale));
    for (const auto& MC : MaterialCellSlots)
        if (auto* S = MC.Get()) S->SetPadding(FMargin(S->GetColumn() == 0 ? 0.f : 12.f / Scale, 4.f / Scale, 0.f, 4.f / Scale));
    for (const auto& PC : PreviewCellSlots)
        if (auto* S = PC.Get()) S->SetPadding(FMargin(S->GetColumn() == 0 ? 0.f : 12.f / Scale, 5.f / Scale, 0.f, 5.f / Scale));
    for (const auto& L : Labels)
        if (auto* Label = L.Widget.Get())
            Label->SetFont(L.Numeric ? GunsmithUI::NumberFont(L.Pixels / Scale, L.Medium) : GunsmithUI::TextFont(L.Pixels / Scale, L.Medium));

    UpdatePreviewLayout();
    RefreshAll();
}

void UColdSteelFlourMillingWidget::UpdatePreviewLayout()
{
    if (!BoardSize || !PreviewIconSlot || !PreviewDetailsSlot) return;
    const float S = FMath::Max(0.25f, Scale);
    const float InnerW = FMath::Max(260.f, LayoutWidth - 24.f);
    const float CardH = FMath::Clamp(InnerW * 0.42f, 200.f, 260.f);
    BoardSize->SetHeightOverride(CardH / S);
    PreviewIconSlot->SetPadding(FMargin(0.f, 0.f, 4.f / S, 0.f));
    PreviewDetailsSlot->SetPadding(FMargin(4.f / S, 0.f, 0.f, 0.f));
    if (IconFrameSize) IconFrameSize->SetHeightOverride((CardH - 24.f) / S);
}

void UColdSteelFlourMillingWidget::NativeTick(const FGeometry& MyGeometry, float InDeltaTime)
{
    Super::NativeTick(MyGeometry, InDeltaTime);
    const float CurrentScale = ColdSteelUI::PixelScale(this);
    if (!FMath::IsNearlyEqual(CurrentScale, Scale, 0.001f))
    {
        UpdateScale();
    }

    // Live-sample world game clock every 0.25s while active so remaining game hours & progress bar glide seamlessly
    if (MillSystem && GetVisibility() != ESlateVisibility::Collapsed)
    {
        RefreshAccum += InDeltaTime;
        if (RefreshAccum >= 0.25f)
        {
            RefreshAccum = 0.f;
            if (MillSystem->HasActiveJob(Model))
            {
                RefreshAll();
            }
        }
        AnimateProgress(InDeltaTime);
    }
}

void UColdSteelFlourMillingWidget::RefreshAll()
{
    if (!MillSystem || !Model) return;

    const int64 HaveWheat = MillSystem->AvailableWheat(Model);
    const int64 MaxAff = MillSystem->MaxAffordableBatch(Model);
    Batch = FMath::Clamp<int64>(Batch, 1, FMath::Max<int64>(1, MaxAff));

    const FColdSteelFlourMillJob Job = MillSystem->CurrentJob(Model);
    const bool bActive = Job.bActive;
    const bool bDone = bActive && Job.bComplete;
    const bool bRunning = bActive && !bDone;
    const float Progress = bActive ? (bDone ? 1.f : FMath::Clamp(static_cast<float>(Job.ElapsedGameHours / FMath::Max(1e-4, Job.TotalGameHours)), 0.f, 1.f)) : 0.f;

    // Preview icon (flour.png)
    if (PreviewIcon)
    {
        if (const FSlateBrush* FlourBrush = IconFor(UFlourMillingSystem::FlourItemId()))
        {
            PreviewIcon->SetBrush(*FlourBrush);
            PreviewIcon->SetVisibility(ESlateVisibility::HitTestInvisible);
            if (PreviewEmpty) PreviewEmpty->SetVisibility(ESlateVisibility::Collapsed);
        }
        else
        {
            PreviewIcon->SetVisibility(ESlateVisibility::Collapsed);
            if (PreviewEmpty) PreviewEmpty->SetVisibility(ESlateVisibility::HitTestInvisible);
        }
    }

    // —— 卡片 1：磨粉进度卡（高炉冶炼格式）——
    const int64 DisplayBatch = bActive ? FMath::Max<int64>(1, Job.BatchCount) : Batch;
    const int64 DisplayWheat = DisplayBatch * UFlourMillingSystem::WheatPerBag;
    const int64 DisplayFlour = DisplayBatch * UFlourMillingSystem::FlourPerBag;
    const double DisplayTotalHours = bActive ? Job.TotalGameHours : (UFlourMillingSystem::HoursPerBag * static_cast<double>(DisplayBatch));

    AnimT = Progress;
    bMilling = bRunning;

    if (!bActive)
    {
        JobTitle->SetText(FText::FromString(TEXT("磨坊空闲")));
        JobTitle->SetColorAndOpacity(ColdSteelUI::TextTertiary);
        JobDetail->SetText(FText::FromString(FString::Printf(TEXT("小麦 ×%lld → 面粉 ×%lld · 游戏时间 %s"),
            DisplayWheat, DisplayFlour, *UFlourMillingSystem::FormatTotalGameHours(DisplayTotalHours))));
        JobDetail->SetColorAndOpacity(ColdSteelUI::TextTertiary);
        JobTime->SetText(FText::FromString(HaveWheat >= DisplayWheat ? TEXT("待投料磨粉 · 风力石磨就绪") : TEXT("小麦不足 · 请先收集小麦")));
        JobTime->SetColorAndOpacity(ColdSteelUI::TextTertiary);
        if (const FSlateBrush* WheatBrush = IconFor(UFlourMillingSystem::WheatItemId()))
        {
            JobIcon->SetBrush(*WheatBrush);
            JobIcon->SetVisibility(ESlateVisibility::Visible);
        }
        else JobIcon->SetVisibility(ESlateVisibility::Collapsed);
        Showcase->SetVisibility(ESlateVisibility::Collapsed);
        bWasDone = false;
    }
    else
    {
        JobTitle->SetText(FText::FromString(bDone ? TEXT("磨粉完成") : TEXT("磨粉中")));
        JobTitle->SetColorAndOpacity(bDone ? ColdSteelUI::Success : ColdSteelUI::TextPrimary);
        JobDetail->SetText(FText::FromString(FString::Printf(TEXT("小麦 ×%lld → 面粉 ×%lld · 游戏时间 %s"),
            DisplayWheat, DisplayFlour, *UFlourMillingSystem::FormatTotalGameHours(DisplayTotalHours))));
        JobDetail->SetColorAndOpacity(ColdSteelUI::TextSecondary);

        if (bDone)
        {
            JobTime->SetText(FText::FromString(TEXT("磨粉完成 · 等待取出")));
            JobTime->SetColorAndOpacity(ColdSteelUI::Success);
        }
        else
        {
            const double RemHours = FMath::Max(0.0, Job.TotalGameHours - Job.ElapsedGameHours);
            const int32 Pct = FMath::Clamp(FMath::FloorToInt(Progress * 100.f), 0, 99);
            JobTime->SetText(FText::FromString(FString::Printf(TEXT("剩余 %s（游戏时间） · %d%%"),
                *UFlourMillingSystem::FormatGameHours(RemHours), Pct)));
            JobTime->SetColorAndOpacity(ColdSteelUI::TextSecondary);
        }

        const FString HeaderIconId = bDone ? UFlourMillingSystem::FlourItemId() : UFlourMillingSystem::WheatItemId();
        if (const FSlateBrush* B = IconFor(HeaderIconId))
        {
            JobIcon->SetBrush(*B);
            JobIcon->SetVisibility(ESlateVisibility::Visible);
        }
        else JobIcon->SetVisibility(ESlateVisibility::Collapsed);

        // 高炉同款 Showcase（输入小麦 → 光环面粉 + 状态小字）
        Showcase->SetVisibility(ESlateVisibility::Visible);
        if (const FSlateBrush* InB = IconFor(UFlourMillingSystem::WheatItemId()))
        {
            ShowInIcon->SetBrush(*InB);
            ShowInIcon->SetVisibility(ESlateVisibility::Visible);
        }
        else ShowInIcon->SetVisibility(ESlateVisibility::Hidden);
        if (const FSlateBrush* OutB = IconFor(UFlourMillingSystem::FlourItemId()))
        {
            ShowOutIcon->SetBrush(*OutB);
            ShowOutIcon->SetVisibility(ESlateVisibility::Visible);
        }
        else ShowOutIcon->SetVisibility(ESlateVisibility::Hidden);

        ShowCaption->SetText(FText::FromString(FString::Printf(TEXT("面粉 ×%lld · %s"),
            DisplayFlour, bDone ? TEXT("出磨待取") : TEXT("风车石磨运转中"))));
        ShowCaption->SetColorAndOpacity(bDone ? ColdSteelUI::Success : ColdSteelUI::TextSecondary);
        ShowRing->SetBrush(ColdSteelUI::RoundedBrush(FLinearColor::Transparent, 12.f / Scale,
            bDone ? ColdSteelUI::Success : ColdSteelUI::Warning, 1.5f / Scale));

        if (bDone && !bWasDone) FlashT = 0.f;
        bWasDone = bDone;
    }

    // Refresh progress bar base color/fill (exact SmeltingProgressColor 4-stop gradient!)
    if (MillBar)
    {
        MillBar->SetPercent(FMath::Clamp(AnimT, 0.f, 1.f));
        if (!bMilling)
        {
            MillBar->SetFillColorAndOpacity(bDone
                ? ColdSteelSmeltingPresentation::SmeltingProgressColor(1.f)
                : ColdSteelSmeltingPresentation::SmeltingProgressColor(AnimT));
        }
    }

    // —— 卡片 2：所需材料三列表 + KPI 摘要 ——
    const int64 NeedWheatForSelected = DisplayBatch * UFlourMillingSystem::WheatPerBag;
    const bool bEnough = HaveWheat >= NeedWheatForSelected;
    if (WheatOwnedText)
    {
        WheatOwnedText->SetText(FText::FromString(FString::Printf(TEXT("%lld"), HaveWheat)));
        WheatOwnedText->SetColorAndOpacity(bEnough ? ColdSteelUI::TextPrimary : ColdSteelUI::Warning);
    }
    if (WheatNeedText) WheatNeedText->SetText(FText::FromString(FString::Printf(TEXT("%lld"), NeedWheatForSelected)));
    if (WheatStateText)
    {
        if (bActive)
        {
            WheatStateText->SetText(FText::FromString(TEXT("已投入")));
            WheatStateText->SetColorAndOpacity(ColdSteelUI::TextSecondary);
        }
        else if (bEnough)
        {
            WheatStateText->SetText(FText::FromString(TEXT("充足")));
            WheatStateText->SetColorAndOpacity(ColdSteelUI::Success);
        }
        else
        {
            WheatStateText->SetText(FText::FromString(FString::Printf(TEXT("缺少 %lld"), NeedWheatForSelected - HaveWheat)));
            WheatStateText->SetColorAndOpacity(ColdSteelUI::Warning);
        }
    }
    if (StatAffordable) StatAffordable->SetText(FText::FromString(FString::Printf(TEXT("%lld"), MaxAff)));
    if (StatBatch) StatBatch->SetText(FText::FromString(FString::Printf(TEXT("%lld"), DisplayBatch)));
    if (StatDuration) StatDuration->SetText(FText::FromString(FString::Printf(TEXT("%d"), FMath::RoundToInt(DisplayTotalHours))));

    // —— 页脚操作区 ——
    if (BatchRow) BatchRow->SetVisibility(bActive ? ESlateVisibility::Collapsed : ESlateVisibility::Visible);
    if (BatchText) BatchText->SetText(FText::FromString(FString::Printf(TEXT("%lld 袋"), Batch)));
    if (BatchMinus) BatchMinus->SetIsEnabled(!bActive && Batch > 1);
    if (BatchPlus) BatchPlus->SetIsEnabled(!bActive && Batch < MaxAff && Batch < UFlourMillingSystem::MaxBatch);

    if (StartSize) StartSize->SetVisibility(bActive ? ESlateVisibility::Collapsed : ESlateVisibility::Visible);
    if (StartButton) StartButton->SetIsEnabled(!bActive && MaxAff >= 1 && Batch <= MaxAff);
    if (StartButtonLabel)
    {
        StartButtonLabel->SetText(FText::FromString(MaxAff >= 1
            ? FString::Printf(TEXT("开始磨粉 ×%lld"), Batch)
            : TEXT("小麦不足（需 10 份）")));
    }

    if (CollectGlow) CollectGlow->SetVisibility(bDone ? ESlateVisibility::Visible : ESlateVisibility::Collapsed);
    if (CollectButton) CollectButton->SetIsEnabled(bDone);
    if (CollectButtonLabel) CollectButtonLabel->SetText(FText::FromString(FString::Printf(TEXT("取出面粉 ×%lld"), DisplayFlour)));

    if (ActionHint)
    {
        if (bDone)
        {
            ActionHint->SetText(FText::FromString(FString::Printf(TEXT("已磨好面粉 ×%lld，点击下方按钮收入背包（占 2×2 格）"), DisplayFlour)));
            ActionHint->SetColorAndOpacity(ColdSteelUI::Success);
        }
        else if (bRunning)
        {
            ActionHint->SetText(FText::FromString(TEXT("风车正在石碾磨粉，可随时离开，游戏时间满后回来领取")));
            ActionHint->SetColorAndOpacity(ColdSteelUI::TextSecondary);
        }
        else
        {
            ActionHint->SetText(FText::FromString(FString::Printf(TEXT("将消耗小麦 ×%lld，磨制面粉 ×%lld（耗时游戏时间 %s）"),
                NeedWheatForSelected, DisplayBatch, *UFlourMillingSystem::FormatTotalGameHours(DisplayTotalHours))));
            ActionHint->SetColorAndOpacity(ColdSteelUI::TextSecondary);
        }
    }
}

void UColdSteelFlourMillingWidget::AnimateProgress(float DeltaSeconds)
{
    if (!MillBar || !BarSize) return;
    AnimTime += FMath::Clamp(DeltaSeconds, 0.f, 0.25f);
    const float Pulse = 0.5f + 0.5f * FMath::Sin(AnimTime * 2.f * PI / 1.1f);
    const float BarW = FMath::Max(1.f, BarSize->GetCachedGeometry().GetLocalSize().X);
    const float FillPx = BarW * FMath::Clamp(AnimT, 0.f, 1.f);

    // 高炉同款进度条脉冲亮度（0.90 ~ 1.24）
    if (bMilling)
    {
        const FLinearColor Base = ColdSteelSmeltingPresentation::SmeltingProgressColor(AnimT);
        const float Bright = 0.90f + 0.34f * Pulse;
        MillBar->SetFillColorAndOpacity(FLinearColor(Base.R * Bright, Base.G * Bright, Base.B * Bright));
        MillBar->SetPercent(FMath::Clamp(AnimT, 0.f, 1.f));
    }

    // 前沿亮头 Head (7px) + 后置软辉光 HeadGlow (16px)
    if (Head)
    {
        const bool bShowHead = bMilling && FillPx > 1.f;
        Head->SetVisibility(bShowHead ? ESlateVisibility::HitTestInvisible : ESlateVisibility::Collapsed);
        if (bShowHead)
        {
            Head->SetColorAndOpacity(FLinearColor(1.f, 1.f, 1.f, 0.22f + 0.5f * Pulse));
            const float HeadX = FMath::Max(0.f, FillPx - 4.f / Scale);
            if (auto* HS = Cast<UCanvasPanelSlot>(Head->Slot))
            {
                HS->SetSize(FVector2D(7.f / Scale, 12.f / Scale));
                HS->SetPosition(FVector2D(HeadX, 0.f));
            }
            if (HeadGlow)
            {
                HeadGlow->SetVisibility(ESlateVisibility::HitTestInvisible);
                HeadGlow->SetColorAndOpacity(FLinearColor(1.f, 1.f, 1.f, 0.08f + 0.14f * Pulse));
                if (auto* GS = Cast<UCanvasPanelSlot>(HeadGlow->Slot))
                {
                    GS->SetSize(FVector2D(16.f / Scale, 12.f / Scale));
                    GS->SetPosition(FVector2D(FMath::Max(0.f, HeadX - 4.5f / Scale), 0.f));
                }
            }
        }
        else if (HeadGlow)
        {
            HeadGlow->SetVisibility(ESlateVisibility::Collapsed);
        }
    }

    // 25% / 50% / 75% 轨道刻度线
    for (int32 i = 0; i < BarTicks.Num(); ++i)
    {
        if (auto* T = BarTicks[i].Get())
        {
            if (auto* TS = Cast<UCanvasPanelSlot>(T->Slot))
            {
                TS->SetSize(FVector2D(1.f / Scale, 12.f / Scale));
                TS->SetPosition(FVector2D((i + 1) * 0.25f * BarW - 0.5f / Scale, 0.f));
            }
        }
    }

    // B1 三段流动高光（8/20/8px，2.2s 往返）
    const float BandW = 8.f / Scale, MainW = 20.f / Scale, TotalW = 2.f * BandW + MainW;
    const bool bSweep = bMilling && FillPx > TotalW + 2.f;
    float SweepX = 0.f;
    if (bSweep)
    {
        const float Ph = FMath::Frac(AnimTime / 2.2f);
        const float Tri = Ph < 0.5f ? Ph * 2.f : (1.f - Ph) * 2.f;
        SweepX = FMath::Lerp(0.f, FillPx - TotalW, Tri);
    }
    auto PlaceBand = [&](UImage* B, float OffX, float W)
    {
        if (!B) return;
        if (!bSweep) { B->SetVisibility(ESlateVisibility::Collapsed); return; }
        B->SetVisibility(ESlateVisibility::HitTestInvisible);
        if (auto* S = Cast<UCanvasPanelSlot>(B->Slot))
        {
            S->SetSize(FVector2D(W, 12.f / Scale));
            S->SetPosition(FVector2D(SweepX + OffX, 0.f));
        }
    };
    PlaceBand(SweepA, 0.f, BandW);
    PlaceBand(SweepB, BandW, MainW);
    PlaceBand(SweepC, BandW + MainW, BandW);

    // B2 完成闪光扫条（0.55s）
    if (FlashT >= 0.f && FlashBand)
    {
        FlashT += FMath::Clamp(DeltaSeconds, 0.f, 0.25f) / 0.55f;
        const float W = 26.f / Scale;
        if (FlashT < 1.f && FillPx > W)
        {
            FlashBand->SetVisibility(ESlateVisibility::HitTestInvisible);
            FlashBand->SetColorAndOpacity(FLinearColor(1, 1, 1, (1.f - FlashT) * 0.5f));
            const float X = FMath::Clamp(FlashT * (FillPx + W) - W, 0.f, FillPx - W);
            if (auto* FS = Cast<UCanvasPanelSlot>(FlashBand->Slot))
            {
                FS->SetSize(FVector2D(W, 12.f / Scale));
                FS->SetPosition(FVector2D(X, 0.f));
            }
        }
        else FlashBand->SetVisibility(ESlateVisibility::Collapsed);
        if (FlashT >= 1.f) FlashT = -1.f;
    }

    // Showcase 光环呼吸 + 取出按钮绿色脉冲描边（高炉同款）
    if (ShowRing && Showcase && Showcase->GetVisibility() != ESlateVisibility::Collapsed)
    {
        const float Breath = 0.5f + 0.5f * FMath::Sin(AnimTime * 2.f * PI / (bWasDone ? 1.8f : 1.1f));
        ShowRing->SetBrushColor(FLinearColor(1, 1, 1, bWasDone ? 0.45f + 0.55f * Breath : (bMilling ? 0.30f + 0.60f * Breath : 0.35f)));
    }
    if (CollectGlow && CollectGlow->GetVisibility() != ESlateVisibility::Collapsed)
    {
        CollectGlow->SetBrushColor(FLinearColor(1, 1, 1, 0.40f + 0.60f * (0.5f + 0.5f * FMath::Sin(AnimTime * 2.f * PI / 1.8f))));
    }
}

void UColdSteelFlourMillingWidget::SetStatus(const FString& Line, bool bError)
{
    if (!StatusLine) return;
    StatusLine->SetText(FText::FromString(Line));
    StatusLine->SetVisibility(Line.IsEmpty() ? ESlateVisibility::Collapsed : ESlateVisibility::HitTestInvisible);
    StatusLine->SetColorAndOpacity(Line.IsEmpty() ? ColdSteelUI::TextTertiary : (bError ? ColdSteelUI::Warning : ColdSteelUI::Success));
}

const FSlateBrush* UColdSteelFlourMillingWidget::IconFor(const FString& Definition)
{
    if (!Model || Definition.IsEmpty()) return nullptr;
    if (const FSlateBrush* Found = IconBrushes.Find(Definition)) return Found;
    if (FailedIcons.Contains(Definition)) return nullptr;
    const FString File = ColdSteelInventory::Text(Model->CreateItem(Definition), TEXT("ue_icon"));
    if (File.IsEmpty()) { FailedIcons.Add(Definition); return nullptr; }
    UTexture2D* Texture = FImageUtils::ImportFileAsTexture2D(FPaths::ProjectContentDir() / TEXT("ColdSteelData") / File);
    if (!Texture) { FailedIcons.Add(Definition); return nullptr; }
    IconTextures.Add(Texture);
    FSlateBrush Brush;
    Brush.SetResourceObject(Texture);
    Brush.ImageSize = FVector2D(256, 256);
    Brush.DrawAs = ESlateBrushDrawType::Image;
    return &IconBrushes.Add(Definition, Brush);
}

void UColdSteelFlourMillingWidget::HandleClose()
{
    ColdSteelUIAudio::Play(this, ColdSteelUIAudio::ECue::Button);
    if (HUD) HUD->CloseWorkbench();
}

void UColdSteelFlourMillingWidget::HandleBatchMinus()
{
    if (!bInputReady || Batch <= 1) return;
    ColdSteelUIAudio::Play(this, ColdSteelUIAudio::ECue::Button);
    --Batch;
    RefreshAll();
}

void UColdSteelFlourMillingWidget::HandleBatchPlus()
{
    if (!bInputReady || !MillSystem) return;
    const int64 Cap = FMath::Max<int64>(1, MillSystem->MaxAffordableBatch(Model));
    if (Batch >= Cap || Batch >= UFlourMillingSystem::MaxBatch) return;
    ColdSteelUIAudio::Play(this, ColdSteelUIAudio::ECue::Button);
    ++Batch;
    RefreshAll();
}

void UColdSteelFlourMillingWidget::HandleStart()
{
    if (!bInputReady || !MillSystem) return;
    ColdSteelUIAudio::Play(this, ColdSteelUIAudio::ECue::Button);
    FString Reason;
    const bool bOk = MillSystem->StartMilling(Batch, Reason, MillKeeper.Get());
    SetStatus(Reason, !bOk);
    RefreshAll();
}

void UColdSteelFlourMillingWidget::HandleCollect()
{
    if (!bInputReady || !MillSystem) return;
    ColdSteelUIAudio::Play(this, ColdSteelUIAudio::ECue::Button);
    FString Reason;
    const bool bOk = MillSystem->CollectFlour(Reason, MillKeeper.Get());
    SetStatus(Reason, !bOk);
    RefreshAll();
}

void UColdSteelFlourMillingWidget::HandleModelChanged()
{
    RefreshAll();
}

void UColdSteelFlourMillingWidget::HandleNetworkResult(const FString& Mode, bool bSuccess, const FString& Message)
{
    SetStatus(Message, !bSuccess);
    RefreshAll();
}
