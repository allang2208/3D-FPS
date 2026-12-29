#include "ColdSteelDetailRules.h"
#include "ColdSteelItemTooltip.h"
#include "ColdSteelStatusModel.h"
#include "ColdSteelTextToolTip.h"
#include "ColdSteelUIStyle.h"
#include "ColdSteelWeaponText.h"
#include "../Weapons/GunsmithOptionText.h"
#include "../Weapons/Throwables/ThrowableTypes.h"
#include "Blueprint/WidgetTree.h"
#include "Components/Border.h"
#include "Components/BorderSlot.h"
#include "Components/Button.h"
#include "Components/ButtonSlot.h"
#include "Components/HorizontalBox.h"
#include "Components/HorizontalBoxSlot.h"
#include "Components/ScrollBox.h"
#include "Components/SizeBox.h"
#include "Components/TextBlock.h"
#include "Components/VerticalBox.h"
#include "Components/VerticalBoxSlot.h"

namespace
{
using FRow = FColdSteelTooltipRow;

FSlateChildSize WingFill(float Weight)
{
    FSlateChildSize Result(ESlateSizeRule::Fill);
    Result.Value = Weight;
    return Result;
}

// The first prepass needs a width for scroll height. Also respect the actual
// slot on subsequent layout passes, including DPI rounding and long tokens.
void WrapDossierParagraph(UTextBlock* Paragraph, float AvailableWidth)
{
    Paragraph->SetWrapTextAt(FMath::Max(1.f, AvailableWidth));
    Paragraph->SetAutoWrapText(true);
    Paragraph->SetWrappingPolicy(ETextWrappingPolicy::AllowPerCharacterWrapping);
}
}

void UColdSteelItemTooltip::BuildPinnedDossier(UVerticalBox* Body)
{
    // Index every row once so live value patching binds safely by index.
    BuildingRows.Reset();
    auto IndexRows = [&](int32 Card, const TArray<FRow>& Rows)
    {
        for (int32 I = 0; I < Rows.Num(); ++I) BuildingRows.Add(&Rows[I], FIntPoint(Card, I));
    };
    IndexRows(-1, Presentation.Summary);
    IndexRows(-2, Presentation.Comparison);
    IndexRows(-3, Presentation.Set.Bonuses);
    IndexRows(-4, Presentation.SummaryPreview);
    for (int32 C = 0; C < Presentation.Cards.Num(); ++C) IndexRows(C, Presentation.Cards[C].Rows);

    // FitAndPlace decides scrollbar visibility after measuring the text.
    // Reserve its gutter now, so showing it cannot shrink the measured width.
    const float Gutter = float(Vertical->GetScrollbarThickness().X)
        + Vertical->GetScrollbarPadding().GetTotalSpaceAlong<Orient_Horizontal>();
    const float BodyWidth = FMath::Max(1.f, WidthPixels / Scale - Gutter);
    const bool bSplit = UsesSplitWingLayout();
    if (bSplit)
    {
        auto* Wings = WidgetTree->ConstructWidget<UHorizontalBox>();
        Body->AddChildToVerticalBox(Wings);

        const float DividerWidth = 1.f / Scale;
        const float TotalW = BodyWidth - DividerWidth;
        const float LeftWeight = 1.12f, RightWeight = 0.98f;
        const float LeftAlloc = TotalW * (LeftWeight / (LeftWeight + RightWeight));
        const float RightAlloc = TotalW - LeftAlloc;

        // Left Wing: weapon core + detailed params + embedded formula + traits + lore
        auto* LeftPad = WidgetTree->ConstructWidget<UBorder>();
        LeftPad->SetBrush(ColdSteelUI::RoundedBrush(FLinearColor::Transparent, 0, FLinearColor::Transparent, 0));
        LeftPad->SetPadding(FMargin(18 / Scale, 14 / Scale, 16 / Scale, 14 / Scale));
        auto* LeftBox = WidgetTree->ConstructWidget<UVerticalBox>();
        LeftPad->SetContent(LeftBox);
        Wings->AddChildToHorizontalBox(LeftPad)->SetSize(WingFill(LeftWeight));

        // Vertical hairline divider between wings
        auto* DividerSz = WidgetTree->ConstructWidget<USizeBox>();
        DividerSz->SetWidthOverride(DividerWidth);
        auto* Divider = WidgetTree->ConstructWidget<UBorder>();
        Divider->SetBrush(ColdSteelUI::RoundedBrush(ColdSteelUI::ItemTooltipRule, 0, FLinearColor::Transparent, 0));
        DividerSz->SetContent(Divider);
        auto* DivSlot = Wings->AddChildToHorizontalBox(DividerSz);
        DivSlot->SetVerticalAlignment(VAlign_Fill);

        // Right Wing: recessed dark tray holding rounded Enchant / Mod / Focus / Set / Compare cards
        auto* RightPad = WidgetTree->ConstructWidget<UBorder>();
        RightPad->SetBrush(ColdSteelUI::RoundedBrush(ColdSteelUI::ItemTooltipRightWing, 0, FLinearColor::Transparent, 0));
        RightPad->SetPadding(FMargin(14 / Scale, 14 / Scale, 16 / Scale, 14 / Scale));
        auto* RightBox = WidgetTree->ConstructWidget<UVerticalBox>();
        RightPad->SetContent(RightBox);
        Wings->AddChildToHorizontalBox(RightPad)->SetSize(WingFill(RightWeight));

        BuildDossierLeftWing(LeftBox, FMath::Max(1.f, LeftAlloc - LeftPad->GetPadding().GetTotalSpaceAlong<Orient_Horizontal>()));
        BuildDossierRightWing(RightBox, FMath::Max(1.f, RightAlloc - RightPad->GetPadding().GetTotalSpaceAlong<Orient_Horizontal>()));
    }
    else
    {
        // Responsive single-column stack (<1280px viewport, Armor, Production Tool)
        auto* Pad = WidgetTree->ConstructWidget<UBorder>();
        Pad->SetBrush(ColdSteelUI::RoundedBrush(FLinearColor::Transparent, 0, FLinearColor::Transparent, 0));
        Pad->SetPadding(FMargin(18 / Scale, 12 / Scale, 14 / Scale, 12 / Scale));
        auto* Stack = WidgetTree->ConstructWidget<UVerticalBox>();
        Pad->SetContent(Stack);
        Body->AddChildToVerticalBox(Pad);

        const float ColW = FMath::Max(1.f, BodyWidth - Pad->GetPadding().GetTotalSpaceAlong<Orient_Horizontal>());
        BuildDossierLeftWing(Stack, ColW);
        AddRule(Stack, 10, 10, false, true);
        BuildDossierRightWing(Stack, ColW);
    }

    BuildingRows.Reset();
}

void UColdSteelItemTooltip::BuildDossierLeftWing(UVerticalBox* Left, float LeftWidth)
{
    // =========================================================================
    // [1] 核心指标 (Core KPIs with 12-subclass dual-segment bars + deltas)
    // =========================================================================
    const FString CoreTitle = Presentation.DetailKind == ColdSteelDetail::EKind::Bow
        ? TEXT("核心指标（满弓单箭）") : TEXT("核心指标");
    FString ScaleRight;
    if (!Presentation.BenchmarkLabel.IsEmpty())
    {
        ScaleRight = TEXT("标尺：") + Presentation.BenchmarkLabel;
        if (!Presentation.BenchmarkRefLabel.IsEmpty())
            ScaleRight += TEXT(" · 基准线：") + Presentation.BenchmarkRefLabel;
    }
    Left->AddChildToVerticalBox(MakeSectionBadge(1, CoreTitle, ScaleRight))->SetPadding(FMargin(0, 0, 0, 6 / Scale));
    AddCoreGrid(Left, LeftWidth, false);
    AddLifetimeBar(Left);

    // =========================================================================
    // [2] 详细指标参数 + 下方紧贴内嵌攻击力/防御/魔攻公式
    // =========================================================================
    AddRule(Left, 9, 9, false, false);
    BuildDossierDetailedAndFormula(Left, LeftWidth);

    // =========================================================================
    // [3] 特殊性质 (Independent traits / mechanics section)
    // =========================================================================
    if (!Presentation.Traits.IsEmpty())
    {
        AddRule(Left, 9, 8, false, true);
        Left->AddChildToVerticalBox(MakeSectionBadge(3, TEXT("特殊性质")))->SetPadding(FMargin(0, 0, 0, 5 / Scale));
        for (const auto& Trait : Presentation.Traits)
        {
            auto* Row = WidgetTree->ConstructWidget<UHorizontalBox>();
            Left->AddChildToVerticalBox(Row)->SetPadding(FMargin(0, 2 / Scale));
            auto* Diamond = Text(TEXT("◆"), 10.5f, ColdSteelUI::ItemTraitSpecial, true);
            Diamond->SetWrapTextAt(0.f);
            auto* DSlot = Row->AddChildToHorizontalBox(Diamond);
            DSlot->SetVerticalAlignment(VAlign_Top);
            DSlot->SetPadding(FMargin(0, 2 / Scale, 6 / Scale, 0));

            auto* BodyTxt = Text(Trait.Text, 12.f, ColdSteelUI::ItemTooltipText);
            WrapDossierParagraph(BodyTxt, LeftWidth - 18 / Scale);
            BodyTxt->SetLineHeightPercentage(1.28f);
            Row->AddChildToHorizontalBox(BodyTxt)->SetSize(WingFill(1.f));
        }
    }

    // =========================================================================
    // [4] 简介 (Independent lore / background description)
    // =========================================================================
    const int32 LoreNum = Presentation.Traits.IsEmpty() ? 3 : 4;
    if (!Presentation.Description.IsEmpty())
    {
        AddRule(Left, 9, 8, false, true);
        Left->AddChildToVerticalBox(MakeSectionBadge(LoreNum, TEXT("简介")))->SetPadding(FMargin(0, 0, 0, 4 / Scale));
        auto* Lore = Text(Presentation.Description, 12.f, ColdSteelUI::ItemTooltipSecondary);
        WrapDossierParagraph(Lore, LeftWidth);
        Lore->SetLineHeightPercentage(1.36f);
        Left->AddChildToVerticalBox(Lore);
    }
}

void UColdSteelItemTooltip::BuildDossierRightWing(UVerticalBox* Right, float RightWidth)
{
    const float CardR = ColdSteelUI::ItemTooltipCardRadius / Scale;
    const float InnerW = FMath::Max(1.f, RightWidth - 22 / Scale);
    bool bAnyRightCard = false;

    auto MakeRightCard = [&](const FString& Title, const FString& Subtitle, const FLinearColor& Accent, const FLinearColor& Fill) -> UVerticalBox*
    {
        auto* Card = WidgetTree->ConstructWidget<UBorder>();
        Card->SetBrush(ColdSteelUI::RoundedBrush(Fill, CardR, Accent.CopyWithNewOpacity(0.42f), 1.f / Scale));
        Card->SetPadding(FMargin(11 / Scale, 8 / Scale));
        Right->AddChildToVerticalBox(Card)->SetPadding(FMargin(0, bAnyRightCard ? 8 / Scale : 0.f, 0, 0));
        bAnyRightCard = true;

        auto* Stack = WidgetTree->ConstructWidget<UVerticalBox>();
        Card->SetContent(Stack);

        auto* Head = WidgetTree->ConstructWidget<UHorizontalBox>();
        Stack->AddChildToVerticalBox(Head)->SetPadding(FMargin(0, 0, 0, 5 / Scale));
        auto* T = Text(Title, 12.5f, Accent, true);
        T->SetWrapTextAt(InnerW * 0.68f);
        Head->AddChildToHorizontalBox(T)->SetSize(WingFill(1.f));
        if (!Subtitle.IsEmpty())
        {
            auto* Sub = Text(Subtitle, 10.5f, ColdSteelUI::ItemTooltipMuted);
            Sub->SetWrapTextAt(0.f); Sub->SetJustification(ETextJustify::Right);
            Head->AddChildToHorizontalBox(Sub)->SetPadding(FMargin(6 / Scale, 1 / Scale, 0, 0));
        }
        return Stack;
    };

    // 1. Enchantment & Modification Cards (from Presentation.Cards[0..N-2])
    bool bHasModCard = false;
    for (int32 C = 0; C + 1 < Presentation.Cards.Num(); ++C)
    {
        const auto& CardData = Presentation.Cards[C];
        if (CardData.Rows.IsEmpty()) continue;

        if (CardData.Role == FColdSteelTooltipCard::ERole::Enchantment)
        {
            const FString EncTitle = Presentation.EnchantAffixName.IsEmpty()
                ? TEXT("附魔效果") : (TEXT("附魔效果 · ") + Presentation.EnchantAffixName);
            auto* Card = WidgetTree->ConstructWidget<UBorder>();
            Card->SetBrush(ColdSteelUI::RoundedBrush(
                FLinearColor::FromSRGBColor(FColor(20, 32, 52, 210)),
                CardR, ColdSteelUI::CornerEnchanted.CopyWithNewOpacity(0.42f), 1.f / Scale));
            Card->SetPadding(FMargin(11 / Scale, 8 / Scale));
            Right->AddChildToVerticalBox(Card)->SetPadding(FMargin(0, bAnyRightCard ? 8 / Scale : 0.f, 0, 0));
            bAnyRightCard = true;

            auto* Box = WidgetTree->ConstructWidget<UVerticalBox>();
            Card->SetContent(Box);

            auto* Head = WidgetTree->ConstructWidget<UHorizontalBox>();
            Box->AddChildToVerticalBox(Head)->SetPadding(FMargin(0, 0, 0, 5 / Scale));
            auto* T = Text(EncTitle, 12.5f, ColdSteelUI::CornerEnchanted, true);
            T->SetWrapTextAt(InnerW * 0.62f);
            auto* TSlot = Head->AddChildToHorizontalBox(T);
            TSlot->SetSize(WingFill(1.f));
            TSlot->SetVerticalAlignment(VAlign_Center);

            if (!Presentation.EnchantDetails.IsEmpty())
            {
                auto* ToggleBtn = WidgetTree->ConstructWidget<UButton>();
                FButtonStyle BtnStyle = ColdSteelUI::ButtonStyle(Scale);
                const FLinearColor BtnBg = bEnchantDetailsExpanded
                    ? ColdSteelUI::CornerEnchanted.CopyWithNewOpacity(0.24f)
                    : ColdSteelUI::CornerEnchanted.CopyWithNewOpacity(0.13f);
                BtnStyle.SetNormal(ColdSteelUI::RoundedBrush(BtnBg, 4.f / Scale, ColdSteelUI::CornerEnchanted.CopyWithNewOpacity(0.55f), 1.f / Scale));
                BtnStyle.SetHovered(ColdSteelUI::RoundedBrush(ColdSteelUI::CornerEnchanted.CopyWithNewOpacity(0.32f), 4.f / Scale, ColdSteelUI::CornerEnchanted.CopyWithNewOpacity(0.85f), 1.f / Scale));
                BtnStyle.SetPressed(ColdSteelUI::RoundedBrush(ColdSteelUI::CornerEnchanted.CopyWithNewOpacity(0.40f), 4.f / Scale, ColdSteelUI::CornerEnchanted, 1.f / Scale));
                BtnStyle.SetNormalPadding(FMargin(0));
                BtnStyle.SetPressedPadding(FMargin(0));
                ToggleBtn->SetStyle(BtnStyle);
                PRAGMA_DISABLE_DEPRECATION_WARNINGS
                ToggleBtn->IsFocusable = false;
                PRAGMA_ENABLE_DEPRECATION_WARNINGS
                ToggleBtn->SetClickMethod(EButtonClickMethod::DownAndUp);
                auto* BtnLbl = Text(bEnchantDetailsExpanded ? TEXT("收起规则 -") : TEXT("完整规则 +"), 10.5f, ColdSteelUI::CornerEnchanted, true);
                BtnLbl->SetWrapTextAt(0.f);
                BtnLbl->SetVisibility(ESlateVisibility::HitTestInvisible);
                ToggleBtn->SetContent(BtnLbl);
                auto* BtnSlot = CastChecked<UButtonSlot>(BtnLbl->Slot);
                BtnSlot->SetPadding(FMargin(8 / Scale, 2 / Scale));
                BtnSlot->SetHorizontalAlignment(HAlign_Center);
                BtnSlot->SetVerticalAlignment(VAlign_Center);
                ToggleBtn->OnClicked.AddDynamic(this, &ThisClass::ToggleEnchantDetails);
                auto* HSlot = Head->AddChildToHorizontalBox(ToggleBtn);
                HSlot->SetVerticalAlignment(VAlign_Center);
                HSlot->SetPadding(FMargin(6 / Scale, 0, 0, 0));
            }
            else
            {
                auto* Sub = Text(TEXT("词缀效果"), 10.5f, ColdSteelUI::ItemTooltipMuted);
                Sub->SetWrapTextAt(0.f); Sub->SetJustification(ETextJustify::Right);
                Head->AddChildToHorizontalBox(Sub)->SetPadding(FMargin(6 / Scale, 1 / Scale, 0, 0));
            }

            // 上半区（始终常驻显示）：附魔常驻数值修正与实时实算技能参数，展开完整规则时绝不隐藏！
            for (int32 I = 0; I < CardData.Rows.Num(); ++I)
            {
                const auto& R = CardData.Rows[I];
                if (R.FieldId == ColdSteelDetail::Fields::Affix.Id) continue;
                if (R.bSection)
                {
                    auto* Sec = Text(TEXT("● ") + R.Label, 11.f, ColdSteelUI::CornerEnchanted, true);
                    Sec->SetWrapTextAt(InnerW);
                    Box->AddChildToVerticalBox(Sec)->SetPadding(FMargin(0, 4 / Scale, 0, 2 / Scale));
                    continue;
                }
                if (R.Label.IsEmpty())
                {
                    // 优先将 "标题：内容" 拆成带主题前缀的清晰双段行
                    FString KeyPart, ValPart;
                    if (ColdSteelGunsmithText::SplitSpecialEffect(R.Value, KeyPart, ValPart))
                    {
                        auto* Line = WidgetTree->ConstructWidget<UHorizontalBox>();
                        Box->AddChildToVerticalBox(Line)->SetPadding(FMargin(0, 1.5f / Scale));
                        auto* Lbl = Text(KeyPart, 11.f, ColdSteelUI::ItemTooltipSecondary, true);
                        Lbl->SetWrapTextAt(InnerW * 0.28f);
                        auto* LSlot = Line->AddChildToHorizontalBox(Lbl);
                        LSlot->SetSize(WingFill(0.28f));
                        LSlot->SetVerticalAlignment(VAlign_Top);
                        const FLinearColor Col = R.Tone > 0 ? ColdSteelUI::ItemTooltipPositive : R.Tone < 0 ? ColdSteelUI::ItemTooltipNegative : ColdSteelUI::ItemTooltipText;
                        auto* Val = Text(ValPart, 11.f, Col, R.Tone != 0);
                        WrapDossierParagraph(Val, InnerW * 0.72f);
                        Val->SetLineHeightPercentage(1.24f);
                        Val->SetJustification(ETextJustify::Right);
                        Line->AddChildToHorizontalBox(Val)->SetSize(WingFill(0.72f));
                        BindDetailValue(R, Val);
                    }
                    else
                    {
                        auto* Line = Text(R.Value, 11.5f, R.Tone > 0 ? ColdSteelUI::ItemTooltipPositive : R.Tone < 0 ? ColdSteelUI::ItemTooltipNegative : ColdSteelUI::ItemTooltipSecondary);
                        WrapDossierParagraph(Line, InnerW); Line->SetLineHeightPercentage(1.28f);
                        Box->AddChildToVerticalBox(Line)->SetPadding(FMargin(0, 1.5f / Scale));
                        BindDetailValue(R, Line);
                    }
                }
                else
                {
                    auto* Line = WidgetTree->ConstructWidget<UHorizontalBox>();
                    Box->AddChildToVerticalBox(Line)->SetPadding(FMargin(0, 1.5f / Scale));
                    auto* Lbl = Text(R.Label, 11.5f, ColdSteelUI::ItemTooltipSecondary);
                    Lbl->SetWrapTextAt(InnerW * 0.44f);
                    Line->AddChildToHorizontalBox(Lbl)->SetSize(WingFill(0.44f));
                    const FLinearColor Col = R.Tone > 0 ? ColdSteelUI::ItemTooltipPositive : R.Tone < 0 ? ColdSteelUI::ItemTooltipNegative : ColdSteelUI::ItemTooltipText;
                    auto* Val = MonoText(R.Value, 11.5f, Col, R.Tone != 0);
                    Val->SetWrapTextAt(InnerW * 0.56f); Val->SetJustification(ETextJustify::Right);
                    Line->AddChildToHorizontalBox(Val)->SetSize(WingFill(0.56f));
                    BindDetailValue(R, Val);
                }
            }

            // 下半区（按需展开追加）：在上方实算参数下方拼接完整的结构化附魔规则（标题｜说明分列）
            if (bEnchantDetailsExpanded && !Presentation.EnchantDetails.IsEmpty())
            {
                AddRule(Box, 6, 6, false, true);
                const float DetInnerW = FMath::Max(1.f, InnerW - 16 / Scale);
                for (int32 DIdx = 0; DIdx < Presentation.EnchantDetails.Num(); ++DIdx)
                {
                    const auto& Det = Presentation.EnchantDetails[DIdx];
                    auto* DetCard = WidgetTree->ConstructWidget<UBorder>();
                    DetCard->SetBrush(ColdSteelUI::RoundedBrush(
                        FLinearColor::FromSRGBColor(FColor(14, 24, 42, 215)),
                        ColdSteelUI::ItemTooltipStripRadius / Scale,
                        ColdSteelUI::CornerEnchanted.CopyWithNewOpacity(0.28f), 1.f / Scale));
                    DetCard->SetPadding(FMargin(8 / Scale, 6 / Scale));
                    Box->AddChildToVerticalBox(DetCard)->SetPadding(FMargin(0, DIdx > 0 ? 5 / Scale : 0.f, 0, 0));

                    auto* DStack = WidgetTree->ConstructWidget<UVerticalBox>();
                    DetCard->SetContent(DStack);

                    auto* DHead = WidgetTree->ConstructWidget<UHorizontalBox>();
                    DStack->AddChildToVerticalBox(DHead)->SetPadding(FMargin(0, 0, 0, 4 / Scale));
                    auto* SlotPill = MakePill(Det.SlotLabel,
                        ColdSteelUI::CornerEnchanted.CopyWithNewOpacity(0.18f),
                        ColdSteelUI::CornerEnchanted.CopyWithNewOpacity(0.55f),
                        ColdSteelUI::CornerEnchanted, 9.5f);
                    auto* PSlot = DHead->AddChildToHorizontalBox(SlotPill);
                    PSlot->SetVerticalAlignment(VAlign_Center);
                    PSlot->SetPadding(FMargin(0, 0, 6 / Scale, 0));

                    auto* DName = Text(Det.Name, 11.5f, ColdSteelUI::ItemTooltipText, true);
                    DName->SetWrapTextAt(DetInnerW * 0.52f);
                    auto* NSlot = DHead->AddChildToHorizontalBox(DName);
                    NSlot->SetSize(WingFill(1.f));
                    NSlot->SetVerticalAlignment(VAlign_Center);

                    if (!Det.RestrictionLabel.IsEmpty())
                    {
                        auto* Scope = Text(Det.RestrictionLabel, 10.f, ColdSteelUI::ItemTooltipMuted);
                        Scope->SetWrapTextAt(0.f); Scope->SetJustification(ETextJustify::Right);
                        auto* SSlot = DHead->AddChildToHorizontalBox(Scope);
                        SSlot->SetVerticalAlignment(VAlign_Center);
                        SSlot->SetPadding(FMargin(6 / Scale, 0, 0, 0));
                    }

                    // 统一按「短标题｜规则说明」分列渲染
                    if (Det.Description.Contains(TEXT("｜")))
                    {
                        TArray<FString> Clauses;
                        FString Remaining = Det.Description;
                        while (!Remaining.IsEmpty())
                        {
                            int32 PipePos = Remaining.Find(TEXT("｜"));
                            if (PipePos == INDEX_NONE)
                            {
                                Clauses.Add(Remaining.TrimStartAndEnd());
                                break;
                            }
                            int32 TitleStart = PipePos;
                            while (TitleStart > 0 && Remaining[TitleStart - 1] != TEXT(' ') && Remaining[TitleStart - 1] != TEXT('。') && Remaining[TitleStart - 1] != TEXT('\n'))
                                --TitleStart;
                            if (TitleStart > 0)
                            {
                                const FString Lead = Remaining.Left(TitleStart).TrimStartAndEnd();
                                if (!Lead.IsEmpty()) Clauses.Add(Lead);
                                Remaining = Remaining.Mid(TitleStart);
                                PipePos -= TitleStart;
                            }
                            int32 NextPipe = Remaining.Find(TEXT("｜"), ESearchCase::CaseSensitive, ESearchDir::FromStart, PipePos + 1);
                            if (NextPipe == INDEX_NONE)
                            {
                                Clauses.Add(Remaining.TrimStartAndEnd());
                                break;
                            }
                            int32 CutPos = NextPipe;
                            while (CutPos > PipePos + 1 && Remaining[CutPos - 1] != TEXT(' ') && Remaining[CutPos - 1] != TEXT('。') && Remaining[CutPos - 1] != TEXT('\n'))
                                --CutPos;
                            Clauses.Add(Remaining.Left(CutPos).TrimStartAndEnd());
                            Remaining = Remaining.Mid(CutPos).TrimStartAndEnd();
                        }
                        for (int32 CIdx = 0; CIdx < Clauses.Num(); ++CIdx)
                        {
                            FString CTitle, CBody;
                            if (ColdSteelGunsmithText::SplitSpecialEffect(Clauses[CIdx], CTitle, CBody))
                            {
                                auto* CRow = WidgetTree->ConstructWidget<UVerticalBox>();
                                DStack->AddChildToVerticalBox(CRow)->SetPadding(FMargin(0, CIdx > 0 ? 4 / Scale : 1 / Scale, 0, 0));
                                auto* CT = Text(TEXT("◆ ") + CTitle, 10.8f, ColdSteelUI::CornerEnchanted, true);
                                CT->SetWrapTextAt(DetInnerW);
                                CRow->AddChildToVerticalBox(CT);
                                auto* CB = Text(CBody, 10.8f, ColdSteelUI::ItemTooltipSecondary);
                                const float Indent = 10 / Scale;
                                WrapDossierParagraph(CB, DetInnerW - Indent); CB->SetLineHeightPercentage(1.28f);
                                CRow->AddChildToVerticalBox(CB)->SetPadding(FMargin(Indent, 1.5f / Scale, 0, 0));
                            }
                            else
                            {
                                auto* Line = Text(Clauses[CIdx], 10.8f, ColdSteelUI::ItemTooltipPositive);
                                WrapDossierParagraph(Line, DetInnerW); Line->SetLineHeightPercentage(1.28f);
                                DStack->AddChildToVerticalBox(Line)->SetPadding(FMargin(0, 1.5f / Scale));
                            }
                        }
                    }
                    else
                    {
                        auto* FullBody = Text(Det.Description, 11.f, ColdSteelUI::ItemTooltipText);
                        WrapDossierParagraph(FullBody, DetInnerW);
                        FullBody->SetLineHeightPercentage(1.32f);
                        DStack->AddChildToVerticalBox(FullBody)->SetPadding(FMargin(0, 1 / Scale));
                    }
                }
            }
        }
        else if (CardData.Role == FColdSteelTooltipCard::ERole::Modification)
        {
            bHasModCard = true;
            const FString ModTitle = Presentation.ModTotalSlots > 0
                ? FString::Printf(TEXT("改造项目（已装 %d / %d 槽）"), Presentation.ModInstalledCount, Presentation.ModTotalSlots)
                : TEXT("改造项目");
            const FString WorkbenchTag =
                Presentation.DetailKind == ColdSteelDetail::EKind::Shield ? TEXT("铁匠盾牌改造") :
                Presentation.DetailKind == ColdSteelDetail::EKind::Staff  ? TEXT("法杖魔导改装") :
                Presentation.DetailKind == ColdSteelDetail::EKind::Bow    ? TEXT("弓匠改造台") :
                Presentation.DetailKind == ColdSteelDetail::EKind::Melee  ? TEXT("铁匠锻造台") :
                                                                            TEXT("枪匠工作台");
            UVerticalBox* Box = MakeRightCard(
                ModTitle, WorkbenchTag,
                ColdSteelUI::CornerCrafted,
                FLinearColor::FromSRGBColor(FColor(14, 28, 30, 206)));

            auto ConciseModLabel = [](const FString& Raw) -> FString
            {
                if (Raw == TEXT("防御远程攻击时体力消耗")) return TEXT("防御远程耗体");
                if (Raw == TEXT("防御魔法攻击时体力消耗")) return TEXT("防御魔法耗体");
                if (Raw == TEXT("防御时返还近战伤害"))     return TEXT("近战反伤");
                if (Raw == TEXT("盾系武技冷却时间"))       return TEXT("盾技冷却");
                if (Raw == TEXT("复仇飞盾冷却时间"))       return TEXT("飞盾冷却");
                if (Raw == TEXT("非飞盾盾系武技伤害"))     return TEXT("近身盾技伤");
                if (Raw == TEXT("防御时伤害减免"))         return TEXT("格挡减伤");
                if (Raw == TEXT("防御时移动速度"))         return TEXT("举盾移速");
                if (Raw == TEXT("所有动作体力消耗"))       return TEXT("全动作耗体");
                if (Raw == TEXT("所有武技冷却时间"))       return TEXT("全武技冷却");
                return Raw;
            };

            // Group rows into: per-part mini-cards + compact 2-column total table at bottom
            struct FModPartBlock
            {
                FString PartName;
                TArray<const FRow*> EffectRows;
                TArray<TPair<FString, const FRow*>> SpecialNotes;
            };
            TArray<FModPartBlock> PartsList;
            TArray<const FRow*> TotalRows;
            bool bInTotal = false;
            FString PendingSubNote;

            for (int32 I = 0; I < CardData.Rows.Num(); ++I)
            {
                const auto& R = CardData.Rows[I];
                if (R.bSection)
                {
                    if (R.FieldId == TEXT("section:mod_total"))
                    {
                        bInTotal = true;
                        PendingSubNote.Empty();
                    }
                    else if (!bInTotal)
                    {
                        const bool bIsSpecial = (R.FieldId == TEXT("section:mod_special"));
                        const bool bStartsNewPart = !bIsSpecial && (R.FieldId == TEXT("section:mod_part") || PartsList.IsEmpty() || (I > 0 && CardData.Rows[I - 1].bDashedAfter));
                        if (bStartsNewPart)
                        {
                            PartsList.AddDefaulted_GetRef().PartName = R.Label;
                            PendingSubNote.Empty();
                        }
                        else
                        {
                            PendingSubNote = R.Label;
                        }
                    }
                    continue;
                }
                if (bInTotal)
                {
                    TotalRows.Add(&R);
                }
                else
                {
                    if (PartsList.IsEmpty()) PartsList.AddDefaulted_GetRef().PartName = TEXT("已装改装");
                    auto& CurPart = PartsList.Last();
                    if (!PendingSubNote.IsEmpty())
                    {
                        CurPart.SpecialNotes.Emplace(PendingSubNote, &R);
                        PendingSubNote.Empty();
                    }
                    else
                    {
                        CurPart.EffectRows.Add(&R);
                    }
                }
            }

            // Render each installed part as a crisp rounded mini-card (Layer 1: 常驻数值修正 / Layer 2: 特殊效果独立分列)
            const float PartInnerW = FMath::Max(1.f, InnerW - 18 / Scale);
            for (int32 PIdx = 0; PIdx < PartsList.Num(); ++PIdx)
            {
                const auto& Part = PartsList[PIdx];
                auto* PartCard = WidgetTree->ConstructWidget<UBorder>();
                PartCard->SetBrush(ColdSteelUI::RoundedBrush(
                    FLinearColor::FromSRGBColor(FColor(14, 21, 31, 210)),
                    ColdSteelUI::ItemTooltipStripRadius / Scale,
                    ColdSteelUI::CornerCrafted.CopyWithNewOpacity(0.24f), 1.f / Scale));
                PartCard->SetPadding(FMargin(9 / Scale, 6 / Scale));
                Box->AddChildToVerticalBox(PartCard)->SetPadding(FMargin(0, PIdx > 0 ? 5 / Scale : 0.f, 0, 0));

                auto* PStack = WidgetTree->ConstructWidget<UVerticalBox>();
                PartCard->SetContent(PStack);

                auto* PHead = WidgetTree->ConstructWidget<UHorizontalBox>();
                PStack->AddChildToVerticalBox(PHead)->SetPadding(FMargin(0, 0, 0, 3 / Scale));
                auto* Dot = Text(TEXT("●"), 8.f, ColdSteelUI::CornerCrafted, true);
                Dot->SetWrapTextAt(0.f);
                auto* DotSlot = PHead->AddChildToHorizontalBox(Dot);
                DotSlot->SetVerticalAlignment(VAlign_Center);
                DotSlot->SetPadding(FMargin(0, 0, 6 / Scale, 0));
                auto* NameTxt = Text(Part.PartName, 12.f, ColdSteelUI::ItemTooltipText, true);
                WrapDossierParagraph(NameTxt, PartInnerW - 14 / Scale);
                PHead->AddChildToHorizontalBox(NameTxt)->SetSize(WingFill(1.f));

                for (const FRow* R : Part.EffectRows)
                {
                    const FLinearColor Col = R->Tone > 0 ? ColdSteelUI::ItemTooltipPositive : R->Tone < 0 ? ColdSteelUI::ItemTooltipNegative : ColdSteelUI::ItemTooltipSecondary;
                    FString SplitLbl = R->Label, SplitVal = R->Value;
                    const bool bSplitPair = !SplitLbl.IsEmpty() || ColdSteelGunsmithText::SplitEffectPair(R->Value, SplitLbl, SplitVal);
                    if (bSplitPair)
                    {
                        auto* Line = WidgetTree->ConstructWidget<UHorizontalBox>();
                        PStack->AddChildToVerticalBox(Line)->SetPadding(FMargin(0, 1.2f / Scale));
                        auto* Lbl = Text(ConciseModLabel(SplitLbl), 11.f, ColdSteelUI::ItemTooltipSecondary);
                        Lbl->SetWrapTextAt(PartInnerW * 0.58f);
                        Line->AddChildToHorizontalBox(Lbl)->SetSize(WingFill(0.58f));
                        auto* Val = MonoText(SplitVal, 11.f, Col, R->Tone != 0);
                        Val->SetWrapTextAt(PartInnerW * 0.42f); Val->SetJustification(ETextJustify::Right);
                        Line->AddChildToHorizontalBox(Val)->SetSize(WingFill(0.42f));
                        BindDetailValue(*R, Val);
                    }
                    else
                    {
                        auto* Fx = Text(R->Value, 11.f, Col, R->Tone != 0);
                        WrapDossierParagraph(Fx, PartInnerW);
                        Fx->SetLineHeightPercentage(1.22f);
                        PStack->AddChildToVerticalBox(Fx)->SetPadding(FMargin(0, 1.2f / Scale));
                        BindDetailValue(*R, Fx);
                    }
                }

                // Layer 2: 特殊效果独立分列（标题徽标 + 清晰正文，与常驻数值明确分隔）
                if (!Part.SpecialNotes.IsEmpty())
                {
                    if (!Part.EffectRows.IsEmpty()) AddRule(PStack, 4, 4, false, true);
                    auto* SpHeader = Text(TEXT("特殊效果"), 10.f, ColdSteelUI::ItemTooltipGold, true);
                    SpHeader->SetWrapTextAt(PartInnerW);
                    PStack->AddChildToVerticalBox(SpHeader)->SetPadding(FMargin(0, Part.EffectRows.IsEmpty() ? 1 / Scale : 0.f, 0, 3 / Scale));

                    for (int32 SIdx = 0; SIdx < Part.SpecialNotes.Num(); ++SIdx)
                    {
                        const auto& NotePair = Part.SpecialNotes[SIdx];
                        auto* SpItem = WidgetTree->ConstructWidget<UVerticalBox>();
                        PStack->AddChildToVerticalBox(SpItem)->SetPadding(FMargin(0, SIdx > 0 ? 4 / Scale : 0.f, 0, 0));

                        if (!NotePair.Key.IsEmpty())
                        {
                            auto* Tag = Text(TEXT("◆ ") + NotePair.Key, 10.8f, ColdSteelUI::CornerCrafted, true);
                            WrapDossierParagraph(Tag, PartInnerW);
                            SpItem->AddChildToVerticalBox(Tag)->SetPadding(FMargin(0, 0, 0, 1.5f / Scale));
                        }
                        auto* NoteTxt = Text(NotePair.Value->Value, 10.8f, ColdSteelUI::ItemTooltipSecondary);
                        const float Indent = NotePair.Key.IsEmpty() ? 0.f : 10 / Scale;
                        WrapDossierParagraph(NoteTxt, PartInnerW - Indent);
                        NoteTxt->SetLineHeightPercentage(1.26f);
                        SpItem->AddChildToVerticalBox(NoteTxt)->SetPadding(FMargin(Indent, 0, 0, 0));
                    }
                }
            }

            // Compact 2-Column Table for 合计改造数值 (cuts height in half, zero cramped overflow!)
            if (!TotalRows.IsEmpty())
            {
                AddRule(Box, 7, 5, true, false);
                auto* TotHdr = Text(TEXT("合计改造数值"), 11.5f, ColdSteelUI::CornerCrafted, true);
                TotHdr->SetWrapTextAt(InnerW);
                Box->AddChildToVerticalBox(TotHdr)->SetPadding(FMargin(0, 0, 0, 4 / Scale));

                const int32 TCols = InnerW * Scale >= 300.f ? 2 : 1;
                const float TGap = TCols > 1 ? 12.f / Scale : 0.f;
                for (int32 TI = 0; TI < TotalRows.Num(); TI += TCols)
                {
                    auto* PairRow = WidgetTree->ConstructWidget<UHorizontalBox>();
                    Box->AddChildToVerticalBox(PairRow)->SetPadding(FMargin(0, 2 / Scale));
                    for (int32 CIdx = 0; CIdx < TCols; ++CIdx)
                    {
                        if (TI + CIdx < TotalRows.Num())
                        {
                            const FRow& R = *TotalRows[TI + CIdx];
                            auto* Cell = WidgetTree->ConstructWidget<UHorizontalBox>();
                            auto* CSlot = PairRow->AddChildToHorizontalBox(Cell);
                            CSlot->SetSize(WingFill(1.f));
                            if (TCols > 1) CSlot->SetPadding(FMargin(CIdx == 0 ? 0.f : TGap * 0.5f, 0, CIdx == 0 ? TGap * 0.5f : 0.f, 0));

                            auto* Lbl = Text(ConciseModLabel(R.Label), 11.f, ColdSteelUI::ItemTooltipSecondary);
                            Lbl->SetAutoWrapText(false); Lbl->SetWrapTextAt(0.f);
                            Lbl->SetTextOverflowPolicy(ETextOverflowPolicy::Ellipsis);
                            Cell->AddChildToHorizontalBox(Lbl)->SetSize(WingFill(0.56f));

                            const FLinearColor Col = R.Tone > 0 ? ColdSteelUI::ItemTooltipPositive : R.Tone < 0 ? ColdSteelUI::ItemTooltipNegative : ColdSteelUI::ItemTooltipText;
                            auto* Val = MonoText(R.Value, 11.f, Col, R.Tone != 0);
                            Val->SetAutoWrapText(false); Val->SetWrapTextAt(0.f);
                            Val->SetTextOverflowPolicy(ETextOverflowPolicy::Ellipsis);
                            Val->SetJustification(ETextJustify::Right);
                            Cell->AddChildToHorizontalBox(Val)->SetSize(WingFill(0.44f));
                            BindDetailValue(R, Val);
                        }
                        else
                        {
                            auto* Empty = WidgetTree->ConstructWidget<USizeBox>();
                            PairRow->AddChildToHorizontalBox(Empty)->SetSize(WingFill(1.f));
                        }
                    }
                    if (TI + TCols < TotalRows.Num()) AddRule(Box, 0, 0, false, true);
                }
            }
        }
        else
        {
            // Innate special card (e.g. 武器自带效果 · 侵蚀)
            UVerticalBox* Box = MakeRightCard(
                CardData.Title, TEXT("固有特效"),
                ColdSteelUI::ItemTooltipGold,
                ColdSteelUI::ItemTooltipSubCard);
            for (const auto& R : CardData.Rows)
            {
                if (R.bSection) continue;
                auto* Line = Text(R.Label.IsEmpty() ? R.Value : (R.Label + TEXT("：") + R.Value), 11.5f, ColdSteelUI::ItemTooltipText);
                WrapDossierParagraph(Line, InnerW); Line->SetLineHeightPercentage(1.26f);
                Box->AddChildToVerticalBox(Line)->SetPadding(FMargin(0, 1.5f / Scale));
                BindDetailValue(R, Line);
            }
        }
    }

    // 2. Spellbook Dedicated Focus Synergy Card (fills right wing meaningfully when no mod slots exist)
    if (Presentation.DetailKind == ColdSteelDetail::EKind::Spellbook && !bHasModCard)
    {
        UVerticalBox* Box = MakeRightCard(
            TEXT("专注状态 · 收益与风险速览"), TEXT("无多槽改造 · 专设协同卡"),
            ColdSteelUI::ItemTooltipFocus,
            FLinearColor::FromSRGBColor(FColor(28, 23, 50, 210)));

        auto AddFocusLine = [&](const TCHAR* K, const FString& V, const FLinearColor& Col)
        {
            auto* Line = WidgetTree->ConstructWidget<UHorizontalBox>();
            Box->AddChildToVerticalBox(Line)->SetPadding(FMargin(0, 2 / Scale));
            auto* Lbl = Text(K, 11.5f, ColdSteelUI::ItemTooltipSecondary);
            Lbl->SetWrapTextAt(InnerW * 0.42f);
            Line->AddChildToHorizontalBox(Lbl)->SetSize(WingFill(0.42f));
            auto* Val = Text(V, 11.5f, Col, true);
            Val->SetWrapTextAt(InnerW * 0.58f); Val->SetJustification(ETextJustify::Right);
            Line->AddChildToHorizontalBox(Val)->SetSize(WingFill(0.58f));
        };

        FString CastVal = TEXT("+100%"), CostVal = TEXT("-25%"), MoveVal = TEXT("-33%"), IntVal = TEXT("-25% 最大法力");
        for (const auto& S : Presentation.Summary)
        {
            if (S.FieldId == ColdSteelDetail::Fields::FocusCastSpeed.Id) CastVal = S.Value;
            else if (S.FieldId == ColdSteelDetail::Fields::FocusManaCost.Id) CostVal = S.Value;
            else if (S.FieldId == ColdSteelDetail::Fields::FocusMoveSpeed.Id) MoveVal = S.Value;
            else if (S.FieldId == ColdSteelDetail::Fields::FocusInterruptPenalty.Id) IntVal = S.Value + TEXT(" 最大法力");
        }
        AddFocusLine(TEXT("触发条件"), TEXT("主手法杖 + 右键展开"), ColdSteelUI::ItemTooltipFocus);
        AddFocusLine(TEXT("施法速度"), CastVal, ColdSteelUI::ItemTooltipPositive);
        AddFocusLine(TEXT("魔法消耗"), CostVal, ColdSteelUI::ItemTooltipPositive);
        AddFocusLine(TEXT("移动速度"), MoveVal, ColdSteelUI::ItemTooltipNegative);
        AddFocusLine(TEXT("动作限制"), TEXT("禁用快速近战"), ColdSteelUI::ItemTooltipNegative);
        AddFocusLine(TEXT("受击打断"), IntVal, ColdSteelUI::ItemTooltipNegative);
    }

    // 2b. Tactical Throwable Dedicated Right-Wing Cards (Live Attribute Scaling + Controls + 3-Grenade Cross-Reference)
    if (Presentation.DetailKind == ColdSteelDetail::EKind::Throwable)
    {
        const FColdSteelItem* Shown = DisplayedItem();
        const EThrowableKind TKind = Shown ? ThrowableAssets::GetThrowableKind(Shown->Definition) : EThrowableKind::Frag;
        const double Wis = Model ? Model->Attribute(TEXT("wis")) : 10.;
        const double Dex = Model ? Model->Attribute(TEXT("dex")) : 10.;

        auto AddKV = [&](UVerticalBox* Box, const FString& K, const FString& V, const FLinearColor& Col, bool bMono = true)
        {
            auto* Line = WidgetTree->ConstructWidget<UHorizontalBox>();
            Box->AddChildToVerticalBox(Line)->SetPadding(FMargin(0, 2 / Scale));
            auto* Lbl = Text(K, 11.5f, ColdSteelUI::ItemTooltipSecondary);
            Lbl->SetWrapTextAt(InnerW * 0.44f);
            Line->AddChildToHorizontalBox(Lbl)->SetSize(WingFill(0.44f));
            auto* Val = bMono ? MonoText(V, 11.5f, Col, true) : Text(V, 11.5f, Col, true);
            Val->SetWrapTextAt(InnerW * 0.56f); Val->SetJustification(ETextJustify::Right);
            Line->AddChildToHorizontalBox(Val)->SetSize(WingFill(0.56f));
        };

        // Card 1: Live Attribute Breakdown (or Stun Target Breakdown)
        if (TKind == EThrowableKind::Frag)
        {
            const double WisGain = Wis * ThrowableAssets::DamageSpiritScale;
            const double DexGain = Dex * ThrowableAssets::DamageAgilityScale;
            const double Total = ThrowableAssets::ComputeMagicCenterDamage(Wis, Dex);
            const double Edge = FMath::FloorToDouble(Total * ThrowableAssets::DefaultEdgeScale);
            const double PlayerSplash = ThrowableAssets::ComputePlayerMagicCenterDamage(float(Total));
            UVerticalBox* Box = MakeRightCard(
                TEXT("实时属性收益拆解"), FString::Printf(TEXT("精神 %.0f · 敏捷 %.0f"), Wis, Dex),
                ColdSteelUI::ItemTooltipMagic,
                FLinearColor::FromSRGBColor(FColor(24, 24, 48, 210)));
            AddKV(Box, TEXT("载荷基础底值"), FString::Printf(TEXT("%.0f"), ThrowableAssets::DamageBase), ColdSteelUI::ItemTooltipText);
            AddKV(Box, FString::Printf(TEXT("精神主成长 (×%.0f)"), ThrowableAssets::DamageSpiritScale), FString::Printf(TEXT("+%.0f"), WisGain), ColdSteelUI::ItemTooltipPositive);
            AddKV(Box, FString::Printf(TEXT("敏捷副成长 (×%.0f)"), ThrowableAssets::DamageAgilityScale), FString::Printf(TEXT("+%.0f"), DexGain), ColdSteelUI::ItemTooltipPositive);
            AddRule(Box, 3, 3, true, false);
            AddKV(Box, TEXT("当前中心魔伤"), FString::Printf(TEXT("%.0f"), Total), ColdSteelUI::ItemTooltipMagic);
            AddKV(Box, TEXT("6.8 m 边缘保底"), FString::Printf(TEXT("%.0f（28%%）"), Edge), ColdSteelUI::ItemTooltipSecondary);
            AddKV(Box, TEXT("玩家波及预估"), FString::Printf(TEXT("%.0f（45%% · 魔防）"), PlayerSplash), ColdSteelUI::ItemTooltipNegative);
        }
        else if (TKind == EThrowableKind::Incendiary)
        {
            const double Burst = ThrowableAssets::ComputeIncendiaryBurstDamage(Wis, Dex);
            const double Tick = ThrowableAssets::ComputeIncendiaryTickDamage(Wis, Dex);
            const double Dps = Tick / FMath::Max(0.1, double(ThrowableAssets::IncendiaryTickInterval));
            const int32 Ticks = FMath::Max(1, FMath::RoundToInt(ThrowableAssets::IncendiaryBurnDuration / ThrowableAssets::IncendiaryTickInterval));
            const double FullBurn = Burst + Tick * Ticks;
            const double PlayerDps = ThrowableAssets::ComputeIncendiaryPlayerDamage(float(Tick)) / FMath::Max(0.1, double(ThrowableAssets::IncendiaryTickInterval));
            UVerticalBox* Box = MakeRightCard(
                TEXT("实时属性收益拆解"), FString::Printf(TEXT("精神 %.0f · 敏捷 %.0f"), Wis, Dex),
                FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("F08A4BFF"))),
                FLinearColor::FromSRGBColor(FColor(44, 24, 22, 210)));
            AddKV(Box, TEXT("精神主成长"), FString::Printf(TEXT("引爆 +%.0f · +%.1f/s"), Wis * ThrowableAssets::IncendiaryBurstSpiritScale, Wis * ThrowableAssets::IncendiaryTickSpiritScale * 2.), ColdSteelUI::ItemTooltipPositive);
            AddKV(Box, TEXT("敏捷副成长"), FString::Printf(TEXT("引爆 +%.0f · +%.1f/s"), Dex * ThrowableAssets::IncendiaryBurstAgilityScale, Dex * ThrowableAssets::IncendiaryTickAgilityScale * 2.), ColdSteelUI::ItemTooltipPositive);
            AddRule(Box, 3, 3, true, false);
            AddKV(Box, TEXT("引爆瞬间魔伤"), FString::Printf(TEXT("%.0f（底值 60）"), Burst), ColdSteelUI::ItemTooltipMagic);
            AddKV(Box, TEXT("持续火海秒伤"), FString::Printf(TEXT("%.0f / s（共 %d 次）"), Dps, Ticks), ColdSteelUI::ItemTooltipMagic);
            AddKV(Box, TEXT("理论满烧总伤"), FString::Printf(TEXT("%.0f"), FullBurn), ColdSteelUI::ItemTooltipGold);
            AddKV(Box, TEXT("玩家波及秒伤"), FString::Printf(TEXT("%.0f / s（38%%）"), PlayerDps), ColdSteelUI::ItemTooltipNegative);
        }
        else
        {
            UVerticalBox* Box = MakeRightCard(
                TEXT("控制判定与目标分级"), TEXT("非致命强控"),
                FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("6AD2FFFF"))),
                FLinearColor::FromSRGBColor(FColor(18, 34, 48, 210)));
            AddKV(Box, TEXT("普通目标眩晕"), FString::Printf(TEXT("%.1f s（打断施法）"), ThrowableAssets::StunBaseSeconds), ColdSteelUI::ItemTooltipPositive);
            AddKV(Box, TEXT("类人标签怪物"), FString::Printf(TEXT("%.1f s（+%.1f s）"), ThrowableAssets::StunBaseSeconds + ThrowableAssets::StunHumanoidBonusSeconds, ThrowableAssets::StunHumanoidBonusSeconds), ColdSteelUI::ItemTooltipMagic);
            AddKV(Box, TEXT("有效震撼半径"), FString::Printf(TEXT("%.1f m · 180 dB"), ThrowableAssets::StunRadiusCm / 100.), ColdSteelUI::ItemTooltipGold);
            AddKV(Box, TEXT("引信与反弹"), FString::Printf(TEXT("%.1f s · 撞墙反弹"), ThrowableAssets::StunFuseSeconds), ColdSteelUI::ItemTooltipText);
            AddKV(Box, TEXT("玩家波及警示"), FString::Printf(TEXT("%.1f s 眩晕 + 白屏"), ThrowableAssets::StunBaseSeconds), ColdSteelUI::ItemTooltipNegative);
        }

        // Card 2: Tactical Controls Quick Reference
        {
            UVerticalBox* Box = MakeRightCard(
                TEXT("战术投掷与操作速览"), TEXT("快捷栏 / 手持双模式"),
                ColdSteelUI::ItemTooltipGold,
                ColdSteelUI::ItemTooltipSubCard);
            AddKV(Box, TEXT("快捷栏 1-0"), TEXT("点按速投 · 长按红线瞄准"), ColdSteelUI::ItemTooltipText, false);
            AddKV(Box, TEXT("背包右键"), TEXT("手持待机 · 左键投掷"), ColdSteelUI::ItemTooltipText, false);
            AddKV(Box, TEXT("拔销温雷"), TEXT("长按蓄力控制空爆/瞬爆"), ColdSteelUI::ItemTooltipGold, false);
            AddKV(Box, TEXT("安全取消"), TEXT("瞄准中按右键插回保险销"), ColdSteelUI::ItemTooltipPositive, false);
            AddKV(Box, TEXT("自动收起"), TEXT("滚轮 / 施法 / 喝药自动放下"), ColdSteelUI::ItemTooltipMuted, false);
        }

        // Card 3: Live 3-Throwable Role Comparison at current player stats
        {
            const double FragLive = ThrowableAssets::ComputeMagicCenterDamage(Wis, Dex);
            const double BurnDpsLive = ThrowableAssets::ComputeIncendiaryTickDamage(Wis, Dex) / FMath::Max(0.1, double(ThrowableAssets::IncendiaryTickInterval));
            UVerticalBox* Box = MakeRightCard(
                TEXT("同类投掷物横向定位"), TEXT("按当前属性实算"),
                ColdSteelUI::CornerCrafted,
                FLinearColor::FromSRGBColor(FColor(16, 30, 32, 198)));
            AddKV(Box, TKind == EThrowableKind::Frag ? TEXT("◆ XM-108 破片") : TEXT("XM-108 破片"),
                FString::Printf(TEXT("中心 %.0f · 6.8 m · 3.5 s"), FragLive),
                TKind == EThrowableKind::Frag ? ColdSteelUI::ItemTooltipGold : ColdSteelUI::ItemTooltipSecondary);
            AddKV(Box, TKind == EThrowableKind::Incendiary ? TEXT("◆ M-440 燃烧") : TEXT("M-440 燃烧"),
                FString::Printf(TEXT("%.0f/s×7s · 4.6 m · 撞击爆"), BurnDpsLive),
                TKind == EThrowableKind::Incendiary ? ColdSteelUI::ItemTooltipGold : ColdSteelUI::ItemTooltipSecondary);
            AddKV(Box, TKind == EThrowableKind::Stun ? TEXT("◆ M-84X 震撼") : TEXT("M-84X 震撼"),
                TEXT("眩晕 3/4 s · 7.2 m · 1.8 s"),
                TKind == EThrowableKind::Stun ? ColdSteelUI::ItemTooltipGold : ColdSteelUI::ItemTooltipSecondary);
        }
        return;
    }

    // 3. Complete Equipment Comparison Card (zero truncation, gains + drawbacks both intact)
    TArray<const FRow*> Diffs;
    for (const auto& R : Presentation.Comparison)
        if (R.Tone != 0) Diffs.Add(&R);

    Diffs.StableSort([this](const FRow& A, const FRow& B) {
        return ColdSteelDetail::ComparisonRank(Presentation.DetailKind, A.FieldId) <
               ColdSteelDetail::ComparisonRank(Presentation.DetailKind, B.FieldId);
    });

    if (!Diffs.IsEmpty())
    {
        UVerticalBox* Box = MakeRightCard(
            TEXT("完整装备对比"), Presentation.ComparisonTitle,
            ColdSteelUI::ItemTooltipGold,
            ColdSteelUI::ItemTooltipSubCard);
        for (const FRow* R : Diffs)
        {
            auto* Line = WidgetTree->ConstructWidget<UHorizontalBox>();
            Box->AddChildToVerticalBox(Line)->SetPadding(FMargin(0, 2 / Scale));
            auto* Lbl = Text(R->Label, 11.5f, ColdSteelUI::ItemTooltipSecondary);
            Lbl->SetWrapTextAt(InnerW * 0.44f);
            Line->AddChildToHorizontalBox(Lbl)->SetSize(WingFill(0.44f));
            const FLinearColor Col = R->Tone > 0 ? ColdSteelUI::ItemTooltipPositive : ColdSteelUI::ItemTooltipNegative;
            auto* Val = MonoText(DetailDisplay(*R, EValueFormat::Parameter), 11.5f, Col, true);
            Val->SetWrapTextAt(InnerW * 0.56f); Val->SetJustification(ETextJustify::Right);
            Line->AddChildToHorizontalBox(Val)->SetSize(WingFill(0.56f));
            BindDetailValue(*R, Val, EValueFormat::Parameter);
        }
    }
    else if (!Presentation.ComparisonTitle.IsEmpty())
    {
        UVerticalBox* Box = MakeRightCard(
            TEXT("装备对比"), Presentation.ComparisonTitle,
            ColdSteelUI::ItemTooltipGold,
            ColdSteelUI::ItemTooltipSubCard);
        auto* Note = Text(
            Presentation.ComparisonTitle.Contains(TEXT("当前已装备"))
                ? TEXT("当前已装备此物品；核心条基准白线显示相对原厂未改基准的变化。")
                : TEXT("与当前槽位无差异项，或目标装备槽位为空。"),
            11.5f, ColdSteelUI::ItemTooltipMuted);
        WrapDossierParagraph(Note, InnerW); Note->SetLineHeightPercentage(1.3f);
        Box->AddChildToVerticalBox(Note);
    }
}
