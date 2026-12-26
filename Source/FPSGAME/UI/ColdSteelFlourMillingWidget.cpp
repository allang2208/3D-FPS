#include "ColdSteelFlourMillingWidget.h"
#include "ColdSteelHUDWidget.h"
#include "ColdSteelInventoryTypes.h"
#include "ColdSteelScrollBar.h"
#include "ColdSteelSmeltingPresentation.h"
#include "ColdSteelStatusModel.h"
#include "ColdSteelUIAudio.h"
#include "ColdSteelUIStyle.h"
#include "ColdSteelWorkbenchTheme.h"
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
    Label->SetFont(ColdSteelWorkbenchTheme::WorkbenchFont(Pixels, Scale, Numeric, Medium));
    if (bWrap) Label->SetAutoWrapText(true);
    Label->SetVisibility(ESlateVisibility::HitTestInvisible);
    Labels.Add({ Label, Pixels, Numeric, Medium });
    return Label;
}

UButton* UColdSteelFlourMillingWidget::Button(const FString& Caption, UTextBlock*& OutLabel)
{
    auto* B = WidgetTree->ConstructWidget<UButton>();
    ColdSteelWorkbenchTheme::DisableButtonFocus(B);
    OutLabel = Text(Caption, 13.5f, ColdSteelUI::TextPrimary, false, true);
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

    // Cold Steel V2 shell: ShellOutline -> Overlay(disabled Blur + Gunsteel Shell + Chrome)
    ShellOutline = WidgetTree->ConstructWidget<UBorder>();
    WidgetTree->RootWidget = ShellOutline;
    ShellOutline->SetBrush(ColdSteelUI::RoundedBrush(FLinearColor::Transparent, 0.f, FLinearColor::Transparent, 0.f));
    ShellOutline->SetPadding(FMargin(0));

    auto* Layers = WidgetTree->ConstructWidget<UOverlay>();
    ShellOutline->SetContent(Layers);

    Blur = WidgetTree->ConstructWidget<UBackgroundBlur>();
    ColdSteelWorkbenchTheme::DisableRedundantBlur(Blur);
    if (auto* BS = Layers->AddChildToOverlay(Blur)) { BS->SetHorizontalAlignment(HAlign_Fill); BS->SetVerticalAlignment(VAlign_Fill); }

    Shell = WidgetTree->ConstructWidget<UBorder>();
    Shell->SetBrush(ColdSteelWorkbenchTheme::ShellBrush(Scale));
    Shell->SetPadding(FMargin(0));
    if (auto* SS = Layers->AddChildToOverlay(Shell)) { SS->SetHorizontalAlignment(HAlign_Fill); SS->SetVerticalAlignment(VAlign_Fill); }

    Chrome = WidgetTree->ConstructWidget<UColdSteelWorkbenchChrome>();
    Chrome->Configure(ColdSteelWorkbenchTheme::AccentWood, Scale);
    if (auto* CS = Layers->AddChildToOverlay(Chrome)) { CS->SetHorizontalAlignment(HAlign_Fill); CS->SetVerticalAlignment(VAlign_Fill); }

    auto* Stack = WidgetTree->ConstructWidget<UVerticalBox>();
    Shell->SetContent(Stack);

    // —— 顶栏（Cold Steel V2：磨徽标 + 20px 标题 + 城镇供料胶囊 + 规则 ? + Esc 关闭）——
    HeaderSurface = WidgetTree->ConstructWidget<UBorder>();
    HeaderSurface->SetBrush(ColdSteelWorkbenchTheme::HeaderBrush(Scale));
    Stack->AddChildToVerticalBox(HeaderSurface);
    HeaderSize = WidgetTree->ConstructWidget<USizeBox>();
    HeaderSurface->SetContent(HeaderSize);
    auto* Heading = WidgetTree->ConstructWidget<UHorizontalBox>();
    HeaderSize->SetContent(Heading);

    UBorder* OutBadgeBorder = nullptr;
    UTextBlock* OutBadgeGlyph = nullptr;
    BadgeSize = ColdSteelWorkbenchTheme::BuildCraftBadge(
        WidgetTree, TEXT("磨"),
        ColdSteelWorkbenchTheme::AccentWood, ColdSteelWorkbenchTheme::AccentWoodBg, ColdSteelWorkbenchTheme::AccentWoodBright,
        Scale, OutBadgeBorder, OutBadgeGlyph);
    BadgeBorder = OutBadgeBorder;
    BadgeGlyph = OutBadgeGlyph;
    if (auto* BS = Heading->AddChildToHorizontalBox(BadgeSize)) { BS->SetVerticalAlignment(VAlign_Center); BS->SetPadding(FMargin(0, 0, 10.f / Scale, 0)); }

    auto* TitleStack = WidgetTree->ConstructWidget<UVerticalBox>();
    TitleStack->SetClipping(EWidgetClipping::ClipToBounds);
    auto* TitleSlot = Heading->AddChildToHorizontalBox(TitleStack);
    TitleSlot->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
    TitleSlot->SetVerticalAlignment(VAlign_Center);
    TitleSlot->SetPadding(FMargin(0, 0, 6.f / Scale, 0));
    auto* TitleLabel = Text(TEXT("制作·风车磨坊"), 18, ColdSteelUI::TextPrimary, false, true);
    TitleLabel->SetTextOverflowPolicy(ETextOverflowPolicy::Ellipsis);
    TitleStack->AddChildToVerticalBox(TitleLabel);

    UTextBlock* OutSupplyLabel = nullptr;
    SupplyPill = ColdSteelWorkbenchTheme::BuildPill(
        WidgetTree, ColdSteelWorkbenchTheme::SupplyBadgeText(false),
        ColdSteelWorkbenchTheme::SurfaceInset, ColdSteelWorkbenchTheme::CardBorder, ColdSteelUI::TextSecondary,
        Scale, OutSupplyLabel, 10.5f, true);
    SupplyPillLabel = OutSupplyLabel;
    if (auto* SS = TitleStack->AddChildToVerticalBox(SupplyPill)) { SS->SetHorizontalAlignment(HAlign_Left); SS->SetPadding(FMargin(0, 3.f / Scale, 0, 0)); }

    UTextBlock* OutRulesLabel = nullptr;
    RulesButton = Button(ColdSteelWorkbenchTheme::RulesButtonCaption(false), OutRulesLabel);
    RulesButtonLabel = OutRulesLabel;
    RulesButtonLabel->SetColorAndOpacity(ColdSteelWorkbenchTheme::AccentSteelBlue);
    RulesButton->OnClicked.AddDynamic(this, &ThisClass::HandleRulesToggle);
    RulesSize = WidgetTree->ConstructWidget<USizeBox>();
    RulesSize->SetContent(RulesButton);
    ButtonSizes.Add(RulesSize);
    if (auto* RS = Heading->AddChildToHorizontalBox(RulesSize)) { RS->SetVerticalAlignment(VAlign_Center); RS->SetPadding(FMargin(6.f / Scale, 0, 6.f / Scale, 0)); }

    UTextBlock* CloseLabel = nullptr;
    CloseButton = Button(ColdSteelWorkbenchTheme::EscCloseCaption(), CloseLabel);
    CloseButton->OnClicked.AddDynamic(this, &ThisClass::HandleClose);
    CloseSize = WidgetTree->ConstructWidget<USizeBox>();
    CloseSize->SetContent(CloseButton);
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
    JobIconSize->SetHeightOverride(36.f / Scale);
    JobHeader->AddChildToHorizontalBox(JobIconSize)->SetVerticalAlignment(VAlign_Center);
    JobIcon = WidgetTree->ConstructWidget<UImage>();
    JobIcon->SetVisibility(ESlateVisibility::Collapsed);
    JobIconSize->SetContent(ColdSteelWorkbenchTheme::WrapNaturalIcon(WidgetTree, JobIcon));

    JobTitle = Text(TEXT("磨坊空闲"), 15, ColdSteelUI::TextTertiary, false, true);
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
    ShowInSize->SetWidthOverride(52.f / Scale);
    ShowInSize->SetHeightOverride(52.f / Scale);
    ShowRow->AddChildToHorizontalBox(ShowInSize)->SetVerticalAlignment(VAlign_Center);
    ShowInIcon = WidgetTree->ConstructWidget<UImage>();
    ShowInSize->SetContent(ColdSteelWorkbenchTheme::WrapNaturalIcon(WidgetTree, ShowInIcon));

    auto* ArrowLabel = Text(TEXT("→"), 18, ColdSteelUI::TextSecondary, false, true);
    auto* ArrowSlot = ShowRow->AddChildToHorizontalBox(ArrowLabel);
    ArrowSlot->SetPadding(FMargin(18.f / Scale, 0.f, 18.f / Scale, 0.f));
    ArrowSlot->SetVerticalAlignment(VAlign_Center);

    ShowRing = WidgetTree->ConstructWidget<UBorder>();
    ShowRing->SetBrush(ColdSteelUI::RoundedBrush(FLinearColor::Transparent, 12.f / Scale, ColdSteelUI::Warning, 1.5f / Scale));
    ShowRing->SetPadding(FMargin(5.f / Scale));
    ShowRow->AddChildToHorizontalBox(ShowRing)->SetVerticalAlignment(VAlign_Center);
    ShowOutSize = WidgetTree->ConstructWidget<USizeBox>();
    ShowOutSize->SetWidthOverride(52.f / Scale);
    ShowOutSize->SetHeightOverride(52.f / Scale);
    ShowRing->SetContent(ShowOutSize);
    ShowOutIcon = WidgetTree->ConstructWidget<UImage>();
    ShowOutSize->SetContent(ColdSteelWorkbenchTheme::WrapNaturalIcon(WidgetTree, ShowOutIcon));

    ShowCaption = Text(TEXT(""), 12, ColdSteelUI::TextSecondary, false, true);
    ShowCaption->SetJustification(ETextJustify::Center);
    ShowStack->AddChildToVerticalBox(ShowCaption)->SetHorizontalAlignment(HAlign_Center);

    // =========================================================================
    // 卡片 2：配方与所需材料卡（分区细线 + 嵌入式材料表框 + 三联 KPI 指标方框 + 底部提示条）
    // =========================================================================
    auto* RecipeCard = Card(CardColumn);
    Space(RecipeCard->AddChildToVerticalBox(Text(TEXT("配方 · 磨粉"), 12, ColdSteelUI::TextTertiary)), FMargin(0, 0, 0, 3));
    RecipeTitle = Text(TEXT("面粉 ×1 · 每袋 10 小麦 / 12 小时"), 15, ColdSteelUI::TextPrimary, false, true, true);
    Space(RecipeCard->AddChildToVerticalBox(RecipeTitle), FMargin(0, 0, 0, 10));

    // 分隔线 1：配方标题与所需材料区隔断
    Space(RecipeCard->AddChildToVerticalBox(ColdSteelWorkbenchTheme::BuildDivider(WidgetTree, Scale, Dividers, 0.72f)), FMargin(0, 0, 0, 10));

    // 材料区标题行（左「所需材料」+ 右「材料来源」单行齐平，避免文字垂直堆叠）
    auto* MatHeadRow = WidgetTree->ConstructWidget<UHorizontalBox>();
    Space(RecipeCard->AddChildToVerticalBox(MatHeadRow), FMargin(0, 0, 0, 6));
    auto* MatTitle = Text(TEXT("所需材料"), 14, ColdSteelUI::TextPrimary, false, true);
    if (auto* TS = MatHeadRow->AddChildToHorizontalBox(MatTitle))
    {
        TS->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
        TS->SetVerticalAlignment(VAlign_Center);
    }
    MaterialSourceLabel = Text(TEXT("材料来源 · 背包 + 夹层 + 主仓库"), 11.5f, ColdSteelUI::TextTertiary);
    MaterialSourceLabel->SetJustification(ETextJustify::Right);
    MaterialSourceLabel->SetAutoWrapText(false);
    if (auto* SS = MatHeadRow->AddChildToHorizontalBox(MaterialSourceLabel))
    {
        SS->SetVerticalAlignment(VAlign_Center);
        SS->SetHorizontalAlignment(HAlign_Right);
    }

    // 所需材料三列表嵌入式圆角方框（含表头细线分隔）
    auto* MatFrame = ColdSteelWorkbenchTheme::BuildInsetFrame(WidgetTree, Scale, InsetFrames, FMargin(12.f, 8.f), 0.72f, 1.f);
    Space(RecipeCard->AddChildToVerticalBox(MatFrame), FMargin(0, 0, 0, 10));
    MaterialGrid = WidgetTree->ConstructWidget<UGridPanel>();
    MaterialGrid->SetColumnFill(0, 1.f);
    MatFrame->SetContent(MaterialGrid);

    auto* NameHdr = Text(TEXT("材料"), 12, ColdSteelUI::TextSecondary);
    auto* QtyHdr = Text(TEXT("库存 / 需要"), 12, ColdSteelUI::TextSecondary);
    auto* StateHdr = Text(TEXT("状态"), 12, ColdSteelUI::TextSecondary);
    for (auto* H : { NameHdr, QtyHdr, StateHdr }) H->SetAutoWrapText(false);
    AddMaterialCell(NameHdr, 0, 0);
    AddMaterialCell(QtyHdr, 0, 1);
    AddMaterialCell(StateHdr, 0, 2);

    if (auto* TblDivSlot = MaterialGrid->AddChildToGrid(ColdSteelWorkbenchTheme::BuildDivider(WidgetTree, Scale, Dividers, 0.55f), 1, 0))
    {
        TblDivSlot->SetColumnSpan(3);
        TblDivSlot->SetHorizontalAlignment(HAlign_Fill);
        TblDivSlot->SetVerticalAlignment(VAlign_Center);
        TblDivSlot->SetPadding(FMargin(0.f, 3.f / Scale, 0.f, 4.f / Scale));
    }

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
    AddMaterialCell(WheatName, 2, 0);
    AddMaterialCell(AmtBox, 2, 1);
    AddMaterialCell(WheatStateText, 2, 2);

    // 三联等宽嵌入式 KPI 指标方框（视觉清晰分栏，杜绝数字与说明糊成一片）
    auto* Summary = WidgetTree->ConstructWidget<UHorizontalBox>();
    Space(RecipeCard->AddChildToVerticalBox(Summary), FMargin(0, 0, 0, 10));
    auto AddStatCol = [&](int32 ColIdx, const TCHAR* Caption, const FLinearColor& ValueTint) -> UTextBlock*
    {
        auto* Tile = ColdSteelWorkbenchTheme::BuildInsetFrame(WidgetTree, Scale, InsetFrames, FMargin(10.f, 8.f), 0.65f, 0.94f);
        if (auto* HS = Summary->AddChildToHorizontalBox(Tile))
        {
            HS->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
            HS->SetVerticalAlignment(VAlign_Fill);
            HS->SetPadding(FMargin(ColIdx == 0 ? 0.f : 6.f / Scale, 0.f, 0.f, 0.f));
            KpiCardSlots.Add(HS);
        }
        auto* Col = WidgetTree->ConstructWidget<UVerticalBox>();
        Tile->SetContent(Col);
        auto* Val = Text(TEXT("0"), 17.5f, ValueTint, true, true);
        Space(Col->AddChildToVerticalBox(Val), FMargin(0, 0, 0, 3));
        Col->AddChildToVerticalBox(Text(Caption, 11.5f, ColdSteelUI::TextSecondary, false, false, true));
        return Val;
    };
    StatAffordable = AddStatCol(0, TEXT("材料可磨 / 袋"), ColdSteelUI::TextPrimary);
    StatBatch = AddStatCol(1, TEXT("本次磨制 / 袋"), ColdSteelWorkbenchTheme::AccentWoodBright);
    StatDuration = AddStatCol(2, TEXT("预计耗时 / 小时"), ColdSteelUI::TextPrimary);

    // 底部磨坊规则提示条（嵌入式轻框，与上方 KPI 指标清晰区分）
    auto* NoteFrame = ColdSteelWorkbenchTheme::BuildInsetFrame(WidgetTree, Scale, InsetFrames, FMargin(10.f, 7.f), 0.45f, 0.68f);
    RecipeCard->AddChildToVerticalBox(NoteFrame);
    NoteFrame->SetContent(Text(TEXT("风车石磨单批最多投入 20 袋；磨制期间无需看守，可随时离开。"), 12, ColdSteelUI::TextSecondary, false, false, true));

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
    Space(ParamCol->AddChildToVerticalBox(Text(TEXT("面粉"), 15, ColdSteelUI::TextPrimary, false, true, true)), FMargin(0, 0, 0, 4));
    Space(ParamCol->AddChildToVerticalBox(Text(TEXT("食材 · 石碾精磨粗麻袋装"), 12, ColdSteelUI::TextSecondary, false, false, true)), FMargin(0, 0, 0, 8));
    Space(ParamCol->AddChildToVerticalBox(ColdSteelWorkbenchTheme::BuildDivider(WidgetTree, Scale, Dividers, 0.65f)), FMargin(0, 0, 0, 8));

    PreviewParameterGrid = WidgetTree->ConstructWidget<UGridPanel>();
    PreviewParameterGrid->SetColumnFill(0, 1.f);
    ParamCol->AddChildToVerticalBox(PreviewParameterGrid);
    AddPreviewRow(0, TEXT("磨制配方"), TEXT("10 份小麦 → 1 袋"));
    AddPreviewRow(1, TEXT("单袋耗时"), TEXT("游戏时间 12 小时"));
    AddPreviewRow(2, TEXT("背包占格"), TEXT("2 × 2 格"));
    AddPreviewRow(3, TEXT("单格堆叠"), TEXT("最多 10 袋"));
    AddPreviewRow(4, TEXT("物品用途"), TEXT("面食与烘焙核心食材"));

    Space(ParamCol->AddChildToVerticalBox(ColdSteelWorkbenchTheme::BuildDivider(WidgetTree, Scale, Dividers, 0.50f)), FMargin(0, 8, 0, 8));
    ParamCol->AddChildToVerticalBox(Text(TEXT("由林溪镇风车磨坊慢碾筛制，粉质细白蓬松，是后续面点与炊事烹饪的基础原料。"), 12, ColdSteelUI::TextTertiary, false, false, true));

    // =========================================================================
    // 卡片 4：操作说明卡（默认收起，由顶栏「规则 ?」开关展开）
    // =========================================================================
    auto* Instructions = Card(CardColumn);
    InstructionsCard = Cards.Last().Get();
    if (InstructionsCard) InstructionsCard->SetVisibility(ESlateVisibility::Collapsed);
    Space(Instructions->AddChildToVerticalBox(Text(TEXT("操作说明"), 15, ColdSteelUI::TextPrimary, false, true)), FMargin(0, 0, 0, 8));
    Space(Instructions->AddChildToVerticalBox(Text(TEXT("调整份数后点击「开始磨粉」，投入小麦即由风车自动磨制，每袋需游戏时间 12 小时。"), 14, ColdSteelUI::TextPrimary, false, false, true)), FMargin(0, 0, 0, 8));
    Space(Instructions->AddChildToVerticalBox(Text(TEXT("优先消耗背包小麦，再使用主仓库；磨好后面粉暂存磨坊，随时可回风车管理员处领取（每袋占 2×2 格）。"), 12, ColdSteelUI::TextSecondary, false, false, true)), FMargin(0, 0, 0, 8));
    Instructions->AddChildToVerticalBox(Text(TEXT("Esc 关闭并返回交谈 · 游戏时间推进与休息均同步计入进度"), 12, ColdSteelUI::TextTertiary, false, false, true));

    // =========================================================================
    // 页脚带（Cold Steel V2 FooterBrush + 批量步进与快捷档位 + CollectGlow）
    // =========================================================================
    FooterBand = WidgetTree->ConstructWidget<UBorder>();
    FooterBand->SetBrush(ColdSteelWorkbenchTheme::FooterBrush(Scale));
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
    BatchRowSlot->SetHorizontalAlignment(HAlign_Fill);

    auto MakeStepBtn = [&](const FString& Cap, float WidthPx = 36.f, float LeftPad = 0.f, bool bFill = false) -> UButton*
    {
        UTextBlock* Lbl = nullptr;
        auto* B = Button(Cap, Lbl);
        auto* SZ = WidgetTree->ConstructWidget<USizeBox>();
        if (!bFill) SZ->SetWidthOverride(WidthPx / Scale);
        ButtonSizes.Add(SZ);
        SZ->SetContent(B);
        if (auto* SlotH = BatchRow->AddChildToHorizontalBox(SZ))
        {
            SlotH->SetVerticalAlignment(VAlign_Center);
            if (bFill) SlotH->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
            if (LeftPad > 0.f) SlotH->SetPadding(FMargin(LeftPad / Scale, 0.f, 0.f, 0.f));
        }
        return B;
    };
    BatchMinus = MakeStepBtn(TEXT("−"), ColdSteelUI::ActionHeight);
    BatchMinus->OnClicked.AddDynamic(this, &ThisClass::HandleBatchMinus);
    BatchText = Text(TEXT("1 袋"), 14, ColdSteelUI::TextPrimary, true);
    BatchText->SetJustification(ETextJustify::Center);
    auto* BatchTextBox = WidgetTree->ConstructWidget<USizeBox>();
    BatchTextBox->SetMinDesiredWidth(56.f / Scale);
    BatchTextBox->SetContent(BatchText);
    auto* BatchTextSlot = BatchRow->AddChildToHorizontalBox(BatchTextBox);
    BatchTextSlot->SetPadding(FMargin(6.f / Scale, 0.f, 6.f / Scale, 0.f));
    BatchTextSlot->SetHorizontalAlignment(HAlign_Center);
    BatchTextSlot->SetVerticalAlignment(VAlign_Center);
    BatchPlus = MakeStepBtn(TEXT("+"), ColdSteelUI::ActionHeight);
    BatchPlus->OnClicked.AddDynamic(this, &ThisClass::HandleBatchPlus);
    BatchQuick1 = MakeStepBtn(TEXT("×1"), 44.f, 10.f, true);
    BatchQuick1->OnClicked.AddDynamic(this, &ThisClass::HandleBatch1);
    BatchQuick5 = MakeStepBtn(TEXT("×5"), 44.f, 4.f, true);
    BatchQuick5->OnClicked.AddDynamic(this, &ThisClass::HandleBatch5);
    BatchQuick10 = MakeStepBtn(TEXT("×10"), 48.f, 4.f, true);
    BatchQuick10->OnClicked.AddDynamic(this, &ThisClass::HandleBatch10);
    BatchQuickMax = MakeStepBtn(TEXT("最大"), 52.f, 4.f, true);
    BatchQuickMax->OnClicked.AddDynamic(this, &ThisClass::HandleBatchMax);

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
        ShellOutline->SetBrush(ColdSteelUI::RoundedBrush(FLinearColor::Transparent, 0.f, FLinearColor::Transparent, 0.f));
        ShellOutline->SetPadding(FMargin(0));
    }
    if (Shell) Shell->SetBrush(ColdSteelWorkbenchTheme::ShellBrush(Scale));
    if (Chrome) Chrome->Configure(ColdSteelWorkbenchTheme::AccentWood, Scale);
    ColdSteelWorkbenchTheme::DisableRedundantBlur(Blur);
    if (HeaderSurface)
    {
        HeaderSurface->SetBrush(ColdSteelWorkbenchTheme::HeaderBrush(Scale));
        HeaderSurface->SetPadding(FMargin(16.f / Scale, 10.f / Scale));
    }
    if (HeaderSize) { HeaderSize->ClearHeightOverride(); HeaderSize->SetMinDesiredHeight(44.f / Scale); }
    ColdSteelWorkbenchTheme::UpdateCraftBadge(BadgeSize, BadgeBorder, BadgeGlyph,
        ColdSteelWorkbenchTheme::AccentWood, ColdSteelWorkbenchTheme::AccentWoodBg, ColdSteelWorkbenchTheme::AccentWoodBright, Scale);
    if (CloseSize) { CloseSize->SetWidthOverride(78.f / Scale); CloseSize->SetHeightOverride(32.f / Scale); }
    if (RulesSize) { RulesSize->SetWidthOverride(64.f / Scale); RulesSize->SetHeightOverride(32.f / Scale); }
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
    if (FooterBand)
    {
        FooterBand->SetBrush(ColdSteelWorkbenchTheme::FooterBrush(Scale));
        FooterBand->SetPadding(FMargin(12.f / Scale));
    }

    if (JobIconSize) { JobIconSize->SetWidthOverride(28.f / Scale); JobIconSize->SetHeightOverride(36.f / Scale); }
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
    if (ShowInSize) { ShowInSize->SetWidthOverride(52.f / Scale); ShowInSize->SetHeightOverride(52.f / Scale); }
    if (ShowOutSize) { ShowOutSize->SetWidthOverride(52.f / Scale); ShowOutSize->SetHeightOverride(52.f / Scale); }
    if (ShowRing) ShowRing->SetPadding(FMargin(5.f / Scale));

    if (BatchRowSlot)
    {
        BatchRowSlot->SetPadding(FMargin(0, 0, 0, 8.f / Scale));
        BatchRowSlot->SetHorizontalAlignment(HAlign_Fill);
    }
    if (BatchText)
    {
        if (auto* BBox = Cast<USizeBox>(BatchText->GetParent()))
        {
            BBox->SetMinDesiredWidth(56.f / Scale);
            if (auto* TS = Cast<UHorizontalBoxSlot>(BBox->Slot))
                TS->SetPadding(FMargin(6.f / Scale, 0.f, 6.f / Scale, 0.f));
        }
    }
    auto SizeBatchBtn = [&](UButton* B, float W, bool bFill = false)
    {
        if (B) if (auto* SZ = Cast<USizeBox>(B->GetParent()))
        {
            if (bFill) SZ->ClearWidthOverride(); else SZ->SetWidthOverride(W / Scale);
            SZ->SetHeightOverride(ColdSteelUI::ActionHeight / Scale);
        }
    };
    SizeBatchBtn(BatchMinus, ColdSteelUI::ActionHeight);
    SizeBatchBtn(BatchPlus, ColdSteelUI::ActionHeight);
    SizeBatchBtn(BatchQuick1, 44.f, true);
    SizeBatchBtn(BatchQuick5, 44.f, true);
    SizeBatchBtn(BatchQuick10, 48.f, true);
    SizeBatchBtn(BatchQuickMax, 52.f, true);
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
            using namespace ColdSteelWorkbenchTheme;
            EButtonKind Kind = EButtonKind::Neutral;
            if (B == StartButton) Kind = EButtonKind::PrimaryAccent;
            else if (B == CollectButton) Kind = EButtonKind::Positive;
            else if (B == CloseButton) Kind = EButtonKind::CloseEsc;
            else if (B == RulesButton) Kind = EButtonKind::RulesPill;
            else if (B == BatchQuick1 || B == BatchQuick5 || B == BatchQuick10 || B == BatchQuickMax) Kind = EButtonKind::ChipIdle;
            StyleButton(B, Scale, Kind, AccentWood);
            if (auto* Content = B->GetContent())
                if (auto* ContentSlot = Cast<UButtonSlot>(Content->Slot))
                    ContentSlot->SetPadding(FMargin(8.f / Scale, 4.f / Scale));
        }
    }
    ColdSteelWorkbenchTheme::SyncPrimaryButtonInk(StartButton, StartButtonLabel);
    if (RulesButtonLabel) RulesButtonLabel->SetColorAndOpacity(ColdSteelWorkbenchTheme::AccentSteelBlue);
    for (const auto& W : ButtonSizes)
        if (auto* S = W.Get()) S->SetHeightOverride(ColdSteelUI::ActionHeight / Scale);
    if (CloseSize) { CloseSize->SetWidthOverride(78.f / Scale); CloseSize->SetHeightOverride(32.f / Scale); }
    if (RulesSize) { RulesSize->SetWidthOverride(64.f / Scale); RulesSize->SetHeightOverride(32.f / Scale); }
    for (const auto& C : Cards)
        if (auto* Border = C.Get())
        {
            Border->SetBrush(ColdSteelWorkbenchTheme::CardBrush(Scale, false, ColdSteelWorkbenchTheme::AccentWood));
            Border->SetPadding(FMargin(12.f / Scale));
        }
    for (const auto& Row : RowSpacings)
        if (auto* RS = Row.Slot.Get()) RS->SetPadding(Row.Padding * (1.f / Scale));
    for (const auto& MC : MaterialCellSlots)
        if (auto* S = MC.Get()) S->SetPadding(FMargin(S->GetColumn() == 0 ? 0.f : 12.f / Scale, 4.f / Scale, 0.f, 4.f / Scale));
    for (const auto& PC : PreviewCellSlots)
        if (auto* S = PC.Get()) S->SetPadding(FMargin(S->GetColumn() == 0 ? 0.f : 12.f / Scale, 5.f / Scale, 0.f, 5.f / Scale));
    ColdSteelWorkbenchTheme::UpdateDividers(Dividers, Scale);
    ColdSteelWorkbenchTheme::UpdateInsetFrames(InsetFrames, Scale);
    for (int32 I = 0; I < KpiCardSlots.Num(); ++I)
        if (auto* HS = KpiCardSlots[I].Get()) HS->SetPadding(FMargin(I == 0 ? 0.f : 6.f / Scale, 0.f, 0.f, 0.f));
    for (const auto& L : Labels)
        if (auto* Label = L.Widget.Get())
            Label->SetFont(ColdSteelWorkbenchTheme::WorkbenchFont(L.Pixels, Scale, L.Numeric, L.Medium));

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

    const bool bInTown = ColdSteelWorkbenchTheme::IsInTownSupply(this, MillKeeper.Get());
    if (SupplyPill && SupplyPillLabel)
    {
        ColdSteelWorkbenchTheme::UpdateSupplyPill(SupplyPill, SupplyPillLabel, bInTown, FMath::Max(0.25f, Scale));
    }
    if (MaterialSourceLabel) MaterialSourceLabel->SetText(FText::FromString(ColdSteelWorkbenchTheme::MaterialSourceCaption(bInTown)));

    // —— 页脚操作区 ——
    const int64 EffectiveMax = FMath::Min<int64>(MaxAff, UFlourMillingSystem::MaxBatch);
    if (BatchRow) BatchRow->SetVisibility(bActive ? ESlateVisibility::Collapsed : ESlateVisibility::Visible);
    if (BatchText) BatchText->SetText(FText::FromString(FString::Printf(TEXT("%lld 袋"), Batch)));
    if (BatchMinus) BatchMinus->SetIsEnabled(!bActive && Batch > 1);
    if (BatchPlus) BatchPlus->SetIsEnabled(!bActive && Batch < EffectiveMax);
    if (BatchQuick1) BatchQuick1->SetIsEnabled(!bActive && EffectiveMax >= 1);
    if (BatchQuick5) BatchQuick5->SetIsEnabled(!bActive && EffectiveMax >= 5);
    if (BatchQuick10) BatchQuick10->SetIsEnabled(!bActive && EffectiveMax >= 10);
    if (BatchQuickMax) BatchQuickMax->SetIsEnabled(!bActive && EffectiveMax > 0 && Batch != EffectiveMax);

    if (StartSize) StartSize->SetVisibility(bActive ? ESlateVisibility::Collapsed : ESlateVisibility::Visible);
    if (StartButton) { StartButton->SetIsEnabled(!bActive && MaxAff >= 1 && Batch <= MaxAff); ColdSteelWorkbenchTheme::SyncPrimaryButtonInk(StartButton, StartButtonLabel); }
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
    UTexture2D* Texture = ColdSteelWorkbenchTheme::LoadIcon(this, File);
    if (!Texture) { FailedIcons.Add(Definition); return nullptr; }
    IconTextures.Add(Texture);
    FSlateBrush Brush;
    Brush.SetResourceObject(Texture);
    Brush.ImageSize = FVector2D(Texture->GetSizeX(), Texture->GetSizeY());
    Brush.DrawAs = ESlateBrushDrawType::Image;
    return &IconBrushes.Add(Definition, Brush);
}

void UColdSteelFlourMillingWidget::HandleClose()
{
    ColdSteelUIAudio::Play(this, ColdSteelUIAudio::ECue::Button);
    if (HUD) HUD->CloseWorkbench();
}

void UColdSteelFlourMillingWidget::HandleRulesToggle()
{
    bRulesExpanded = !bRulesExpanded;
    if (InstructionsCard) InstructionsCard->SetVisibility(bRulesExpanded ? ESlateVisibility::Visible : ESlateVisibility::Collapsed);
    if (RulesButtonLabel) RulesButtonLabel->SetText(FText::FromString(ColdSteelWorkbenchTheme::RulesButtonCaption(bRulesExpanded)));
    ColdSteelUIAudio::Play(this, ColdSteelUIAudio::ECue::Button);
}

void UColdSteelFlourMillingWidget::ApplyQuickBatch(int64 NewBatch)
{
    if (!bInputReady || !MillSystem) return;
    const int64 Cap = FMath::Min<int64>(FMath::Max<int64>(1, MillSystem->MaxAffordableBatch(Model)), UFlourMillingSystem::MaxBatch);
    Batch = FMath::Clamp<int64>(NewBatch, 1, Cap);
    ColdSteelUIAudio::Play(this, ColdSteelUIAudio::ECue::Button);
    RefreshAll();
}

void UColdSteelFlourMillingWidget::HandleBatch1() { ApplyQuickBatch(1); }
void UColdSteelFlourMillingWidget::HandleBatch5() { ApplyQuickBatch(5); }
void UColdSteelFlourMillingWidget::HandleBatch10() { ApplyQuickBatch(10); }
void UColdSteelFlourMillingWidget::HandleBatchMax()
{
    if (!MillSystem) return;
    ApplyQuickBatch(FMath::Min<int64>(MillSystem->MaxAffordableBatch(Model), UFlourMillingSystem::MaxBatch));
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
    if (GetVisibility() == ESlateVisibility::Collapsed) return;
    RefreshAll();
}

void UColdSteelFlourMillingWidget::HandleNetworkResult(const FString& Mode, bool bSuccess, const FString& Message)
{
    SetStatus(Message, !bSuccess);
    RefreshAll();
}
