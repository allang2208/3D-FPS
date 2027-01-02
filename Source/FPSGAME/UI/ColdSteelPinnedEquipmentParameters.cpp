#include "ColdSteelDetailRules.h"
#include "ColdSteelItemTooltip.h"
#include "ColdSteelUIStyle.h"
#include "ColdSteelWeaponText.h"
#include "../WorldGeneration/NewPlayerTutorialSubsystem.h"
#include "Blueprint/WidgetTree.h"
#include "Components/Border.h"
#include "Components/HorizontalBox.h"
#include "Components/HorizontalBoxSlot.h"
#include "Components/SizeBox.h"
#include "Components/TextBlock.h"
#include "Components/UniformGridPanel.h"
#include "Components/UniformGridSlot.h"
#include "Components/VerticalBox.h"
#include "Components/VerticalBoxSlot.h"

namespace
{
using FRow = FColdSteelTooltipRow;

FSlateChildSize ParamFill(float Weight = 1.f)
{
    FSlateChildSize Result(ESlateSizeRule::Fill);
    Result.Value = Weight;
    return Result;
}
}

FString UColdSteelItemTooltip::TypesetFormulaText(const FString& Source)
{
    FString Display;
    for (int32 I = 0; I < Source.Len(); ++I)
    {
        const TCHAR Ch = Source[I];
        if (Ch == TEXT('+') || Ch == TEXT('×'))
        {
            if (I > 0 && Source[I - 1] != TEXT(' ')) Display.AppendChar(TEXT(' '));
            Display.AppendChar(Ch);
            if (I + 1 < Source.Len() && Source[I + 1] != TEXT(' ')) Display.AppendChar(0x00A0);
        }
        else Display.AppendChar(Ch);
    }
    return Display;
}

FString UColdSteelItemTooltip::DetailDisplay(const FRow& Row, EValueFormat Format)
{
    if (Format == EValueFormat::Formula) return TypesetFormulaText(Row.Value);
    const FString& Raw = Format == EValueFormat::CompactParameter && !Row.CompactValue.IsEmpty() ? Row.CompactValue : Row.Value;
    return Raw.Replace(TEXT(" /100"), TEXT(" / 100"));
}

void UColdSteelItemTooltip::BuildDossierDetailedAndFormula(UVerticalBox* Left, float LeftWidth)
{
    using namespace ColdSteelDetail;

    // 1. Collect all detailed rows not already displayed in [1] Core Metrics, separating Formula rows cleanly.
    auto AlreadyInCore = [&](const FRow& R)
    {
        return Presentation.Summary.ContainsByPredicate([&](const FRow& Core)
        {
            return !Core.bSection && SameField(Core, R) && Core.Value == R.Value;
        });
    };

    TArray<const FRow*> CompactFields;
    TArray<const FRow*> WideNotes;
    TArray<const FRow*> FormulaRows;

    if (!Presentation.Cards.IsEmpty())
    {
        FName SectionId;
        FString SectionLabel;
        for (const auto& R : Presentation.Cards.Last().Rows)
        {
            if (R.bSection)
            {
                SectionId = R.FieldId;
                SectionLabel = R.Label;
                continue;
            }
            const ColdSteelDetail::FField* Field = Find(R.FieldId);
            if (R.bStacked && Field && Field->Group == EGroup::Formula)
            {
                FormulaRows.Add(&R);
                continue;
            }
            if (AlreadyInCore(R)) continue;
            // Skip redundant header echoes
            if (SectionId == TEXT("section:item_info") &&
                (R.FieldId == Fields::ItemType.Id || R.FieldId == Fields::WeaponType.Id))
            {
                continue;
            }
            // Skip Spellbook focus freeform notes here (moved cleanly into Section 3 Traits & Right Wing Focus Card)
            if (Presentation.DetailKind == EKind::Spellbook && SectionLabel == ColdSteelWeaponText::Focus && R.Label.IsEmpty())
            {
                continue;
            }
            if (R.bStacked || R.Label.IsEmpty() || R.Value.Len() > 26)
            {
                WideNotes.Add(&R);
            }
            else
            {
                CompactFields.Add(&R);
            }
        }
    }

    // 2. Category-specific Section [2] Header
    FString SectionTitle = TEXT("详细指标参数");
    FString SectionHint = TEXT("全参数常驻展开");
    switch (Presentation.DetailKind)
    {
    case EKind::Firearm:
        SectionTitle = TEXT("详细指标参数");
        SectionHint = TEXT("射击 · 操控 · 弹道 · 后坐实值");
        break;
    case EKind::Melee:
        SectionTitle = TEXT("详细指标参数");
        SectionHint = TEXT("连段 · 重击 · 格挡 · 弹反实值");
        break;
    case EKind::Shield:
        SectionTitle = TEXT("详细防务与持盾参数");
        SectionHint = TEXT("防务实值 · 技能 · 减伤全展开");
        break;
    case EKind::Staff:
        SectionTitle = TEXT("详细施法与挥杖参数");
        SectionHint = TEXT("施法增益 · 元素特效 · 挥杖实值");
        break;
    case EKind::Spellbook:
        SectionTitle = TEXT("详细施法与强化参数");
        SectionHint = TEXT("成长上限 · 槽位 · 专注倍率");
        break;
    case EKind::Bow:
        SectionTitle = TEXT("详细指标参数");
        SectionHint = TEXT("弓术 · 箭道 · 弹药实值");
        break;
    case EKind::Throwable:
        SectionTitle = TEXT("详细战术与爆破参数");
        SectionHint = TEXT("实值 · 衰减 · 弹道 · 波及全展开");
        break;
    default:
        SectionTitle = TEXT("详细指标参数");
        SectionHint = TEXT("全部实值参数");
        break;
    }

    UWidget* HeaderWidget = MakeSectionBadge(2, SectionTitle, SectionHint);
    ParamsAnchor = HeaderWidget;
    Left->AddChildToVerticalBox(HeaderWidget)->SetPadding(FMargin(0, 0, 0, 6 / Scale));

    // 3. Clean 2-Column Paired-Row Spec Card (replaces UUniformGridPanel so every row sizes tightly to its own height!)
    auto ConciseParamLabel = [](const FString& Raw) -> FString
    {
        if (Raw == TEXT("防御远程攻击时体力消耗")) return TEXT("防御远程耗体");
        if (Raw == TEXT("防御魔法攻击时体力消耗")) return TEXT("防御魔法耗体");
        if (Raw == TEXT("防御时返还近战伤害"))     return TEXT("近战反伤");
        if (Raw == TEXT("盾系武技冷却时间"))       return TEXT("盾技冷却");
        if (Raw == TEXT("复仇飞盾冷却时间"))       return TEXT("飞盾冷却");
        if (Raw == TEXT("非飞盾盾系武技伤害"))     return TEXT("近身盾技伤");
        if (Raw == TEXT("主手持枪后坐力"))         return TEXT("主枪后坐力");
        if (Raw == TEXT("主手持枪稳定性"))         return TEXT("主枪稳定性");
        if (Raw == TEXT("主手持枪换弹速度"))       return TEXT("主枪换弹速");
        if (Raw == TEXT("所有动作体力消耗"))       return TEXT("全动作耗体");
        if (Raw == TEXT("所有武技冷却时间"))       return TEXT("全武技冷却");
        if (Raw == TEXT("物理防御穿透"))           return TEXT("物理穿甲");
        if (Raw == TEXT("改造物理防御穿透"))       return TEXT("改造穿甲");
        return Raw;
    };

    if (!CompactFields.IsEmpty() || !WideNotes.IsEmpty())
    {
        auto* SpecCard = WidgetTree->ConstructWidget<UBorder>();
        SpecCard->SetBrush(ColdSteelUI::RoundedBrush(
            FLinearColor::FromSRGBColor(FColor(17, 24, 36, 178)),
            ColdSteelUI::ItemTooltipCardRadius / Scale,
            ColdSteelUI::ItemTooltipRule, 1.f / Scale));
        SpecCard->SetPadding(FMargin(11 / Scale, 6 / Scale));
        Left->AddChildToVerticalBox(SpecCard);

        auto* SpecStack = WidgetTree->ConstructWidget<UVerticalBox>();
        SpecCard->SetContent(SpecStack);
        const float InnerSpecW = FMath::Max(1.f, LeftWidth - 24 / Scale);
        const int32 Cols = InnerSpecW * Scale >= 330.f ? 2 : 1;
        const float ColGap = Cols > 1 ? 16.f / Scale : 0.f;

        auto BuildSpecCell = [&](UHorizontalBox* RowHost, const FRow& R, bool bFirstCol)
        {
            const ColdSteelDetail::FField* Field = Find(R.FieldId);
            const FString LabelText = ConciseParamLabel((Field && Field->Caption) ? FString(Field->Caption) : R.Label);
            const FString DisplayVal = DetailDisplay(R, EValueFormat::Parameter);

            auto* CellRow = WidgetTree->ConstructWidget<UHorizontalBox>();
            auto* CellSlot = RowHost->AddChildToHorizontalBox(CellRow);
            CellSlot->SetSize(ParamFill(1.f));
            CellSlot->SetVerticalAlignment(VAlign_Center);
            if (Cols > 1)
            {
                CellSlot->SetPadding(FMargin(bFirstCol ? 0.f : ColGap * 0.5f, 0.f, bFirstCol ? ColGap * 0.5f : 0.f, 0.f));
            }

            auto* Lbl = Text(LabelText, 11.5f, ColdSteelUI::ItemTooltipSecondary);
            Lbl->SetAutoWrapText(false);
            Lbl->SetWrapTextAt(0.f);
            Lbl->SetTextOverflowPolicy(ETextOverflowPolicy::Ellipsis);
            auto* LSlot = CellRow->AddChildToHorizontalBox(Lbl);
            LSlot->SetSize(ParamFill(0.52f));
            LSlot->SetVerticalAlignment(VAlign_Center);
            LSlot->SetPadding(FMargin(0, 0, 6 / Scale, 0));

            const FLinearColor ValCol =
                R.Tone > 0 ? ColdSteelUI::ItemTooltipPositive :
                R.Tone < 0 ? ColdSteelUI::ItemTooltipNegative :
                R.FieldId == Fields::AmmoAdjustedDamage.Id || R.FieldId == Fields::CriticalBonus.Id ? ColdSteelUI::ItemTooltipGold :
                ColdSteelUI::ItemTooltipText;
            auto* Val = MonoText(DisplayVal, 11.5f, ValCol, true);
            Val->SetAutoWrapText(false);
            Val->SetWrapTextAt(0.f);
            Val->SetTextOverflowPolicy(ETextOverflowPolicy::Ellipsis);
            Val->SetJustification(ETextJustify::Right);
            auto* VSlot = CellRow->AddChildToHorizontalBox(Val);
            VSlot->SetSize(ParamFill(0.48f));
            VSlot->SetVerticalAlignment(VAlign_Center);
            BindDetailValue(R, Val, EValueFormat::Parameter);
        };

        for (int32 I = 0; I < CompactFields.Num(); I += Cols)
        {
            auto* PairRow = WidgetTree->ConstructWidget<UHorizontalBox>();
            SpecStack->AddChildToVerticalBox(PairRow)->SetPadding(FMargin(0, 3.5f / Scale));
            BuildSpecCell(PairRow, *CompactFields[I], true);
            if (Cols > 1)
            {
                if (I + 1 < CompactFields.Num())
                {
                    BuildSpecCell(PairRow, *CompactFields[I + 1], false);
                }
                else
                {
                    auto* Spacer = WidgetTree->ConstructWidget<USizeBox>();
                    PairRow->AddChildToHorizontalBox(Spacer)->SetSize(ParamFill(1.f));
                }
            }
            if (I + Cols < CompactFields.Num() || !WideNotes.IsEmpty())
            {
                AddRule(SpecStack, 0, 0, false, true);
            }
        }

        // Full-width notes inside the same spec card
        for (int32 WIdx = 0; WIdx < WideNotes.Num(); ++WIdx)
        {
            const FRow* R = WideNotes[WIdx];
            auto* Line = WidgetTree->ConstructWidget<UHorizontalBox>();
            SpecStack->AddChildToVerticalBox(Line)->SetPadding(FMargin(0, 4 / Scale));
            if (!R->Label.IsEmpty())
            {
                auto* Lbl = Text(ConciseParamLabel(R->Label), 11.5f, ColdSteelUI::ItemTooltipSecondary);
                Lbl->SetWrapTextAt(InnerSpecW * 0.24f);
                Line->AddChildToHorizontalBox(Lbl)->SetSize(ParamFill(0.24f));
            }
            const FLinearColor Col = R->Tone > 0 ? ColdSteelUI::ItemTooltipPositive : R->Tone < 0 ? ColdSteelUI::ItemTooltipNegative : ColdSteelUI::ItemTooltipText;
            auto* Val = Text(R->Value, 11.5f, Col);
            Val->SetWrapTextAt(R->Label.IsEmpty() ? InnerSpecW : InnerSpecW * 0.76f);
            Val->SetLineHeightPercentage(1.24f);
            Line->AddChildToHorizontalBox(Val)->SetSize(ParamFill(R->Label.IsEmpty() ? 1.f : 0.76f));
            BindDetailValue(*R, Val);
            if (WIdx + 1 < WideNotes.Num()) AddRule(SpecStack, 0, 0, false, true);
        }
    }

    if (CompactFields.IsEmpty() && WideNotes.IsEmpty() && FormulaRows.IsEmpty())
    {
        Left->AddChildToVerticalBox(Text(TEXT("无额外战斗参数"), 12.f, ColdSteelUI::ItemTooltipMuted));
    }

    // 4. EMBEDDED FORMULA BOX DIRECTLY UNDERNEATH DETAILED PARAMS (User Requirement #3, zero collapse!)
    if (!FormulaRows.IsEmpty())
    {
        // For Staff, prioritize Magic Attack formulas at the top, followed by Melee Swing Attack formulas.
        if (Presentation.DetailKind == EKind::Staff)
        {
            FormulaRows.StableSort([](const FRow& A, const FRow& B)
            {
                auto Rank = [](FName Id) -> int32
                {
                    if (Id == Fields::EnhancedMagicFormula.Id) return 0;
                    if (Id == Fields::MagicAttackFormula.Id)   return 1;
                    if (Id == Fields::EnhancedAttackFormula.Id) return 2;
                    return 3;
                };
                return Rank(A.FieldId) < Rank(B.FieldId);
            });
        }

        const bool bHasDefense = FormulaRows.ContainsByPredicate([](const FRow* R) {
            return R->FieldId == Fields::PhysicalDefenseFormula.Id || R->FieldId == Fields::MagicDefenseFormula.Id;
        });
        const bool bHasMagic = FormulaRows.ContainsByPredicate([](const FRow* R) {
            return R->FieldId == Fields::MagicAttackFormula.Id || R->FieldId == Fields::EnhancedMagicFormula.Id;
        });
        const bool bHasAttack = FormulaRows.ContainsByPredicate([](const FRow* R) {
            return R->FieldId == Fields::AttackFormula.Id || R->FieldId == Fields::EnhancedAttackFormula.Id;
        });

        const bool bHasThrow = FormulaRows.ContainsByPredicate([](const FRow* R) {
            return R->FieldId == Fields::ThrowFormula.Id || R->FieldId == Fields::ThrowFormulaSecondary.Id || R->FieldId == Fields::ThrowFormulaTertiary.Id;
        });

        FString FormulaTitle = TEXT("攻击力计算公式");
        if (bHasThrow) FormulaTitle = TEXT("投掷物伤害与控制公式");
        else if (bHasDefense && !bHasAttack) FormulaTitle = TEXT("防御计算公式");
        else if (bHasMagic && bHasAttack) FormulaTitle = TEXT("魔攻与挥杖攻击力公式");
        else if (bHasMagic && !bHasAttack) FormulaTitle = TEXT("魔攻计算公式");

        bool bHasLevelVar = false;
        for (const FRow* R : FormulaRows)
            bHasLevelVar |= R->Value.Contains(TEXT("L"), ESearchCase::CaseSensitive);

        const bool bTutFormulaHighlight = UNewPlayerTutorialSubsystem::IsStatusTutorialActive(GetWorld()) && (bHasAttack || bHasMagic);

        auto* FormulaBox = WidgetTree->ConstructWidget<UBorder>();
        FormulaBox->SetBrush(ColdSteelUI::RoundedBrush(
            bTutFormulaHighlight
                ? FLinearColor(ColdSteelUI::HUDGold.R, ColdSteelUI::HUDGold.G, ColdSteelUI::HUDGold.B, 0.14f)
                : FLinearColor::FromSRGBColor(FColor(12, 18, 28, 236)),
            ColdSteelUI::ItemTooltipCardRadius / Scale,
            bTutFormulaHighlight
                ? ColdSteelUI::HUDGoldLight
                : ColdSteelUI::HUDGold.CopyWithNewOpacity(0.42f),
            (bTutFormulaHighlight ? 2.2f : 1.f) / Scale));
        FormulaBox->SetPadding(FMargin(12 / Scale, 9 / Scale));
        FormulaAnchor = FormulaBox;
        Left->AddChildToVerticalBox(FormulaBox)->SetPadding(FMargin(0, 8 / Scale, 0, 0));

        auto* FStack = WidgetTree->ConstructWidget<UVerticalBox>();
        FormulaBox->SetContent(FStack);
        const float FInnerW = FMath::Max(1.f, LeftWidth - 24 / Scale);

        if (bTutFormulaHighlight)
        {
            auto* TutTag = WidgetTree->ConstructWidget<UBorder>();
            TutTag->SetBrush(ColdSteelUI::RoundedBrush(
                FLinearColor::FromSRGBColor(FColor(34, 27, 15, 235)),
                4.f / Scale, ColdSteelUI::HUDGold, 1.f / Scale));
            TutTag->SetPadding(FMargin(8 / Scale, 4 / Scale));
            auto* TutTxt = Text(TEXT("✦ 武器属性挂钩指引 · 此处可看攻击力受哪项属性加成，按 [P] 自由加点"), 11.f, ColdSteelUI::HUDGoldLight, true);
            TutTxt->SetWrapTextAt(FMath::Max(1.f, FInnerW - 16 / Scale));
            TutTag->SetContent(TutTxt);
            FStack->AddChildToVerticalBox(TutTag)->SetPadding(FMargin(0, 0, 0, 6 / Scale));
        }

        auto* FHdr = WidgetTree->ConstructWidget<UHorizontalBox>();
        FStack->AddChildToVerticalBox(FHdr)->SetPadding(FMargin(0, 0, 0, 4 / Scale));
        auto* FT = Text(FormulaTitle, 11.5f, ColdSteelUI::ItemTooltipGold, true);
        FT->SetWrapTextAt(FInnerW * 0.55f);
        FHdr->AddChildToHorizontalBox(FT)->SetSize(ParamFill(1.f));
        if (bHasLevelVar)
        {
            const FString LevelNote = Presentation.EnhancementLevel > 0
                ? FString::Printf(TEXT("L = 强化等级（当前 L=%d）"), Presentation.EnhancementLevel)
                : TEXT("L = 强化等级");
            auto* LN = Text(LevelNote, 10.5f, ColdSteelUI::ItemTooltipMuted);
            LN->SetWrapTextAt(0.f); LN->SetJustification(ETextJustify::Right);
            FHdr->AddChildToHorizontalBox(LN);
        }

        for (const FRow* R : FormulaRows)
        {
            const ColdSteelDetail::FField* Field = Find(R->FieldId);
            const FString Tag = (Field && Field->Caption) ? FString(Field->Caption) : R->Label;
            const bool bMagicExpr =
                R->FieldId == Fields::MagicAttackFormula.Id ||
                R->FieldId == Fields::EnhancedMagicFormula.Id ||
                R->FieldId == Fields::MagicDefenseFormula.Id ||
                (R->FieldId == Fields::ThrowFormula.Id && Presentation.DetailKind == EKind::Throwable);

            auto* Line = WidgetTree->ConstructWidget<UHorizontalBox>();
            FStack->AddChildToVerticalBox(Line)->SetPadding(FMargin(0, 2 / Scale));

            auto* TagBox = WidgetTree->ConstructWidget<USizeBox>();
            TagBox->SetWidthOverride(86 / Scale);
            auto* TagTxt = Text(Tag, 11.f, bMagicExpr ? ColdSteelUI::ItemTooltipMagic : ColdSteelUI::ItemTooltipSecondary);
            TagTxt->SetWrapTextAt(82 / Scale);
            TagBox->SetContent(TagTxt);
            Line->AddChildToHorizontalBox(TagBox)->SetVerticalAlignment(VAlign_Top);

            auto* Expr = MonoText(TypesetFormulaText(R->Value), 11.5f, bMagicExpr ? ColdSteelUI::ItemTooltipMagic : ColdSteelUI::ItemTooltipText, true);
            Expr->SetWrapTextAt(FMath::Max(1.f, FInnerW - 90 / Scale));
            Expr->SetLineHeightPercentage(1.26f);
            Line->AddChildToHorizontalBox(Expr)->SetSize(ParamFill(1.f));
            BindDetailValue(*R, Expr, EValueFormat::Formula);
        }
    }
}
