#include "ColdSteelHUDWidget.h"
#include "ColdSteelDetailRow.h"
#include "ColdSteelEnhancementSystem.h"
#include "ColdSteelMagicReadout.h"
#include "ColdSteelQuestJournal.h"
#include "ColdSteelResourceMeter.h"
#include "ColdSteelScrollBar.h"
#include "ColdSteelSkillPage.h"
#include "ColdSteelSkillTreeScreen.h"
#include "ColdSteelDataIconCache.h"
#include "../Skills/ColdSteelSkillTree.h"
#include "ColdSteelStatusModel.h"
#include "ColdSteelUIStyle.h"
#include "ColdSteelVitalsSlate.h"
#include "ColdSteelWorldInteraction.h"
#include "../Combat/CombatItemFormula.h"
#include "../FPSGAMECharacter.h"
#include "../FPSWeatherManager.h"
#include "../Monsters/FPSCombatHealthComponent.h"
#include "../Production/ProductionToolStats.h"
#include "../Skills/FPSIceArmorComponent.h"
#include "../Survival/FPSSurvivalComponent.h"
#include "../Weapons/Bow/BowStats.h"
#include "../Weapons/Bow/BowWeaponComponent.h"
#include "../Weapons/MeleeWeaponStats.h"
#include "../Weapons/Unarmed/UnarmedPunchTuning.h"
#include "../Weapons/WeaponStatEvaluation.h"
#include "../WorldGeneration/NewPlayerTutorialSubsystem.h"
#include "Blueprint/WidgetBlueprintLibrary.h"
#include "Blueprint/WidgetTree.h"
#include "Components/Border.h"
#include "Components/GridPanel.h"
#include "Components/GridSlot.h"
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
#include "Engine/GameInstance.h"
#include "GameFramework/PlayerController.h"
#include "InputCoreTypes.h"
#include "UObject/UnrealType.h"

namespace
{
    constexpr float StatusStackedBelowWidthPx = 560.f;
    constexpr float HeroBadgeWidthPx = 88.f;
    constexpr float HeroBadgeHeightPx = 76.f;

}

void UColdSteelHUDWidget::NativeConstruct()
{
    Super::NativeConstruct();
    StatusModel = GetGameInstance() ? GetGameInstance()->GetSubsystem<UColdSteelStatusModel>() : nullptr;
    if (StatusModel && !StatusModelHandle.IsValid())
        StatusModelHandle = StatusModel->OnChanged.AddUObject(this, &ThisClass::RefreshCharacterSheet);
    RefreshCharacterSheet();
    if (StatusModel && !StaminaHandle.IsValid())
        StaminaHandle = StatusModel->OnStaminaChanged.AddUObject(this, &ThisClass::RefreshStamina);
    RefreshStamina();
    // 进入关卡后后台分帧预热技能树主图标（<=2张/<=2ms每帧），让首次按 T 打开同样零卡顿。
    if (StatusModel)
    {
        if (auto* IconCache = GetGameInstance() ? GetGameInstance()->GetSubsystem<UColdSteelDataIconCache>() : nullptr)
        {
            TArray<FString> SkillIcons;
            const auto& Tree = ColdSteelSkillTree::Get();
            SkillIcons.Reserve(Tree.Nodes.Num());
            for (const auto& Node : Tree.Nodes)
            {
                const FString& Path = StatusModel->DevelopmentSkillDefinition(Node.Id).Icon;
                if (!Path.IsEmpty()) SkillIcons.Add(Path);
            }
            IconCache->EnqueuePrewarm(SkillIcons);
        }
    }
}

void UColdSteelHUDWidget::NativeDestruct()
{
    ColdSteelWorldInteraction::UpdateResidentHighlight(GetOwningPlayer(), nullptr);
    if (SkillTreeScreen) { SkillTreeScreen->RemoveFromParent(); SkillTreeScreen = nullptr; }
    ExpeditionEquipmentClosed.Unbind();
    ResourceBarTransitions.Reset();
    ResourceMeterPawn.Reset();
    ExperienceBarLevel = INDEX_NONE;
    HUDMeterTarget.Reset();
    HUDTargetHealthTransition = FColdSteelMeterTransition{};
    HUDTargetToughnessTransition = FColdSteelMeterTransition{};
    StatusLevelExpStrip.Reset();
    StatusTooltipChrome.Reset();
    HideWorkbenchInstantly();
    CancelQuickDrag();
    if (StatusModel) StatusModel->OnChanged.Remove(StatusModelHandle);
    StatusModelHandle.Reset();
    if (StatusModel) StatusModel->OnStaminaChanged.Remove(StaminaHandle);
    StaminaHandle.Reset();
    if (bInventoryOpen) SetInventoryOpen(false);
    HideStatusTooltip();
    HideEquipmentTooltip();
    Super::NativeDestruct();
}

UVerticalBox* UColdSteelHUDWidget::AddCharacterCard(UVerticalBox* Parent, const FString& Title)
{
    return AddStatusSectionCard(Parent, Title);
}

UVerticalBox* UColdSteelHUDWidget::AddStatusSectionCard(
    UVerticalBox* Parent, const FString& Title, const FString& PillText,
    UTextBlock** OutPillText, UBorder** OutPillBorder, UBorder** OutCardSurface)
{
    auto* Surface = MakeSurface(ColdSteelUI::StatusCard, ReferenceUnits(ColdSteelUI::CardRadius),
        FLinearColor::FromSRGBColor(FColor(222, 222, 222, 40)), ReferenceUnits(1));
    Surface->SetPadding(FMargin(ReferenceUnits(13), ReferenceUnits(10)));
    if (OutCardSurface) *OutCardSurface = Surface;
    if (Parent)
    {
        Parent->AddChildToVerticalBox(Surface)->SetPadding(FMargin(0, 0, 0, ReferenceUnits(9)));
    }
    auto* Column = WidgetTree->ConstructWidget<UVerticalBox>();
    Surface->SetContent(Column);

    if (!Title.IsEmpty())
    {
        auto* Heading = WidgetTree->ConstructWidget<UHorizontalBox>();
        Column->AddChildToVerticalBox(Heading)->SetPadding(FMargin(0, 0, 0, ReferenceUnits(8)));

        auto* PipSize = WidgetTree->ConstructWidget<USizeBox>();
        PipSize->SetWidthOverride(ReferenceUnits(9));
        PipSize->SetHeightOverride(ReferenceUnits(9));
        auto* PipHost = WidgetTree->ConstructWidget<UNativeWidgetHost>();
        PipHost->SetContent(SNew(SColdSteelDiamondPip));
        PipSize->SetContent(PipHost);
        auto* PipSlot = Heading->AddChildToHorizontalBox(PipSize);
        PipSlot->SetVerticalAlignment(VAlign_Center);
        PipSlot->SetPadding(FMargin(0, 0, ReferenceUnits(7), 0));

        auto* TitleLabel = MakeInventoryText(Title, 15, ColdSteelUI::HUDGoldLight, false, true);
        TitleLabel->SetAutoWrapText(false);
        Heading->AddChildToHorizontalBox(TitleLabel)->SetVerticalAlignment(VAlign_Center);

        auto* Divider = MakeSurface(ColdSteelUI::HUDGold.CopyWithNewOpacity(0.32f), 0, FLinearColor::Transparent, 0);
        auto* DividerSize = WidgetTree->ConstructWidget<USizeBox>();
        DividerSize->SetHeightOverride(ReferenceUnits(1));
        Divider->SetContent(DividerSize);
        auto* DividerSlot = Heading->AddChildToHorizontalBox(Divider);
        DividerSlot->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
        DividerSlot->SetVerticalAlignment(VAlign_Center);
        DividerSlot->SetPadding(FMargin(ReferenceUnits(8), 0, PillText.IsEmpty() ? 0 : ReferenceUnits(8), 0));

        if (!PillText.IsEmpty() || OutPillText || OutPillBorder)
        {
            auto* PillBorder = MakeSurface(FLinearColor::FromSRGBColor(FColor(255, 255, 255, 13)),
                ReferenceUnits(4), FLinearColor::FromSRGBColor(FColor(222, 222, 222, 42)), ReferenceUnits(1));
            PillBorder->SetPadding(FMargin(ReferenceUnits(7), ReferenceUnits(2)));
            auto* PillLabel = MakeInventoryText(PillText, 11, ColdSteelUI::TextSecondary, false, true);
            PillLabel->SetAutoWrapText(false);
            PillBorder->SetContent(PillLabel);
            Heading->AddChildToHorizontalBox(PillBorder)->SetVerticalAlignment(VAlign_Center);
            if (OutPillText) *OutPillText = PillLabel;
            if (OutPillBorder) *OutPillBorder = PillBorder;
        }
    }
    return Column;
}

UColdSteelDetailRow* UColdSteelHUDWidget::AddCharacterRow(
    UVerticalBox* Parent, const FString& Label, const FString& Key, const FString& Detail)
{
    auto* Row = CreateWidget<UColdSteelDetailRow>(GetOwningPlayer());
    const bool bNumeric = Key != TEXT("armorSet") && Key != TEXT("weapon_s5");
    Row->Configure(Label, ColdSteelUI::PixelScale(this), bNumeric);
    CharacterRows.Add(Key, Row);
    CharacterTitles.Add(Key, Label);
    CharacterDetails.Add(Key, Detail);
    Row->ShowDetail.BindWeakLambda(this, [this, Key]() { ShowStatusTooltip(Key); });
    Row->HideDetail.BindWeakLambda(this, [this, Key]() { if (ActiveStatusKey == Key) HideStatusTooltip(); });
    Row->Allocate.BindWeakLambda(this, [this, Key]()
    {
        if (StatusModel && StatusModel->AllocateAttribute(*Key))
        {
            UNewPlayerTutorialSubsystem::NotifyAttributePointAllocated(GetWorld(), GetOwningPlayer(), StatusModel->AttributePoints);
            RefreshCharacterSheet();
        }
    });
    if (Parent) Parent->AddChildToVerticalBox(Row)->SetPadding(FMargin(0, ReferenceUnits(2)));
    return Row;
}

UColdSteelDetailRow* UColdSteelHUDWidget::AddStatusVitalTile(
    UGridPanel* Grid, int32 RowIdx, int32 ColIdx, const FString& Label, const FString& Key, uint8 GlyphKind, bool bThin)
{
    auto* Tile = CreateWidget<UColdSteelDetailRow>(GetOwningPlayer());
    Tile->ConfigureVitalTile(Label, static_cast<EColdSteelVitalsGlyphKind>(GlyphKind), ColdSteelUI::PixelScale(this), bThin);
    CharacterRows.Add(Key, Tile);
    CharacterTitles.Add(Key, Label);
    Tile->ShowDetail.BindWeakLambda(this, [this, Key]() { ShowStatusTooltip(Key); });
    Tile->HideDetail.BindWeakLambda(this, [this, Key]() { if (ActiveStatusKey == Key) HideStatusTooltip(); });
    if (Grid)
    {
        auto* TileSlot = Grid->AddChildToGrid(Tile, RowIdx, ColIdx);
        TileSlot->SetHorizontalAlignment(HAlign_Fill);
        TileSlot->SetVerticalAlignment(VAlign_Fill);
        if (bThin)
        {
            TileSlot->SetPadding(FMargin(ColIdx > 0 ? ReferenceUnits(10) : 0.f, 0.f, 0.f, 0.f));
        }
        else
        {
            TileSlot->SetPadding(FMargin(ColIdx > 0 ? ReferenceUnits(10) : 0.f, RowIdx > 0 ? ReferenceUnits(8) : 0.f, 0.f, 0.f));
        }
    }
    return Tile;
}

UWidget* UColdSteelHUDWidget::BuildStatusPage()
{
    StatusScroll = WidgetTree->ConstructWidget<UColdSteelScrollBox>();
    ColdSteelUI::ConfigureGoldScrollBox(StatusScroll, ReferenceUnits(6));
    StatusScroll->SetAllowOverscroll(false);
    StatusScroll->SetConsumeMouseWheel(EConsumeMouseWheel::Always);

    auto* RootPad = WidgetTree->ConstructWidget<UBorder>();
    RootPad->SetBrushColor(FLinearColor::Transparent);
    RootPad->SetPadding(FMargin(ReferenceUnits(14), ReferenceUnits(10), ReferenceUnits(14), ReferenceUnits(12)));
    StatusScroll->AddChild(RootPad);

    auto* Content = WidgetTree->ConstructWidget<UVerticalBox>();
    RootPad->SetContent(Content);

    // 1. Sculpted Identity Hero Card (with Cold Steel gold corner ticks + strictly equal-size AP & LV badges!)
    auto* HeroOverlay = WidgetTree->ConstructWidget<UOverlay>();
    Content->AddChildToVerticalBox(HeroOverlay)->SetPadding(FMargin(0, 0, 0, ReferenceUnits(9)));

    auto* HeroCard = MakeSurface(FLinearColor::FromSRGBColor(FColor(31, 33, 38, 242)),
        ReferenceUnits(ColdSteelUI::CardRadius), ColdSteelUI::HUDGold.CopyWithNewOpacity(0.42f), ReferenceUnits(1));
    HeroCard->SetPadding(FMargin(ReferenceUnits(14), ReferenceUnits(11)));
    auto* HeroCardSlot = HeroOverlay->AddChildToOverlay(HeroCard);
    HeroCardSlot->SetHorizontalAlignment(HAlign_Fill);
    HeroCardSlot->SetVerticalAlignment(VAlign_Fill);

    auto* HeroChromeHost = WidgetTree->ConstructWidget<UNativeWidgetHost>();
    HeroChromeHost->SetVisibility(ESlateVisibility::HitTestInvisible);
    HeroChromeHost->SetContent(SNew(SColdSteelStatusChrome).CornerLength(8.f).bDrawBottomCorners(false));
    auto* HeroChromeSlot = HeroOverlay->AddChildToOverlay(HeroChromeHost);
    HeroChromeSlot->SetHorizontalAlignment(HAlign_Fill);
    HeroChromeSlot->SetVerticalAlignment(VAlign_Fill);

    auto* HeroRow = WidgetTree->ConstructWidget<UHorizontalBox>();
    HeroCard->SetContent(HeroRow);

    auto* HeroLeft = WidgetTree->ConstructWidget<UVerticalBox>();
    auto* HeroLeftSlot = HeroRow->AddChildToHorizontalBox(HeroLeft);
    HeroLeftSlot->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
    HeroLeftSlot->SetVerticalAlignment(VAlign_Center);

    auto* NameRow = WidgetTree->ConstructWidget<UHorizontalBox>();
    HeroLeft->AddChildToVerticalBox(NameRow);
    CharacterNameText = MakeInventoryText(TEXT("轮回者"), 20, ColdSteelUI::TextPrimary, false, true);
    CharacterNameText->SetAutoWrapText(false);
    NameRow->AddChildToHorizontalBox(CharacterNameText)->SetVerticalAlignment(VAlign_Bottom);
    CharacterClassText = MakeInventoryText(TEXT("初心者"), 12, ColdSteelUI::HUDGold, false, true);
    CharacterClassText->SetAutoWrapText(false);
    auto* ClassSlot = NameRow->AddChildToHorizontalBox(CharacterClassText);
    ClassSlot->SetVerticalAlignment(VAlign_Bottom);
    ClassSlot->SetPadding(FMargin(ReferenceUnits(10), 0, 0, ReferenceUnits(2)));

    auto* ChipsRow = WidgetTree->ConstructWidget<UHorizontalBox>();
    HeroLeft->AddChildToVerticalBox(ChipsRow)->SetPadding(FMargin(0, ReferenceUnits(7), 0, 0));

    auto MakeHeroChip = [&](const FString& InitText, const FLinearColor& TextCol, const FLinearColor& BorderCol, TObjectPtr<UBorder>& OutBorder, TObjectPtr<UTextBlock>& OutLabel)
    {
        OutBorder = MakeSurface(FLinearColor::FromSRGBColor(FColor(18, 19, 22, 224)), ReferenceUnits(4), BorderCol, ReferenceUnits(1));
        OutBorder->SetPadding(FMargin(ReferenceUnits(8), ReferenceUnits(3)));
        OutLabel = MakeInventoryText(InitText, 11.5f, TextCol, false, true);
        OutLabel->SetAutoWrapText(false);
        OutBorder->SetContent(OutLabel);
        auto* CSlot = ChipsRow->AddChildToHorizontalBox(OutBorder);
        CSlot->SetVerticalAlignment(VAlign_Center);
        CSlot->SetPadding(FMargin(0, 0, ReferenceUnits(6), 0));
    };
    TObjectPtr<UBorder> SoulChipBorder = nullptr;
    MakeHeroChip(TEXT("✦ 灵魂 0"), ColdSteelUI::HUDGoldLight, ColdSteelUI::HUDGold.CopyWithNewOpacity(0.45f), SoulChipBorder, StatusSoulChipText);
    MakeHeroChip(TEXT("未激活套装"), ColdSteelUI::TextSecondary, ColdSteelUI::Border, StatusSetChipBorder, StatusSetChipText);
    MakeHeroChip(TEXT("体征正常"), ColdSteelUI::TextSecondary, ColdSteelUI::Border, StatusConditionChipBorder, StatusConditionChipText);
    MakeHeroChip(TEXT(""), ColdSteelUI::NoticeDetail, ColdSteelUI::Success.CopyWithNewOpacity(0.35f), StatusMountChipBorder, StatusMountChipText);
    StatusMountChipBorder->SetVisibility(ESlateVisibility::Collapsed);

    // Top-right unified equal-size badges (User requirement: "统一大小" -> BOTH strictly 88x76px!)
    auto* HeroRight = WidgetTree->ConstructWidget<UHorizontalBox>();
    auto* HeroRightSlot = HeroRow->AddChildToHorizontalBox(HeroRight);
    HeroRightSlot->SetVerticalAlignment(VAlign_Center);
    HeroRightSlot->SetPadding(FMargin(ReferenceUnits(12), 0, 0, 0));

    // Badge 1: Free Attribute Points (strictly 88x76px)
    StatusAttrPointsBox = WidgetTree->ConstructWidget<USizeBox>();
    StatusAttrPointsBox->SetWidthOverride(ReferenceUnits(HeroBadgeWidthPx));
    StatusAttrPointsBox->SetHeightOverride(ReferenceUnits(HeroBadgeHeightPx));
    StatusAttrPointsSurface = MakeSurface(FLinearColor::FromSRGBColor(FColor(22, 24, 28, 244)),
        ReferenceUnits(7), ColdSteelUI::Border, ReferenceUnits(1));
    StatusAttrPointsSurface->SetPadding(FMargin(ReferenceUnits(6), ReferenceUnits(6)));
    StatusAttrPointsSurface->SetVerticalAlignment(VAlign_Center);
    StatusAttrPointsBox->SetContent(StatusAttrPointsSurface);
    auto* APCol = WidgetTree->ConstructWidget<UVerticalBox>();
    StatusAttrPointsSurface->SetContent(APCol);
    StatusAttrPointsCaption = MakeInventoryText(TEXT("自由属性点"), 11, ColdSteelUI::TextSecondary, false, true);
    StatusAttrPointsCaption->SetJustification(ETextJustify::Center);
    StatusAttrPointsCaption->SetAutoWrapText(false);
    APCol->AddChildToVerticalBox(StatusAttrPointsCaption);
    AttributePointsText = MakeInventoryText(TEXT("0"), 20, ColdSteelUI::TextSecondary, true, true);
    AttributePointsText->SetJustification(ETextJustify::Center);
    AttributePointsText->SetAutoWrapText(false);
    APCol->AddChildToVerticalBox(AttributePointsText)->SetPadding(FMargin(0, ReferenceUnits(2), 0, 0));
    StatusAttrPointsHint = MakeInventoryText(TEXT("已全分配"), 10, ColdSteelUI::TextTertiary, false, false);
    StatusAttrPointsHint->SetJustification(ETextJustify::Center);
    StatusAttrPointsHint->SetAutoWrapText(false);
    APCol->AddChildToVerticalBox(StatusAttrPointsHint)->SetPadding(FMargin(0, ReferenceUnits(2), 0, 0));
    auto* APSlot = HeroRight->AddChildToHorizontalBox(StatusAttrPointsBox);
    APSlot->SetVerticalAlignment(VAlign_Center);
    APSlot->SetPadding(FMargin(0, 0, ReferenceUnits(10), 0));

    // Badge 2: Sculpted Level Badge (strictly 88x76px — pixel-identical size!)
    StatusLevelBox = WidgetTree->ConstructWidget<USizeBox>();
    StatusLevelBox->SetWidthOverride(ReferenceUnits(HeroBadgeWidthPx));
    StatusLevelBox->SetHeightOverride(ReferenceUnits(HeroBadgeHeightPx));
    StatusLevelSurface = MakeSurface(FLinearColor::FromSRGBColor(FColor(18, 20, 24, 246)),
        ReferenceUnits(7), ColdSteelUI::HUDGold, ReferenceUnits(1));
    StatusLevelSurface->SetPadding(FMargin(ReferenceUnits(8), ReferenceUnits(5)));
    StatusLevelSurface->SetVerticalAlignment(VAlign_Center);
    StatusLevelBox->SetContent(StatusLevelSurface);
    auto* LvCol = WidgetTree->ConstructWidget<UVerticalBox>();
    StatusLevelSurface->SetContent(LvCol);
    auto* LvTag = MakeInventoryText(TEXT("LV"), 11, ColdSteelUI::HUDGoldLight, true, true);
    LvTag->SetJustification(ETextJustify::Center);
    LvCol->AddChildToVerticalBox(LvTag);
    CharacterLevelText = MakeInventoryText(TEXT("1"), 20, ColdSteelUI::TextPrimary, true, true);
    CharacterLevelText->SetJustification(ETextJustify::Center);
    CharacterLevelText->SetAutoWrapText(false);
    LvCol->AddChildToVerticalBox(CharacterLevelText);
    StatusLevelExpSize = WidgetTree->ConstructWidget<USizeBox>();
    StatusLevelExpSize->SetHeightOverride(ReferenceUnits(4));
    StatusLevelExpHost = WidgetTree->ConstructWidget<UNativeWidgetHost>();
    StatusLevelExpStrip = SNew(SColdSteelExpStrip).bFullWidthBottom(false);
    StatusLevelExpHost->SetContent(StatusLevelExpStrip.ToSharedRef());
    StatusLevelExpSize->SetContent(StatusLevelExpHost);
    auto* LvExpBarSlot = LvCol->AddChildToVerticalBox(StatusLevelExpSize);
    LvExpBarSlot->SetHorizontalAlignment(HAlign_Fill);
    LvExpBarSlot->SetPadding(FMargin(0, ReferenceUnits(3), 0, ReferenceUnits(2)));
    StatusLevelExpPct = MakeInventoryText(TEXT("0%"), 10, ColdSteelUI::TextTertiary, true, false);
    StatusLevelExpPct->SetJustification(ETextJustify::Center);
    LvCol->AddChildToVerticalBox(StatusLevelExpPct);
    HeroRight->AddChildToHorizontalBox(StatusLevelBox)->SetVerticalAlignment(VAlign_Center);

    // 2. Core Resources 2x2 Micro-Carved Meters + 3-Item Survival Strip
    auto* ResourcesCard = AddStatusSectionCard(Content, TEXT("核心资源与生存状态"));
    auto* VitalsGrid = WidgetTree->ConstructWidget<UGridPanel>();
    VitalsGrid->SetColumnFill(0, 1.f);
    VitalsGrid->SetColumnFill(1, 1.f);
    ResourcesCard->AddChildToVerticalBox(VitalsGrid);

    StatusHealthMeter = AddStatusVitalTile(VitalsGrid, 0, 0, TEXT("生命"), TEXT("hp"), static_cast<uint8>(EColdSteelVitalsGlyphKind::Health))->GetResourceMeter();
    StatusManaMeter = AddStatusVitalTile(VitalsGrid, 0, 1, TEXT("魔法"), TEXT("mp"), static_cast<uint8>(EColdSteelVitalsGlyphKind::Mana))->GetResourceMeter();
    StatusStaminaMeter = AddStatusVitalTile(VitalsGrid, 1, 0, TEXT("体力"), TEXT("stamina"), static_cast<uint8>(EColdSteelVitalsGlyphKind::Stamina))->GetResourceMeter();
    StatusExpMeter = AddStatusVitalTile(VitalsGrid, 1, 1, TEXT("经验"), TEXT("exp"), static_cast<uint8>(EColdSteelVitalsGlyphKind::Experience))->GetResourceMeter();

    auto* SurvDivider = MakeSurface(ColdSteelUI::Border, 0, FLinearColor::Transparent, 0);
    auto* SurvDividerSz = WidgetTree->ConstructWidget<USizeBox>();
    SurvDividerSz->SetHeightOverride(ReferenceUnits(1));
    SurvDivider->SetContent(SurvDividerSz);
    ResourcesCard->AddChildToVerticalBox(SurvDivider)->SetPadding(FMargin(0, ReferenceUnits(8), 0, ReferenceUnits(6)));

    auto* SurvGrid = WidgetTree->ConstructWidget<UGridPanel>();
    for (int32 C = 0; C < 3; ++C) SurvGrid->SetColumnFill(C, 1.f);
    ResourcesCard->AddChildToVerticalBox(SurvGrid);
    StatusHungerMeter = AddStatusVitalTile(SurvGrid, 0, 0, TEXT("饱腹"), TEXT("food"), static_cast<uint8>(EColdSteelVitalsGlyphKind::Food), true)->GetResourceMeter();
    StatusHydrationMeter = AddStatusVitalTile(SurvGrid, 0, 1, TEXT("水分"), TEXT("water"), static_cast<uint8>(EColdSteelVitalsGlyphKind::Water), true)->GetResourceMeter();
    StatusSanityMeter = AddStatusVitalTile(SurvGrid, 0, 2, TEXT("SAN"), TEXT("sanity"), static_cast<uint8>(EColdSteelVitalsGlyphKind::Sanity), true)->GetResourceMeter();

    // 3. Responsive Dual-Column Main Grid (>=560px two columns; <560px stacked single column)
    StatusMainGrid = WidgetTree->ConstructWidget<UGridPanel>();
    Content->AddChildToVerticalBox(StatusMainGrid);
    StatusLeftColumn = WidgetTree->ConstructWidget<UVerticalBox>();
    StatusRightColumn = WidgetTree->ConstructWidget<UVerticalBox>();
    StatusMainGrid->AddChildToGrid(StatusLeftColumn, 0, 0)->SetHorizontalAlignment(HAlign_Fill);
    StatusMainGrid->AddChildToGrid(StatusRightColumn, 0, 1)->SetHorizontalAlignment(HAlign_Fill);

    // ---- LEFT COLUMN: Base Attributes (2x3) + Combat Matrix (2x5) ----
    UTextBlock* AttrPillTxt = nullptr;
    UBorder* AttrPillBdr = nullptr;
    UBorder* AttrCardSurf = nullptr;
    auto* AttrCard = AddStatusSectionCard(StatusLeftColumn, TEXT("基础属性"), TEXT("悬停查构成"),
        &AttrPillTxt, &AttrPillBdr, &AttrCardSurf);
    StatusAttrSectionPillText = AttrPillTxt;
    StatusAttrSectionPillBorder = AttrPillBdr;
    StatusAttrCardSurface = AttrCardSurf;
    auto* AttrGrid = WidgetTree->ConstructWidget<UUniformGridPanel>();
    AttrGrid->SetSlotPadding(FMargin(ReferenceUnits(3), ReferenceUnits(2.5f)));
    AttrCard->AddChildToVerticalBox(AttrGrid);
    const TCHAR* BaseLabels[] = { TEXT("力量"), TEXT("敏捷"), TEXT("智力"), TEXT("体质"), TEXT("精神"), TEXT("幸运") };
    const TCHAR* BaseKeys[] = { TEXT("str"), TEXT("dex"), TEXT("intt"), TEXT("con"), TEXT("wis"), TEXT("luck") };
    for (int32 I = 0; I < 6; ++I)
    {
        auto* Cell = AttrGrid->AddChildToUniformGrid(AddCharacterRow(nullptr, BaseLabels[I], BaseKeys[I], FString()), I / 2, I % 2);
        Cell->SetHorizontalAlignment(HAlign_Fill);
    }

    auto* CombatCard = AddStatusSectionCard(StatusLeftColumn, TEXT("战斗属性"), TEXT("含实时减伤"));
    auto* CombatGrid = WidgetTree->ConstructWidget<UUniformGridPanel>();
    CombatGrid->SetSlotPadding(FMargin(ReferenceUnits(3), ReferenceUnits(2.5f)));
    CombatCard->AddChildToVerticalBox(CombatGrid);
    const TPair<const TCHAR*, const TCHAR*> CombatItems[] = {
        { TEXT("物理攻击"), TEXT("atk") }, { TEXT("魔法攻击"), TEXT("matk") },
        { TEXT("物理防御"), TEXT("def") }, { TEXT("魔法防御"), TEXT("mdef") },
        { TEXT("暴击率"), TEXT("crit") }, { TEXT("暴击倍率"), TEXT("critMultiplier") },
        { TEXT("暴击抵抗"), TEXT("critRes") }, { TEXT("近战攻速"), TEXT("aspd") },
        { TEXT("步行速度"), TEXT("moveSpeed") }, { TEXT("奔跑速度"), TEXT("moveSpeedDetail") }
    };
    for (int32 I = 0; I < UE_ARRAY_COUNT(CombatItems); ++I)
    {
        auto* Cell = CombatGrid->AddChildToUniformGrid(
            AddCharacterRow(nullptr, CombatItems[I].Key, CombatItems[I].Value, FString()), I / 2, I % 2);
        Cell->SetHorizontalAlignment(HAlign_Fill);
    }

    // ---- RIGHT COLUMN: Dynamic Weapon Card + Recovery/Mobility + Adventure Record ----
    auto* WeaponCard = AddStatusSectionCard(StatusRightColumn, TEXT("当前武器实值"), TEXT("动态适配"));
    auto* WeaponBanner = MakeSurface(FLinearColor::FromSRGBColor(FColor(18, 19, 23, 218)),
        ReferenceUnits(6), ColdSteelUI::HUDGold.CopyWithNewOpacity(0.32f), ReferenceUnits(1));
    WeaponBanner->SetPadding(FMargin(ReferenceUnits(10), ReferenceUnits(7)));
    WeaponCard->AddChildToVerticalBox(WeaponBanner)->SetPadding(FMargin(0, 0, 0, ReferenceUnits(6)));
    auto* WeaponBannerRow = WidgetTree->ConstructWidget<UHorizontalBox>();
    WeaponBanner->SetContent(WeaponBannerRow);
    StatusWeaponTitleText = MakeInventoryText(TEXT("徒手"), 14, ColdSteelUI::TextPrimary, false, true);
    StatusWeaponTitleText->SetAutoWrapText(false);
    WeaponBannerRow->AddChildToHorizontalBox(StatusWeaponTitleText)->SetVerticalAlignment(VAlign_Center);
    StatusWeaponEnhanceText = MakeInventoryText(TEXT(""), 12, ColdSteelUI::Success, true, true);
    StatusWeaponEnhanceText->SetAutoWrapText(false);
    auto* EnhSlot = WeaponBannerRow->AddChildToHorizontalBox(StatusWeaponEnhanceText);
    EnhSlot->SetVerticalAlignment(VAlign_Center);
    EnhSlot->SetPadding(FMargin(ReferenceUnits(6), 0, 0, 0));
    auto* WeaponSpacer = WidgetTree->ConstructWidget<USizeBox>();
    WeaponBannerRow->AddChildToHorizontalBox(WeaponSpacer)->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
    StatusWeaponKindText = MakeInventoryText(TEXT("徒手"), 11.5f, ColdSteelUI::HUDGold, false, true);
    StatusWeaponKindText->SetAutoWrapText(false);
    WeaponBannerRow->AddChildToHorizontalBox(StatusWeaponKindText)->SetVerticalAlignment(VAlign_Center);

    auto* WeaponGrid = WidgetTree->ConstructWidget<UUniformGridPanel>();
    WeaponGrid->SetSlotPadding(FMargin(ReferenceUnits(3), ReferenceUnits(2.5f)));
    WeaponCard->AddChildToVerticalBox(WeaponGrid);
    const TCHAR* WeaponSlotKeys[6] = { TEXT("weapon_s0"), TEXT("weapon_s1"), TEXT("weapon_s2"), TEXT("weapon_s3"), TEXT("weapon_s4"), TEXT("weapon_s5") };
    for (int32 I = 0; I < 6; ++I)
    {
        auto* Cell = WeaponGrid->AddChildToUniformGrid(AddCharacterRow(nullptr, TEXT("—"), WeaponSlotKeys[I], FString()), I / 2, I % 2);
        Cell->SetHorizontalAlignment(HAlign_Fill);
    }

    auto* MobilityCard = AddStatusSectionCard(StatusRightColumn, TEXT("恢复与行动明细"));
    auto* MobilityGrid = WidgetTree->ConstructWidget<UUniformGridPanel>();
    MobilityGrid->SetSlotPadding(FMargin(ReferenceUnits(3), ReferenceUnits(2.5f)));
    MobilityCard->AddChildToVerticalBox(MobilityGrid);
    const TPair<const TCHAR*, const TCHAR*> MobilityItems[] = {
        { TEXT("闪避消耗"), TEXT("dodgeCost") }, { TEXT("冲刺耗体"), TEXT("sprintCost") },
        { TEXT("换弹加速"), TEXT("reloadSpeed") }, { TEXT("开镜倍率"), TEXT("adsMul") },
        { TEXT("减益时长"), TEXT("debuffDur") }, { TEXT("持械移速"), TEXT("moveMul") }
    };
    for (int32 I = 0; I < UE_ARRAY_COUNT(MobilityItems); ++I)
    {
        auto* Cell = MobilityGrid->AddChildToUniformGrid(
            AddCharacterRow(nullptr, MobilityItems[I].Key, MobilityItems[I].Value, FString()), I / 2, I % 2);
        Cell->SetHorizontalAlignment(HAlign_Fill);
    }

    auto* RecordCard = AddStatusSectionCard(StatusRightColumn, TEXT("冒险记录"));
    auto* RecordGrid = WidgetTree->ConstructWidget<UUniformGridPanel>();
    RecordGrid->SetSlotPadding(FMargin(ReferenceUnits(3), ReferenceUnits(2.5f)));
    RecordCard->AddChildToVerticalBox(RecordGrid);
    const TPair<const TCHAR*, const TCHAR*> RecordItems[] = {
        { TEXT("累计击杀"), TEXT("kills") }, { TEXT("当前天数"), TEXT("surviveDays") },
        { TEXT("已习得技能"), TEXT("learnedSkills") }, { TEXT("已装套装"), TEXT("armorSet") }
    };
    for (int32 I = 0; I < UE_ARRAY_COUNT(RecordItems); ++I)
    {
        auto* Cell = RecordGrid->AddChildToUniformGrid(
            AddCharacterRow(nullptr, RecordItems[I].Key, RecordItems[I].Value, FString()), I / 2, I % 2);
        Cell->SetHorizontalAlignment(HAlign_Fill);
    }

    StatusLayoutColumns = 0;
    StatusLayoutScale = 0.f;
    UpdateStatusResponsiveLayout(900.f);
    return StatusScroll;
}

void UColdSteelHUDWidget::UpdateStatusResponsiveLayout(float DrawerContentWidthPx)
{
    if (!StatusMainGrid || !StatusLeftColumn || !StatusRightColumn) return;
    const float Scale = ColdSteelUI::PixelScale(this);
    const int32 DesiredCols = DrawerContentWidthPx >= StatusStackedBelowWidthPx ? 2 : 1;
    const bool bScaleChanged = !FMath::IsNearlyEqual(StatusLayoutScale, Scale, 0.002f);
    if (DesiredCols == StatusLayoutColumns && !bScaleChanged) return;

    StatusLayoutColumns = DesiredCols;
    StatusLayoutScale = Scale;

    // Keep unified equal-size Hero badges (88 x 76 px) strictly synced across DPI scales.
    const float BadgeW = HeroBadgeWidthPx / Scale;
    const float BadgeH = HeroBadgeHeightPx / Scale;
    if (StatusAttrPointsBox)
    {
        StatusAttrPointsBox->SetWidthOverride(BadgeW);
        StatusAttrPointsBox->SetHeightOverride(BadgeH);
    }
    if (StatusLevelBox)
    {
        StatusLevelBox->SetWidthOverride(BadgeW);
        StatusLevelBox->SetHeightOverride(BadgeH);
    }
    if (StatusLevelExpSize)
    {
        StatusLevelExpSize->SetHeightOverride(4.f / Scale);
    }

    if (DesiredCols == 2)
    {
        StatusMainGrid->SetColumnFill(0, 1.04f);
        StatusMainGrid->SetColumnFill(1, 0.96f);
        if (auto* LSlot = Cast<UGridSlot>(StatusLeftColumn->Slot))
        {
            LSlot->SetRow(0);
            LSlot->SetColumn(0);
            LSlot->SetPadding(FMargin(0, 0, 5.f / Scale, 0));
        }
        if (auto* RSlot = Cast<UGridSlot>(StatusRightColumn->Slot))
        {
            RSlot->SetRow(0);
            RSlot->SetColumn(1);
            RSlot->SetPadding(FMargin(5.f / Scale, 0, 0, 0));
        }
    }
    else
    {
        StatusMainGrid->SetColumnFill(0, 1.f);
        StatusMainGrid->SetColumnFill(1, 0.f);
        if (auto* LSlot = Cast<UGridSlot>(StatusLeftColumn->Slot))
        {
            LSlot->SetRow(0);
            LSlot->SetColumn(0);
            LSlot->SetPadding(FMargin(0));
        }
        if (auto* RSlot = Cast<UGridSlot>(StatusRightColumn->Slot))
        {
            RSlot->SetRow(1);
            RSlot->SetColumn(0);
            RSlot->SetPadding(FMargin(0, 2.f / Scale, 0, 0));
        }
    }
}

void UColdSteelHUDWidget::BuildCharacterSummary(UCanvasPanel* Root)
{
    // The left-edge "Caps 角色状态" entry is removed on request; Caps still opens the character sheet
    // through HandlePanelShortcut, and the right rail keeps its 人物状态 entry while the drawer is out.
    BuildTopVitals(Root);
}

void UColdSteelHUDWidget::OpenStatus() { SetInventoryTab(true); SetInventoryOpen(true); }

FReply UColdSteelHUDWidget::NativeOnPreviewKeyDown(const FGeometry& Geometry, const FKeyEvent& Event)
{
    if (IsQuickDragging() && Event.GetKey() == EKeys::Escape) { CancelQuickDrag(); return FReply::Handled(); }
    if (HandlePanelShortcut(Event.GetKey(), Event.IsRepeat())) return FReply::Handled();
    if (Event.GetKey() == EKeys::Escape && (bTimelineDetailsOpen || TimelineDetailMotion > 0)) { SetTimelineDetailsOpen(false); return FReply::Handled(); }
    if (Event.GetKey() == EKeys::Escape && HasPinnedItemTooltip()) { HideItemTooltip(true); return FReply::Handled(); }
    if (bInventoryOpen && Event.GetKey() == EKeys::Escape)
    {
        if (Event.GetKey() == EKeys::Escape && UWidgetBlueprintLibrary::IsDragDropping()) { UWidgetBlueprintLibrary::CancelDragDrop(); return FReply::Handled(); }
        if (WarehouseDetails && Event.GetKey() == EKeys::Escape) { HideWarehouseDetails(); return FReply::Handled(); }
        if (bWarehouseOpen && Event.GetKey() == EKeys::Escape) { CloseWarehouse(); return FReply::Handled(); }
        if (bQuestTabActive && QuestPage && QuestPage->GoBack()) return FReply::Handled();
        if (bSkillsTabActive && SkillPage && SkillPage->GoBack()) return FReply::Handled();
        SetInventoryOpen(false);
        return FReply::Handled();
    }
    return Super::NativeOnPreviewKeyDown(Geometry, Event);
}
