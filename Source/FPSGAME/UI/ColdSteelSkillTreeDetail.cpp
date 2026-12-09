// Right detail column of the skill tree screen (DetailWidth, 480–760 px): skill detail, specialization node detail, spec effect table.
#include "ColdSteelSkillTreeScreen.h"
#include "Blueprint/WidgetLayoutLibrary.h"
#include "Widgets/Layout/SDPIScaler.h"
#include "ColdSteelSkillPage.h"
#include "ColdSteelMagicQuickCast.h"
#include "ColdSteelStatusModel.h"
#include "ColdSteelScrollBar.h"
#include "ColdSteelUIStyle.h"
#include "ColdSteelQuickBarTypes.h"
#include "../Skills/ColdSteelSkillTree.h"
#include "../Skills/ColdSteelSkillRules.h"
#include "../Skills/ElementalArrowTypes.h"
#include "Widgets/Images/SImage.h"
#include "Widgets/Input/SButton.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/Layout/SScrollBox.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/SOverlay.h"
#include "Widgets/Text/STextBlock.h"


TSharedRef<SWidget> UColdSteelSkillTreeScreen::Label(const FString& Text, float Px, const FLinearColor& Color, bool bMedium, bool bWrap) const
{
    return ColdSteelTreePanel::Label(Text, Px, Color, bMedium, bWrap);
}
TSharedRef<SWidget> UColdSteelSkillTreeScreen::Section(const FString& Title, const FString& Count, TSharedRef<SWidget> Body) const
{
    return ColdSteelTreePanel::Section(Title, Count, Body);
}
TSharedRef<SWidget> UColdSteelSkillTreeScreen::Requirement(const ColdSteelSkillTree::FRequirement& R, bool bSpecPage)
{ using namespace ColdSteelUI; using namespace ColdSteelSkillTree;
    const FColdSteelProfile& P = Model->ProfileView();
    const bool bMet = bSpecPage ? SpecRequirementMet(P, SpecSkill, R) : RequirementMet(P, R);
    int32 Have = 0;
    switch(R.Kind)
    {
    case EReqKind::CharacterLevel: Have = P.Level; break;
    case EReqKind::PointsInvested: Have = SpecPointsSpent(P, SpecSkill); break;
    case EReqKind::AnyOf: for(FName Id : R.Skills) Have = FMath::Max(Have, bSpecPage ? SpecRank(P, SpecSkill, Id) : SkillLevel(P, Id)); break;
    default: Have = bSpecPage ? SpecRank(P, SpecSkill, R.Skills[0]) : SkillLevel(P, R.Skills[0]);
    }
    const FName Target = R.Kind == EReqKind::Skill ? R.Skills[0] : NAME_None;
    const FSlateBrush* Img = !bSpecPage && R.Skills.Num() ? Icon(Model->DevelopmentSkillDefinition(R.Skills[0]).Icon) : nullptr;
    FString Sub = R.Kind == EReqKind::CharacterLevel ? FString::Printf(TEXT("当前角色等级 %d"), P.Level)
        : R.Kind == EReqKind::PointsInvested ? FString::Printf(TEXT("当前已投入 %d 点"), Have)
        : Have > 0 ? (bSpecPage ? FString::Printf(TEXT("当前 %d 级"), Have) : FString::Printf(TEXT("当前 Lv %d"), Have)) : FString(bSpecPage ? TEXT("尚未投入") : TEXT("尚未习得"));
    if(R.bCrossBranch) Sub = TEXT("跨系前置 · ") + Sub;
    auto Row = SNew(SBorder).BorderImage(bMet ? &TreeStyle.RowMetBrush : &TreeStyle.RowBrush).Padding(FMargin(10, 7, 12, 7))
    [
        SNew(SHorizontalBox)
        + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, 10, 0)[Label(bMet ? TEXT("√") : TEXT("×"), 14, bMet ? HUDGoldLight : TextTertiary, true)]
        + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, 10, 0)
            [SNew(SBox).WidthOverride(28).HeightOverride(28).Visibility(Img ? EVisibility::HitTestInvisible : EVisibility::Collapsed)[SNew(SImage).Image(Img)]]
        + SHorizontalBox::Slot().FillWidth(1).VAlign(VAlign_Center)[SNew(SVerticalBox)
            + SVerticalBox::Slot().AutoHeight()[Label(RequirementText(R, bSpecPage), 14, TextPrimary, false, true)]
            + SVerticalBox::Slot().AutoHeight().Padding(0, 2, 0, 0)[Label(Sub, 12, TextTertiary)]]
        + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(8, 0, 0, 0)
            [SNew(STextBlock).Text(FText::FromString(FString::Printf(TEXT("%d / %d"), Have, R.Level))).Font(NumberFont(14 * .75f, true)).ColorAndOpacity(bMet ? HUDGoldLight : TextSecondary)]
    ];
    if(Target.IsNone()) return Row;
    return SNew(SButton).ButtonStyle(&TreeStyle.Quiet).ContentPadding(0).OnClicked_Lambda([this, Target, bSpecPage] { if(bSpecPage) SelectSpecNode(Target); else Select(Target); return FReply::Handled(); })[Row];
}

float UColdSteelSkillTreeScreen::DetailWidth() const
{
    return ColdSteelTreePanel::DetailWidth(this);
}

TSharedRef<SWidget> UColdSteelSkillTreeScreen::BuildSkillDetail()
{ using namespace ColdSteelUI; using namespace ColdSteelSkillTree;
    if(!Model) return SNullWidget::NullWidget;
    const FNode* N = Get().Find(Selected); if(!N) return SNullWidget::NullWidget;
    const FColdSteelProfile& P = Model->ProfileView();
    const auto& D = Model->DevelopmentSkillDefinition(Selected);
    const SColdSteelSkillTreeCanvas::EStatus St = SkillStatus(Selected);
    const int32 Level = SkillLevel(P, Selected);
    int32 Met = 0; for(const auto& R : N->Requires) Met += RequirementMet(P, R) ? 1 : 0;
    const FBranch* B = Get().FindBranch(N->Branch);
    static const TCHAR* Tier[] = { TEXT("根基"), TEXT("初级 I"), TEXT("中级 II"), TEXT("高级 III"), TEXT("终极 IV") };
    static const TMap<FString, FString> Kinds = { { TEXT("magic"), TEXT("魔法") }, { TEXT("martial"), TEXT("武技") }, { TEXT("mastery"), TEXT("精通") }, { TEXT("general"), TEXT("通用") }, { TEXT("life"), TEXT("生活") } };
    const bool bLearned = St == SColdSteelSkillTreeCanvas::EStatus::Learned || St == SColdSteelSkillTreeCanvas::EStatus::Maxed;
    const bool bTrainer = Selected==TEXT("holyLight")&&!bLearned;
    const FString StatusText = bTrainer ? TEXT("修女传授") : St == SColdSteelSkillTreeCanvas::EStatus::Locked ? TEXT("未解锁") : St == SColdSteelSkillTreeCanvas::EStatus::Available ? TEXT("可免费习得")
        : St == SColdSteelSkillTreeCanvas::EStatus::Maxed ? TEXT("已满级") : TEXT("已习得");
    const FRequirement* FirstUnmet = N->Requires.FindByPredicate([&](const ColdSteelSkillTree::FRequirement& R) { return !RequirementMet(P, R); });
    float Bar = 0; FString Value, Note;
    if(bLearned)
    {
        const int32 Need = ColdSteelSkills::ExperienceRequired(D, Level), Xp = P.Skills.Contains(Selected) ? P.Skills[Selected].Experience : 0;
        Bar = St == SColdSteelSkillTreeCanvas::EStatus::Maxed ? 1.f : Need > 0 ? float(Xp) / Need : 0.f;
        Value = FString::Printf(TEXT("Lv %d / %d"), Level, D.MaxLevel);
        Note = St == SColdSteelSkillTreeCanvas::EStatus::Maxed ? TEXT("已达到等级上限，停止积累修炼经验") : FString::Printf(TEXT("修炼经验 %d / %d"), Xp, Need);
    }
    else
    {
        Bar = N->Requires.Num() ? float(Met) / N->Requires.Num() : 1.f;
        Value = FString::Printf(TEXT("%d / %d 项条件"), Met, N->Requires.Num());
        Note = FirstUnmet ? RequirementText(*FirstUnmet, false) + TEXT("后可以免费习得") : TEXT("条件已满足，习得不消耗资源，从 Lv 1 开始修炼");
        if(bTrainer) Note=TEXT("角色达到 Lv15 后，前往教堂与修女交谈学习圣光");
    }
    // 2026-11-17 wide column (DetailWidth, 28 px gutters): head + description + state card, then the sections
    // in reading order — learned: 专精, 技能详情, 解锁条件 | 后续技能; not learned: 解锁条件 | 后续技能 first.
    const float Inner = DetailWidth() - 56 - 10; // gutters + room for the scroll bar
    const bool bTwoColumn = Inner >= 600;
    auto Body = SNew(SVerticalBox);
    Body->AddSlot().AutoHeight()[ColdSteelTreePanel::DetailHead(TreeStyle,
        SNew(SImage).Image(Icon(D.Icon)).ColorAndOpacity(St == SColdSteelSkillTreeCanvas::EStatus::Locked ? FLinearColor(.45f, .45f, .45f) : FLinearColor::White),
        FString::Printf(TEXT("%s · %s"), B ? *B->Name : TEXT(""), Tier[FMath::Clamp(N->Tier, 0, 4)]), D.Name,
        (N->bActive ? TEXT("主动") : TEXT("被动")) + Kinds.FindRef(N->Kind))];
    // what the skill does (rules and formulas stay on the old full page)
    if(!D.Description.IsEmpty())
        Body->AddSlot().AutoHeight().Padding(0, 18, 0, 0)[Label(D.Description, 14, TextSecondary, false, true)];
    Body->AddSlot().AutoHeight().Padding(0, 22, 0, 0)[ColdSteelTreePanel::Progress(TreeStyle, StatusText, Value, Note, Bar,
        bLearned ? HUDGoldLight : St == SColdSteelSkillTreeCanvas::EStatus::Available ? TextPrimary : TextSecondary,
        bLearned ? HUDGold : St == SColdSteelSkillTreeCanvas::EStatus::Available ? Accent : Gray(222, 90))];
    // requirements
    auto Reqs = SNew(SVerticalBox);
    if(N->Requires.IsEmpty()) Reqs->AddSlot().AutoHeight()[SNew(SBorder).BorderImage(&TreeStyle.RowMetBrush).Padding(FMargin(12, 9))
        [Label(N->Tier == 0 ? TEXT("根基技能，默认习得，所有路线共用") : TEXT("初级技能，没有前置条件，是本系的起点"), 14, TextSecondary, false, true)]];
    for(const auto& R : N->Requires) Reqs->AddSlot().AutoHeight().Padding(0, 0, 0, 6)[Requirement(R, false)];
    const TSharedRef<SWidget> ReqSection = Section(TEXT("解锁条件"), FString::Printf(TEXT("%d / %d"), Met, N->Requires.Num()), Reqs);
    // specialization entry (golden pulsing highlight card whenever free specialization points are available)
    TSharedPtr<SWidget> SpecSection;
    if(const FSpec* Spec = FindSpec(Selected))
    {
        FString Rows; for(const auto& R : Spec->Rows) Rows += (Rows.IsEmpty() ? TEXT("") : TEXT(" / ")) + R.Name;
        const FName Id = Selected;
        const int32 FreePts = Model->SpecPointsFree(Id);
        const bool bPulseGold = bLearned && FreePts > 0;
        TSharedPtr<SWidget> SpecEntryButton;
        if(bPulseGold)
        {
            auto Pulse = [this]() -> float { return .5f + .5f * FMath::Sin(SpecPulseTime * 3.4f); };
            SpecEntryButton = SNew(SOverlay)
                + SOverlay::Slot().Padding(FMargin(-3.f))
                [
                    SNew(SBorder)
                    .BorderImage(&SpecGlowBrush)
                    .BorderBackgroundColor_Lambda([Pulse]() {
                        const float T = Pulse();
                        return FSlateColor(FLinearColor(HUDGoldLight.R, HUDGoldLight.G, HUDGoldLight.B, .10f + .26f * T));
                    })
                ]
                + SOverlay::Slot()
                [
                    SNew(SBorder)
                    .BorderImage(&SpecFrameBrush)
                    .Padding(FMargin(1.5f))
                    .BorderBackgroundColor_Lambda([Pulse]() {
                        const float T = Pulse();
                        FLinearColor C = FMath::Lerp(HUDGold, HUDGoldLight, T);
                        C.A = .68f + .32f * T;
                        return FSlateColor(C);
                    })
                    [
                        SNew(SBorder)
                        .BorderImage(&SpecFillBrush)
                        .Padding(0)
                        .BorderBackgroundColor_Lambda([Pulse]() {
                            const float T = Pulse();
                            return FSlateColor(FLinearColor(.17f + .11f * T, .13f + .085f * T, .05f + .035f * T, .96f));
                        })
                        [
                            SNew(SButton)
                            .ButtonStyle(&TreeStyle.Quiet)
                            .ContentPadding(FMargin(12, 10))
                            .OnClicked_Lambda([this, Id] { OpenSpec(Id); return FReply::Handled(); })
                            [
                                SNew(SHorizontalBox)
                                + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, 12, 0)
                                [
                                    SNew(SBorder)
                                    .BorderImage(&SpecBadgeBrush)
                                    .Padding(FMargin(10, 4))
                                    .BorderBackgroundColor_Lambda([Pulse]() {
                                        return FSlateColor(FMath::Lerp(HUDGold, HUDGoldLight, Pulse()));
                                    })
                                    [
                                        SNew(STextBlock)
                                        .Text(FText::AsNumber(FreePts))
                                        .Font(NumberFont(20 * .75f, true))
                                        .ColorAndOpacity(Gray(18))
                                    ]
                                ]
                                + SHorizontalBox::Slot().FillWidth(1).VAlign(VAlign_Center)
                                [
                                    SNew(SVerticalBox)
                                    + SVerticalBox::Slot().AutoHeight()
                                    [
                                        SNew(SHorizontalBox)
                                        + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
                                        [
                                            SNew(STextBlock)
                                            .Text(FText::FromString(FString::Printf(TEXT("打开%s专精"), *D.Name)))
                                            .Font(TextFont(14 * .75f, true))
                                            .ColorAndOpacity_Lambda([Pulse]() {
                                                return FSlateColor(FMath::Lerp(HUDGoldLight, FLinearColor::White, Pulse() * .45f));
                                            })
                                        ]
                                        + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(8, 0, 0, 0)
                                        [
                                            SNew(SBorder)
                                            .BorderImage(&SpecBadgeBrush)
                                            .Padding(FMargin(6, 1))
                                            .BorderBackgroundColor_Lambda([Pulse]() {
                                                const float T = Pulse();
                                                return FSlateColor(FLinearColor(HUDGoldLight.R, HUDGoldLight.G, HUDGoldLight.B, .18f + .20f * T));
                                            })
                                            [
                                                Label(TEXT("可分配"), 11, HUDGoldLight, true)
                                            ]
                                        ]
                                    ]
                                    + SVerticalBox::Slot().AutoHeight().Padding(0, 2, 0, 0)
                                    [
                                        Label(FString::Printf(TEXT("可用 %d 点 · 已投入 %d / 获得 %d · %s"), FreePts, SpecPointsSpent(P, Id), SpecPointsEarned(P, Id), *Rows), 12, TextSecondary, false, true)
                                    ]
                                ]
                                + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
                                [
                                    SNew(STextBlock)
                                    .Text(FText::FromString(TEXT("›")))
                                    .Font(TextFont(24 * .75f, true))
                                    .ColorAndOpacity_Lambda([Pulse]() {
                                        return FSlateColor(FMath::Lerp(HUDGold, HUDGoldLight, Pulse()));
                                    })
                                ]
                            ]
                        ]
                    ]
                ];
        }
        else
        {
            SpecEntryButton = SNew(SButton).ButtonStyle(&TreeStyle.Muted).IsEnabled(bLearned).ContentPadding(FMargin(12, 10)).OnClicked_Lambda([this, Id] { OpenSpec(Id); return FReply::Handled(); })
                [SNew(SHorizontalBox)
                    + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, 12, 0)
                        [SNew(STextBlock).Text(FText::AsNumber(FreePts)).Font(NumberFont(20 * .75f, true)).ColorAndOpacity(HUDGoldLight)]
                    + SHorizontalBox::Slot().FillWidth(1).VAlign(VAlign_Center)[SNew(SVerticalBox)
                        + SVerticalBox::Slot().AutoHeight()[Label(FString::Printf(TEXT("打开%s专精"), *D.Name), 14, TextPrimary, true)]
                        + SVerticalBox::Slot().AutoHeight()[Label(FString::Printf(TEXT("可用点数 · 已投入 %d / 获得 %d · %s"), SpecPointsSpent(P, Id), SpecPointsEarned(P, Id), *Rows), 12, TextTertiary, false, true)]]
                    + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)[Label(TEXT("›"), 22, HUDGold)]];
        }
        auto SpecBox = SNew(SVerticalBox) + SVerticalBox::Slot().AutoHeight()[SpecEntryButton.ToSharedRef()];
        if(Selected == TEXT("elementalArrow"))
            SpecBox->AddSlot().AutoHeight().Padding(0, 10, 0, 0)[Label(TEXT("火焰元素箭另按 50% 继承火球专精的爆破与灼烧效果。"), 12, TextTertiary, false, true)];
        SpecSection = Section(TEXT("专精"), bPulseGold ? FString::Printf(TEXT("可用 %d 点"), FreePts) : FString(TEXT("每级 1 点")), SpecBox);
    }
    // follow-up skills
    auto Kids = SNew(SVerticalBox); int32 KidCount = 0;
    for(const FNode& Other : Get().Nodes)
        for(const auto& R : Other.Requires)
            if((R.Kind == EReqKind::Skill || R.Kind == EReqKind::AnyOf) && R.Skills.Contains(Selected))
            {
                ++KidCount; const FName Kid = Other.Id; const auto KidStatus = SkillStatus(Kid);
                const auto& KD = Model->DevelopmentSkillDefinition(Kid);
                const FString Chip = KidStatus == SColdSteelSkillTreeCanvas::EStatus::Locked ? TEXT("未解锁") : KidStatus == SColdSteelSkillTreeCanvas::EStatus::Available ? TEXT("可免费习得") : TEXT("已习得");
                Kids->AddSlot().AutoHeight().Padding(0, 0, 0, 6)[SNew(SButton).ButtonStyle(&TreeStyle.Quiet).ContentPadding(0).OnClicked_Lambda([this, Kid] { Select(Kid); return FReply::Handled(); })
                    [SNew(SBorder).BorderImage(&TreeStyle.RowBrush).Padding(FMargin(10, 7, 12, 7))[SNew(SHorizontalBox)
                        + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, 10, 0)[SNew(SBox).WidthOverride(28).HeightOverride(28)[SNew(SImage).Image(Icon(KD.Icon))]]
                        + SHorizontalBox::Slot().FillWidth(1).VAlign(VAlign_Center)[SNew(SVerticalBox)
                            + SVerticalBox::Slot().AutoHeight()[Label(KD.Name, 14, TextPrimary)]
                            + SVerticalBox::Slot().AutoHeight()[Label(FString::Printf(TEXT("需本技能 Lv%d%s"), R.Level, R.Kind == EReqKind::AnyOf ? TEXT("（任一）") : TEXT("")), 12, TextTertiary)]]
                        + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)[SNew(SBorder).BorderImage(&TreeStyle.ChipBrush).Padding(FMargin(8, 2))
                            [Label(Chip, 12, KidStatus == SColdSteelSkillTreeCanvas::EStatus::Locked ? TextTertiary : KidStatus == SColdSteelSkillTreeCanvas::EStatus::Available ? TextPrimary : HUDGoldLight)]]]]];
            }
    TSharedPtr<SWidget> KidSection;
    if(KidCount) KidSection = Section(TEXT("后续技能"), FString::Printf(TEXT("%d 项"), KidCount), Kids);

    auto AddSection = [&Body](const TSharedPtr<SWidget>& Widget) { if(Widget) Body->AddSlot().AutoHeight().Padding(0, 32, 0, 0)[Widget.ToSharedRef()]; };
    auto AddConditions = [&]
    {
        if(!bTwoColumn || !KidSection) { AddSection(ReqSection); AddSection(KidSection); return; }
        Body->AddSlot().AutoHeight().Padding(0, 32, 0, 0)[SNew(SHorizontalBox)
            + SHorizontalBox::Slot().FillWidth(1).Padding(0, 0, 12, 0)[ReqSection]
            + SHorizontalBox::Slot().FillWidth(1).Padding(12, 0, 0, 0)[KidSection.ToSharedRef()]];
    };
    // Restored per-skill values from the former skill page (2026-11-17): 技能收益 current / next level, growth
    // tables, 修炼方式. It lays out in UMG units, hence the nested scaler; -16 cancels its side padding.
    auto AddValues = [&]
    {
        if(!DetailPage) return;
        DetailPage->ShowEmbeddedDetail(Selected, Inner + 32);
        Body->AddSlot().AutoHeight().Padding(FMargin(-16, 32, -16, 0))
            [SNew(SDPIScaler).DPIScale_Lambda([this] { return FMath::Max(.1f, PixelScale(this)); })[DetailPage->TakeWidget()]];
    };
    if(bLearned) { AddSection(SpecSection); AddValues(); AddConditions(); }
    else { AddConditions(); AddSection(SpecSection); AddValues(); }

    // footer: free learn / jump to unmet / quickbar
    const FName Id = Selected;
    auto Button = [this](const FString& Caption, const FButtonStyle* Style, bool bEnabled, TFunction<void()> Action, const FLinearColor& Color)
    {
        return ColdSteelTreePanel::Action(Caption, Style, bEnabled, Action, Color, Style == &TreeStyle.Primary);
    };
    auto Actions = SNew(SHorizontalBox);
    FString Reason;
    if(bTrainer)
    {
        Actions->AddSlot().FillWidth(1)[Button(TEXT("前往教堂向修女学习"), &TreeStyle.Muted, false, [] {}, TextPrimary)];
        Reason=TEXT("圣光仅由修女传授；习得后可在此修炼与绑定快捷栏");
    }
    else if(St == SColdSteelSkillTreeCanvas::EStatus::Available)
    {
        // Success rebuilds through OnChanged; a refused commit (sync pending, save failure) has no change event.
        Actions->AddSlot().FillWidth(1)[Button(TEXT("免费习得"), &TreeStyle.Primary, true, [this, Id]
            {
                ActionError.Reset();
                if(Model->LearnSkill(Id)) return;
                ActionError = Model->ResultMessage().IsEmpty() ? FString(TEXT("习得失败，请稍后再试")) : Model->ResultMessage();
                ShowDetail();
            }, Gray(20))];
        Reason = TEXT("不消耗资源；习得后按修炼方式积累经验");
    }
    else if(St == SColdSteelSkillTreeCanvas::EStatus::Locked)
    {
        Actions->AddSlot().FillWidth(1).Padding(0, 0, 4, 0)[Button(TEXT("免费习得"), &TreeStyle.Primary, false, [] {}, Gray(20))];
        FName Jump = NAME_None;
        if(FirstUnmet && FirstUnmet->Skills.Num())
        {
            Jump = FirstUnmet->Skills[0];
            for(FName S : FirstUnmet->Skills) if(SkillLevel(P, S) > SkillLevel(P, Jump)) Jump = S;
        }
        Actions->AddSlot().FillWidth(1).Padding(4, 0, 0, 0)[Button(TEXT("查看未满足条件"), &TreeStyle.Muted, !Jump.IsNone(), [this, Jump] { Select(Jump); }, TextPrimary)];
        Reason = FirstUnmet ? TEXT("还需：") + RequirementText(*FirstUnmet, false) : FString();
    }
    else
    {
        Reason = !Model->CanBindQuickSkill(Id) ? TEXT("被动技能常驻生效，不需要快捷键")
            : Model->CanBindMagic(Id) ? TEXT("把卡片拖到底部快捷栏绑定数字键，或拖进魔法轮盘") : TEXT("把卡片拖到底部快捷栏绑定数字键");
    }
    const bool bError = !ActionError.IsEmpty();
    if(bError) Reason = ActionError;
    return ColdSteelTreePanel::DetailPage(Body, Actions,
        Label(Reason, 12, bError || St == SColdSteelSkillTreeCanvas::EStatus::Locked ? Warning : TextTertiary, false, true), Actions->NumSlots() ? 8.f : 0.f);
}

TSharedRef<SWidget> UColdSteelSkillTreeScreen::BuildSpecDetail()
{ using namespace ColdSteelUI; using namespace ColdSteelSkillTree;
    const FSpec* Spec = FindSpec(SpecSkill); const FSpecNode* N = Spec ? Spec->Find(SpecNode) : nullptr;
    if(!Model || !N) return SNullWidget::NullWidget;
    const FColdSteelProfile& P = Model->ProfileView();
    const int32 Rank = SpecRank(P, SpecSkill, SpecNode);
    const FName Conflict = ExclusiveConflict(P, SpecSkill, *N);
    const bool bConflict = !Conflict.IsNone();
    const FSpecRow* Row = Spec->Rows.FindByPredicate([N](const FSpecRow& R) { return R.Id == N->Row; });
    FString Reason; const bool bCan = Model->CanInvestSpec(SpecSkill, SpecNode, &Reason);
    const FLinearColor Tone = ToneColor(N->Tone);
    auto Body = SNew(SVerticalBox);
    const FSlateBrush* SpecIcon = N->Icon.IsEmpty() ? nullptr : Icon(N->Icon);
    TSharedRef<SWidget> SpecThumb = SpecIcon
        ? StaticCastSharedRef<SWidget>(SNew(SImage).Image(SpecIcon).ColorAndOpacity(Rank > 0 || bCan ? FLinearColor::White : FLinearColor(.45f, .45f, .45f)))
        : StaticCastSharedRef<SWidget>(SNew(SBorder).BorderImage(&TreeStyle.GlyphBrush).HAlign(HAlign_Center).VAlign(VAlign_Center)
            [SNew(STextBlock).Text(FText::FromString(N->Name.Left(1))).Font(TextFont(38 * .75f, true)).ColorAndOpacity(Rank > 0 || bCan ? Tone : Gray(120))]);
    Body->AddSlot().AutoHeight().Padding(0, 0, 0, 22)[SNew(SHorizontalBox)
        + SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 14, 0)[SNew(SBox).WidthOverride(84).HeightOverride(84)[SpecThumb]]
        + SHorizontalBox::Slot().FillWidth(1).VAlign(VAlign_Center)[SNew(SVerticalBox)
            + SVerticalBox::Slot().AutoHeight()[Label(FString::Printf(TEXT("%s专精 · %s · %s"), *SkillName(SpecSkill), Row ? *Row->Name : TEXT(""), Spec->Columns.IsValidIndex(N->Column) ? *Spec->Columns[N->Column] : TEXT("")), 12, HUDGold)]
            + SVerticalBox::Slot().AutoHeight().Padding(0, 2, 0, 6)[Label(N->Name, 20, TextPrimary, true)]
            + SVerticalBox::Slot().AutoHeight()[Label(FString::Printf(TEXT("每级 %d 点　·　上限 %d 级%s%s"), N->Cost, N->MaxRank, N->ExclusiveGroup.IsNone() ? TEXT("") : TEXT("　·　核心二选一"), N->bImplemented ? TEXT("") : TEXT("　·　开发中")), 12, TextSecondary)]]];
    const FString StateTitle = Rank >= N->MaxRank ? (N->ExclusiveGroup.IsNone() ? TEXT("已满级") : TEXT("已选核心"))
        : bConflict ? TEXT("互斥锁定")
        : Rank > 0 ? TEXT("已投入")
        : bCan ? TEXT("可投入") : TEXT("未解锁");
    Body->AddSlot().AutoHeight().Padding(0, 0, 0, 28)[SNew(SBorder).BorderImage(&TreeStyle.CardBrush).Padding(FMargin(14, 12))[SNew(SVerticalBox)
        + SVerticalBox::Slot().AutoHeight()[SNew(SHorizontalBox)
            + SHorizontalBox::Slot().FillWidth(1)[Label(StateTitle, 16, Rank > 0 ? HUDGoldLight : bConflict ? Warning : TextPrimary, true)]
            + SHorizontalBox::Slot().AutoWidth()[SNew(STextBlock).Text(FText::FromString(FString::Printf(TEXT("%d / %d 级"), Rank, N->MaxRank))).Font(NumberFont(14 * .75f, true)).ColorAndOpacity(TextPrimary)]]
        + SVerticalBox::Slot().AutoHeight().Padding(0, 8, 0, 0)[Label(FString::Printf(TEXT("可用专精点 %d，已投入 %d / 获得 %d"), Model->SpecPointsFree(SpecSkill), SpecPointsSpent(P, SpecSkill), SpecPointsEarned(P, SpecSkill)), 12, TextTertiary)]]];
    Body->AddSlot().AutoHeight().Padding(0, 0, 0, 28)[Section(TEXT("效果"), N->MaxRank > 1 ? TEXT("每级") : FString(), Label(N->Text, 13, TextSecondary, false, true))];
    if(!N->bImplemented)
        Body->AddSlot().AutoHeight().Padding(0, 0, 0, 28)[Label(TEXT("该专精的玩法效果仍在开发中，暂时不能投入点数。"), 12, Warning, false, true)];
    if(!N->ExclusiveGroup.IsNone())
    {
        auto ExBox = SNew(SVerticalBox);
        for(const FSpecNode& Other : Spec->Nodes)
        {
            if(Other.Id == N->Id || Other.ExclusiveGroup != N->ExclusiveGroup) continue;
            const bool bOtherPicked = SpecRank(P, SpecSkill, Other.Id) > 0;
            const FName OtherId = Other.Id;
            const FSlateBrush* OtherIcon = Other.Icon.IsEmpty() ? nullptr : Icon(Other.Icon);
            ExBox->AddSlot().AutoHeight().Padding(0, 0, 0, 6)
            [
                SNew(SButton).ButtonStyle(&TreeStyle.Quiet).ContentPadding(0)
                .OnClicked_Lambda([this, OtherId] { SelectSpecNode(OtherId); return FReply::Handled(); })
                [
                    SNew(SBorder).BorderImage(bOtherPicked ? &TreeStyle.RowMetBrush : &TreeStyle.RowBrush).Padding(FMargin(10, 7, 12, 7))
                    [
                        SNew(SHorizontalBox)
                        + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, 10, 0)
                            [SNew(SBox).WidthOverride(28).HeightOverride(28).Visibility(OtherIcon ? EVisibility::HitTestInvisible : EVisibility::Collapsed)[SNew(SImage).Image(OtherIcon)]]
                        + SHorizontalBox::Slot().FillWidth(1).VAlign(VAlign_Center)[SNew(SVerticalBox)
                            + SVerticalBox::Slot().AutoHeight()[Label(Other.Name, 14, TextPrimary, true)]
                            + SVerticalBox::Slot().AutoHeight().Padding(0, 2, 0, 0)[Label(bOtherPicked ? TEXT("当前已激活，与本核心互斥（重置专精后可切换）") : TEXT("与本核心二选一，点击查看对比"), 12, bOtherPicked ? Warning : TextTertiary, false, true)]]
                        + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)[Label(bOtherPicked ? TEXT("已选") : TEXT("查看 ›"), 12, bOtherPicked ? HUDGoldLight : TextSecondary)]
                    ]
                ]
            ];
        }
        Body->AddSlot().AutoHeight().Padding(0, 0, 0, 28)[Section(TEXT("二选一互斥核心"), TEXT("不可共存"), ExBox)];
    }
    auto Reqs = SNew(SVerticalBox);
    if(N->Requires.IsEmpty()) Reqs->AddSlot().AutoHeight()[SNew(SBorder).BorderImage(&TreeStyle.RowMetBrush).Padding(FMargin(12, 9))[Label(TEXT("第一层专精，没有前置；技能习得后即可投入"), 14, TextSecondary, false, true)]];
    for(const auto& R : N->Requires) Reqs->AddSlot().AutoHeight().Padding(0, 0, 0, 6)[Requirement(R, true)];
    Body->AddSlot().AutoHeight()[Section(TEXT("前置条件"), FString(), Reqs)];
    const FName Skill = SpecSkill, Node = SpecNode;
    return SNew(SVerticalBox)
        + SVerticalBox::Slot().FillHeight(1)[ColdSteelUI::ApplyGoldScroll(SNew(SScrollBox) + SScrollBox::Slot().Padding(FMargin(28, 26, 28, 24))[Body], FVector2D(5.5f, 5.5f), FMargin(4, 0, 0, 0), true)]
        + SVerticalBox::Slot().AutoHeight()[SNew(SBorder).BorderImage(FCoreStyle::Get().GetBrush("WhiteBrush")).BorderBackgroundColor(Gray(18, 160)).Padding(FMargin(28, 14, 28, 18))
            [SNew(SVerticalBox)
                + SVerticalBox::Slot().AutoHeight()[SNew(SButton).ButtonStyle(&TreeStyle.Primary).IsEnabled(bCan).HAlign(HAlign_Center).OnClicked_Lambda([this, Skill, Node]
                    {
                        // Same as 免费习得: only a refused commit needs an explicit rebuild to show why.
                        ActionError.Reset();
                        if(!Model->InvestSpec(Skill, Node))
                        {
                            ActionError = Model->ResultMessage().IsEmpty() ? FString(TEXT("投入失败，请稍后再试")) : Model->ResultMessage();
                            ShowDetail();
                        }
                        return FReply::Handled();
                    })
                    [SNew(SBox).HeightOverride(ActionHeight).VAlign(VAlign_Center)[Label(bConflict ? FString(TEXT("互斥核心已锁定")) : FString::Printf(TEXT("投入 %d 点"), N->Cost), 14, bCan ? Gray(20) : TextTertiary, true)]]]
                + SVerticalBox::Slot().AutoHeight().Padding(0, 8, 0, 0)[Label(!ActionError.IsEmpty() ? ActionError : bCan ? TEXT("撤回与重置：F6 交互开发面板 · 基本调参") : Reason, 12, bCan && ActionError.IsEmpty() ? TextTertiary : Warning, false, true)]]];
}

TSharedRef<SWidget> UColdSteelSkillTreeScreen::BuildSpecPreview()
{ using namespace ColdSteelUI; using namespace ColdSteelSkillTree;
    if(!Model) return SNullWidget::NullWidget;
    struct FRowData { FString Name, Base, Now; bool bGain; };
    TArray<FRowData> Rows;
    auto Num = [](float V, const TCHAR* Unit) { return FString::Printf(TEXT("%s %s"), *FString::SanitizeFloat(FMath::RoundToFloat(V * 100) / 100, 0), Unit); };
    if(SpecSkill == TEXT("fireball"))
    {
        const auto Base = Model->FireballStats(-1, false), Now = Model->FireballStats();
        const int32 QuakeRank = Model->SpecRank(TEXT("fireball"), TEXT("quake"));
        const int32 WildfireRank = Model->SpecRank(TEXT("fireball"), TEXT("wildfire"));
        const auto* Spec = FindSpec(TEXT("fireball"));
        const auto* QuakeNode = Spec ? Spec->Find(TEXT("quake")) : nullptr;
        const auto* WildfireNode = Spec ? Spec->Find(TEXT("wildfire")) : nullptr;
        const int32 QuakePct = QuakeRank > 0
            ? FMath::RoundToInt((QuakeNode ? QuakeNode->Param(TEXT("baseDamagePercent"), 10.f) : 10.f) + Model->SpecStat(TEXT("fireball"), TEXT("aftershockDamagePercent")))
            : 0;
        const float WildfireMeters = WildfireRank >= 2
            ? (WildfireNode ? WildfireNode->Param(TEXT("radiusRank2Meters"), 5.5f) : 5.5f)
            : (WildfireNode ? WildfireNode->Param(TEXT("radiusRank1Meters"), 4.f) : 4.f);
        const int32 WildfireStacks = WildfireRank >= 2
            ? FMath::RoundToInt(WildfireNode ? WildfireNode->Param(TEXT("stacksRank2"), 2.f) : 2.f)
            : FMath::RoundToInt(WildfireNode ? WildfireNode->Param(TEXT("stacksRank1"), 1.f) : 1.f);
        const int32 WildfireSplashPct = WildfireRank >= 2
            ? FMath::RoundToInt(WildfireNode ? WildfireNode->Param(TEXT("splashPercentRank2"), 45.f) : 45.f)
            : FMath::RoundToInt(WildfireNode ? WildfireNode->Param(TEXT("splashPercentRank1"), 25.f) : 25.f);

        Rows.Add({ TEXT("爆炸半径"), Num(Base.Radius / 100, TEXT("m")), Num(Now.Radius / 100, TEXT("m")), Now.Radius > Base.Radius + .5f });
        Rows.Add({ TEXT("飞行速度"), Num(Base.Speed / 100, TEXT("m/s")), Num(Now.Speed / 100, TEXT("m/s")), Now.Speed > Base.Speed + .5f });
        Rows.Add({ TEXT("最大射程"), Num(Base.Range / 100, TEXT("m")), Num(Now.Range / 100, TEXT("m")), Now.Range > Base.Range + .5f });
        Rows.Add({ TEXT("下坠开始时间"), TEXT("0 s"), Num(Now.DropDelay, TEXT("s")), Now.DropDelay > 0 });
        Rows.Add({ TEXT("引燃灼烧"), TEXT("无"), Now.SpecBurnStacks
            ? FString::Printf(TEXT("%d 层 · %s s · %.2f×"), Now.SpecBurnStacks, *FString::SanitizeFloat(Now.SpecBurnSeconds, 0), Now.SpecBurnMultiplier)
            : FString(TEXT("无")), Now.SpecBurnStacks > 0 });
        Rows.Add({ TEXT("余震二段爆"), TEXT("无"), Now.AftershockDamage > 0.f
            ? FString::Printf(TEXT("%s s 后 · %.0f（%d%%）"), *FString::SanitizeFloat(Now.AftershockDelay, 0), Now.AftershockDamage, QuakePct)
            : FString(TEXT("无")), Now.AftershockDamage > 0.f });
        Rows.Add({ TEXT("烈焰蔓延"), TEXT("无"), WildfireRank > 0
            ? FString::Printf(TEXT("传染 %d 层 · %s m · %d%% 爆燃"), WildfireStacks, *FString::SanitizeFloat(WildfireMeters, 0), WildfireSplashPct)
            : FString(TEXT("无")), WildfireRank > 0 });
        Rows.Add({ TEXT("核心 · 熔核火球"), TEXT("未激活"), Now.bMoltenCoreEnabled
            ? FString::Printf(TEXT("悬浮 %s s 过载 · 伤 +%.0f%% / 半径 +%.0f%%"),
                *FString::SanitizeFloat(Now.MoltenChargeSeconds, 0), Now.MoltenDamageBonus * 100.f, Now.MoltenRadiusBonus * 100.f)
            : FString(TEXT("未激活")), Now.bMoltenCoreEnabled });
    }
    else if(SpecSkill == TEXT("elementalArrow"))
    {
        const auto& T = Model->DevelopmentSkillDefinition(TEXT("elementalArrow")).ElementalArrow;
        const int32 L = FMath::Max(1, ColdSteelSkillTree::SkillLevel(Model->ProfileView(), SpecSkill));
        const float Fire = ElementalArrow::DamageMultiplier(T, EArrowElement::Fire, L);
        const auto FireNow = Model->ElementalArrowStats(EArrowElement::Fire, L, true);
        const auto IceNow = Model->ElementalArrowStats(EArrowElement::Ice, L, true);
        const auto LightningNow = Model->ElementalArrowStats(EArrowElement::Lightning, L, true);
        auto S = [this](const TCHAR* Stat) { return Model->SpecStat(TEXT("elementalArrow"), Stat); };
        Rows.Add({ TEXT("伤害构成"), TEXT("箭矢物理 100% + 单元素魔伤"),
            FireNow.bTripleVolley
                ? FString::Printf(TEXT("箭矢物理 100%% + 满拉三系魔伤各 %.0f%%"), FireNow.VolleyDamageRatio * 100.f)
                : FString(TEXT("箭矢物理 100% + 单元素魔伤")),
            FireNow.bTripleVolley });
        Rows.Add({ TEXT("火焰箭伤害倍率"), FString::Printf(TEXT("%.2f×"), Fire), FString::Printf(TEXT("%.2f×"), Fire + S(TEXT("fireMultiplier"))), S(TEXT("fireMultiplier")) > 0 });
        Rows.Add({ TEXT("余烬地面"), TEXT("无"), FireNow.bEmbers
            ? FString::Printf(TEXT("%s m · %s s · %d 层灼烧"),
                *FString::SanitizeFloat(FireNow.EmbersRadiusCM / 100.f, 0),
                *FString::SanitizeFloat(FireNow.EmbersSeconds, 0), FireNow.EmbersStacks)
            : FString(TEXT("无")), FireNow.bEmbers });
        Rows.Add({ TEXT("寒冰箭寒冷"), Num(T.ChillSeconds, TEXT("s")), Num(T.ChillSeconds + S(TEXT("chillSeconds")), TEXT("s")), S(TEXT("chillSeconds")) > 0 });
        Rows.Add({ TEXT("冰封（已寒冷目标）"), TEXT("无"), IceNow.FreezeSeconds > 0.f
            ? FString::Printf(TEXT("冻结 %s s（单体 %s s 冷却）"),
                *FString::SanitizeFloat(IceNow.FreezeSeconds, 0),
                *FString::SanitizeFloat(IceNow.FreezePerTargetCooldown, 0))
            : FString(TEXT("无")), IceNow.FreezeSeconds > 0.f });
        Rows.Add({ TEXT("闪电箭眩晕"), Num(T.StunSeconds, TEXT("s")), Num(T.StunSeconds + S(TEXT("stunSeconds")), TEXT("s")), S(TEXT("stunSeconds")) > 0 });
        Rows.Add({ TEXT("电弧跳跃"), TEXT("无"), LightningNow.ArcBounceRadiusCM > 0.f
            ? FString::Printf(TEXT("%s m · 弹射 1 敌 · %.0f%% 伤"),
                *FString::SanitizeFloat(LightningNow.ArcBounceRadiusCM / 100.f, 0),
                LightningNow.ArcBounceDamageRatio * 100.f)
            : FString(TEXT("无")), LightningNow.ArcBounceRadiusCM > 0.f });
        Rows.Add({ TEXT("射出蓝耗倍率"), FString::Printf(TEXT("%.2f×"), T.ManaCostMultiplier), FString::Printf(TEXT("%.2f×"), FMath::Max(.1f, T.ManaCostMultiplier + S(TEXT("manaMultiplier")))), S(TEXT("manaMultiplier")) < 0 });
        Rows.Add({ TEXT("持续拉弓耗蓝"), Num(T.ManaPerSecond, TEXT("/s")), Num(T.ManaPerSecond * FMath::Max(0.f, 1 + S(TEXT("drawManaPercent")) / 100), TEXT("/s")), S(TEXT("drawManaPercent")) < 0 });
        Rows.Add({ TEXT("核心 · 三元齐射"), TEXT("未激活"), FireNow.bTripleVolley
            ? FString::Printf(TEXT("满拉单箭融合火/冰/雷 · 物理 100%% + 三系魔伤各 %.0f%%"), FireNow.VolleyDamageRatio * 100.f)
            : FString(TEXT("未激活")), FireNow.bTripleVolley });
        const float Inherit = Model->InheritedFireSpecStat(TEXT("radiusPercent"));
        Rows.Add({ TEXT("继承火球 · 火焰箭爆炸半径"), TEXT("+0%"), FString::Printf(TEXT("+%s%%"), *FString::SanitizeFloat(Inherit, 0)), Inherit > 0 });
        const int32 Stacks = FMath::RoundToInt(Model->SpecStat(TEXT("fireball"), TEXT("burnStacks")));
        Rows.Add({ TEXT("继承火球 · 火焰箭灼烧"), TEXT("无"), Stacks ? FString::Printf(TEXT("%d 层 · 伤害倍率减半"), Stacks) : FString(TEXT("无")), Stacks > 0 });
    }
    else if(SpecSkill == TEXT("fireTornado"))
    {
        const auto Base = Model->FireTornadoStats(-1, false), Now = Model->FireTornadoStats();
        Rows.Add({ TEXT("每跳灼烧"), TEXT("无"), Now.BurnStacks > 0
            ? FString::Printf(TEXT("%d 层 · %s s · %.2f×"), Now.BurnStacks, *FString::SanitizeFloat(FMath::RoundToFloat(Now.BurnSeconds * 100.f) / 100.f, 0), Now.BurnMultiplier)
            : FString(TEXT("无")), Now.BurnStacks > 0 });
        Rows.Add({ TEXT("风压减速"), TEXT("无"), Now.SlowPercent > 0.f
            ? FString::Printf(TEXT("%.0f%% · %s s"), Now.SlowPercent * 100.f, *FString::SanitizeFloat(Now.SlowSeconds, 0))
            : FString(TEXT("无")), Now.SlowPercent > 0.f });
        Rows.Add({ TEXT("向心牵引（普通 / 破韧）"), TEXT("无"), Now.PullStrengthCM > 0.f
            ? Num(Now.PullStrengthCM / 100.f, TEXT("m"))
            : FString(TEXT("无")), Now.PullStrengthCM > 0.f });
        Rows.Add({ TEXT("推进速度 / 持续"),
            FString::Printf(TEXT("%.1f m/s / %.1f s"), Base.MoveSpeed / 100.f, Base.Duration),
            FString::Printf(TEXT("%.1f m/s / %.1f s"), Now.MoveSpeed / 100.f, Now.Duration),
            Now.Duration > Base.Duration + .05f });
        Rows.Add({ TEXT("终点爆燃伤害"), TEXT("无"), Now.EndBlastDamage > 0.f
            ? FString::Printf(TEXT("%.0f"), Now.EndBlastDamage)
            : FString(TEXT("无")), Now.EndBlastDamage > 0.f });
        Rows.Add({ TEXT("终点爆燃半径"), TEXT("无"), Now.EndBlastRadius > 0.f
            ? Num(Now.EndBlastRadius / 100.f, TEXT("m"))
            : FString(TEXT("无")), Now.EndBlastRadius > 0.f });
        Rows.Add({ TEXT("终点震荡眩晕"), TEXT("无"), Now.EndBlastStunSeconds > 0.f
            ? FString::Printf(TEXT("%s s · 削韧 %.0f"), *FString::SanitizeFloat(Now.EndBlastStunSeconds, 0), Now.EndBlastToughness)
            : FString(TEXT("无")), Now.EndBlastStunSeconds > 0.f });
        Rows.Add({ TEXT("核心 · 炼狱焚爆"), TEXT("未激活"), Now.bInfernoCore
            ? FString::Printf(TEXT("引爆灼烧 +%.2f×/层（上限 %d 层）"), Now.BurnDetonateMagic, Now.BurnDetonateCap)
            : FString(TEXT("未激活")), Now.bInfernoCore });
    }
    else if(SpecSkill == TEXT("meteor"))
    {
        const auto Base = Model->FireMagicStats(TEXT("meteor"), -1, false), Now = Model->FireMagicStats(TEXT("meteor"), -1, true);
        Rows.Add({ TEXT("撞击半径 / 边缘下限"),
            FString::Printf(TEXT("%.2f m · %.0f%%"), Base.Radius / 100.f, Base.ImpactEdgeMinRatio * 100.f),
            FString::Printf(TEXT("%.2f m · %.0f%%"), Now.Radius / 100.f, Now.ImpactEdgeMinRatio * 100.f),
            Now.Radius > Base.Radius + .5f || Now.ImpactEdgeMinRatio > Base.ImpactEdgeMinRatio + .01f });
        Rows.Add({ TEXT("重砸削韧 / 火焰易伤"), TEXT("无"), Now.ImpactToughness > 0.f || Now.FireVulnBonus > 0.f
            ? FString::Printf(TEXT("+%.0f · +%.0f%% / %s s"), Now.ImpactToughness, Now.FireVulnBonus * 100.f, *FString::SanitizeFloat(Now.FireVulnSeconds, 0))
            : FString(TEXT("无")), Now.ImpactToughness > 0.f || Now.FireVulnBonus > 0.f });
        Rows.Add({ TEXT("熔火持续 / 每跳伤害"),
            FString::Printf(TEXT("%.1f s · %.0f"), Base.Duration, Base.AuraDamage),
            FString::Printf(TEXT("%.1f s · %.0f"), Now.Duration + (Now.bStarfallCore ? Now.StarfallExtendDuration : 0.f), Now.AuraDamage),
            Now.Duration > Base.Duration + .05f || Now.AuraDamage > Base.AuraDamage + .5f || Now.bStarfallCore });
        Rows.Add({ TEXT("熔火减速 / 叠灼"), TEXT("无"), Now.AuraSlowPercent > 0.f || Now.AuraBurnStacks > 0
            ? FString::Printf(TEXT("%.0f%% · +%d 层 / %.2f×"), Now.AuraSlowPercent * 100.f, Now.AuraBurnStacks, Now.AuraBurnMultiplier)
            : FString(TEXT("无")), Now.AuraSlowPercent > 0.f || Now.AuraBurnStacks > 0 });
        Rows.Add({ TEXT("坠落耗时 / 施法距离"),
            FString::Printf(TEXT("%.2f s · %.1f m"), Base.FallSeconds, Base.Range / 100.f),
            FString::Printf(TEXT("%.2f s · %.1f m"), Now.FallSeconds, Now.Range / 100.f),
            Now.FallSeconds < Base.FallSeconds - .01f || Now.Range > Base.Range + .5f });
        Rows.Add({ TEXT("命中回涌（上限 6 敌）"), TEXT("无"), Now.CooldownRefundPerHit > 0.f || Now.ManaRefundPerHit > 0.f
            ? FString::Printf(TEXT("−%s s / +%s MP 每敌"), *FString::SanitizeFloat(Now.CooldownRefundPerHit, 0), *FString::SanitizeFloat(Now.ManaRefundPerHit, 0))
            : FString(TEXT("无")), Now.CooldownRefundPerHit > 0.f || Now.ManaRefundPerHit > 0.f });
        Rows.Add({ TEXT("核心 · 星陨连雨"), TEXT("未激活"), Now.bStarfallCore
            ? FString::Printf(TEXT("%d 颗伴星 · %.0f%% 伤 / 续燃 +%s s"), Now.StarfallCount, Now.StarfallDamageRatio * 100.f, *FString::SanitizeFloat(Now.StarfallExtendDuration, 0))
            : FString(TEXT("未激活")), Now.bStarfallCore });
    }
    else if(SpecSkill == TEXT("dragonBreath"))
    {
        const auto Base = Model->FireMagicStats(TEXT("dragonBreath"), -1, false), Now = Model->FireMagicStats(TEXT("dragonBreath"), -1, true);
        Rows.Add({ TEXT("炽热升温 / 每跳灼烧"), TEXT("无"), Now.DragonRampMaxStacks > 0
            ? FString::Printf(TEXT("+%.0f%%/层（上限 %d）· +%d 层 %.2f×"), Now.DragonRampPerStack * 100.f, Now.DragonRampMaxStacks, Now.BurnStacks, Now.BurnMultiplier)
            : FString(TEXT("无")), Now.DragonRampMaxStacks > 0 });
        Rows.Add({ TEXT("龙焰熔抗（≥3 跳）"), TEXT("无"), Now.DragonMeltTriggerHits > 0
            ? FString::Printf(TEXT("−%.0f%% 魔抗 / +%.0f%% 暴击"), Now.DragonMeltShredRatio * 100.f, Now.DragonMeltCritBonus)
            : FString(TEXT("无")), Now.DragonMeltTriggerHits > 0 });
        Rows.Add({ TEXT("扇形角度 / 吐息半径"),
            FString::Printf(TEXT("%.0f° · %.1f m"), Base.ArcDegrees, Base.Radius / 100.f),
            FString::Printf(TEXT("%.0f° · %.1f m"), Now.ArcDegrees, Now.Radius / 100.f),
            Now.ArcDegrees > Base.ArcDegrees + .5f || Now.Radius > Base.Radius + .5f });
        Rows.Add({ TEXT("龙威热压（削韧 / 减速 / 近推）"), TEXT("无"), Now.DragonTickToughness > 0.f || Now.DragonSlowPercent > 0.f
            ? FString::Printf(TEXT("%.0f · %.0f%% · %.2f m"), Now.DragonTickToughness, Now.DragonSlowPercent * 100.f, Now.DragonPushCM / 100.f)
            : FString(TEXT("无")), Now.DragonTickToughness > 0.f || Now.DragonSlowPercent > 0.f });
        Rows.Add({ TEXT("持续时长 / 魔力消耗"),
            FString::Printf(TEXT("%.0f s · %.0f MP"), Base.Duration, Base.ManaCost),
            FString::Printf(TEXT("%.0f s · %.0f MP"), Now.Duration, Now.ManaCost),
            Now.Duration > Base.Duration + .05f || Now.ManaCost < Base.ManaCost - .5f });
        Rows.Add({ TEXT("龙鳞护息（减伤 / 收息返 CD）"), TEXT("无"), Now.DragonDamageReduction > 0.f || Now.DragonEarlyStopMaxRefund > 0.f
            ? FString::Printf(TEXT("−%.0f%% 承伤 · 轻硬直免疫 · 最高返 %.0f%%"), Now.DragonDamageReduction * 100.f, Now.DragonEarlyStopMaxRefund * 100.f)
            : FString(TEXT("无")), Now.DragonDamageReduction > 0.f || Now.DragonEarlyStopMaxRefund > 0.f });
        Rows.Add({ TEXT("核心 · 炽核贯息"), TEXT("未激活"), Now.bDragonFocusedCore
            ? FString::Printf(TEXT("±%.0f° 核心 · %.2f s / +%.0f%% 伤 / %.0f%% 魔穿"), Now.DragonCoreHalfAngleDeg, Now.DragonCoreTickSeconds, Now.DragonCoreDamageBonus * 100.f, Now.DragonCoreMagicPen * 100.f)
            : FString(TEXT("未激活")), Now.bDragonFocusedCore });
    }
    else if(SpecSkill == TEXT("iceSpike"))
    {
        const auto Base = Model->IceSpikeStats(-1, false), Now = Model->IceSpikeStats(-1, true);
        Rows.Add({ TEXT("冰锥枚数 / 施法速度"),
            FString::Printf(TEXT("%d 枚 · %.2f×"), Base.Count, Base.CastSpeed),
            FString::Printf(TEXT("%d 枚 · %.2f×"), Now.Count, Now.CastSpeed),
            Now.Count > Base.Count || Now.CastSpeed > Base.CastSpeed + .01f });
        Rows.Add({ TEXT("弹速 / 射程 / 重力"),
            FString::Printf(TEXT("%.0f m/s · %.0f m · %.0f"), Base.Speed / 100.f, Base.Range / 100.f, Base.Gravity),
            FString::Printf(TEXT("%.0f m/s · %.0f m · %.0f"), Now.Speed / 100.f, Now.Range / 100.f, Now.Gravity),
            Now.Speed > Base.Speed + 1.f || Now.Range > Base.Range + 1.f || Now.Gravity < Base.Gravity - 1.f });
        Rows.Add({ TEXT("每锥附寒（层数 / 时长）"), TEXT("无"), Now.ChillStacks > 0
            ? FString::Printf(TEXT("+%d 层 · %s s%s"), Now.ChillStacks, *FString::SanitizeFloat(Now.ChillDuration, 0), Now.bRefreshChillDuration ? TEXT(" 刷新") : TEXT(""))
            : FString(TEXT("无")), Now.ChillStacks > 0 });
        Rows.Add({ TEXT("脆冰增伤 / 冻结破抗溅射"), TEXT("无"), Now.BrittleBonusPerStack > 0.f
            ? FString::Printf(TEXT("+%.1f%%/层 · 冻结穿 %.0f%% / 溅 %.0f%%"), Now.BrittleBonusPerStack * 100.f, Now.FrozenMagicPen * 100.f, Now.FrozenSplashRatio * 100.f)
            : FString(TEXT("无")), Now.BrittleBonusPerStack > 0.f });
        Rows.Add({ TEXT("活体穿透（名 / 保伤）"), TEXT("无"), Now.PierceCount > 0
            ? FString::Printf(TEXT("穿透 %d 名 · 保留 %.0f%%"), Now.PierceCount, Now.PierceDamageRatio * 100.f)
            : FString(TEXT("无")), Now.PierceCount > 0 });
        Rows.Add({ TEXT("爆头精射（暴伤 / 削韧 / 回流）"), TEXT("无"), Now.HeadshotCritDamageBonus > 0.f
            ? FString::Printf(TEXT("+%.0f%% · %.0f 削韧 · −%s s / +%.0f MP"), Now.HeadshotCritDamageBonus * 100.f, Now.HeadshotToughness, *FString::SanitizeFloat(Now.HeadshotCooldownRefund, 0), Now.HeadshotManaRefund)
            : FString(TEXT("无")), Now.HeadshotCritDamageBonus > 0.f });
        Rows.Add({ TEXT("核心 · 极冰贯星"), TEXT("未激活"), Now.bGlacialLanceCore
            ? FString::Printf(TEXT("瞄准 %s s 合枪 · %.0f%% 总伤 / %.0f m/s / 爆头冻 %s s"), *FString::SanitizeFloat(Now.GlacialLanceChargeSeconds, 0), Now.GlacialLanceDamageMultiplier * 100.f, Now.GlacialLanceSpeed / 100.f, *FString::SanitizeFloat(Now.GlacialLanceHeadshotFreezeSeconds, 0))
            : FString(TEXT("未激活")), Now.bGlacialLanceCore });
    }
    else if(SpecSkill == TEXT("iceWall"))
    {
        const auto Base = Model->IceWallStats(-1, false), Now = Model->IceWallStats(-1, true);
        Rows.Add({ TEXT("砸击伤害 / 施法距离 / 削韧"),
            FString::Printf(TEXT("%.0f · %.1f m · 0"), Base.Damage, Base.Range / 100.f),
            FString::Printf(TEXT("%.0f · %.1f m · %.0f"), Now.Damage, Now.Range / 100.f, Now.SlamToughness),
            Now.Damage > Base.Damage + .5f || Now.Range > Base.Range + .5f || Now.SlamToughness > 0.f });
        Rows.Add({ TEXT("砸地寒震（扩域 / 眩晕 / 附寒）"), TEXT("无"), Now.SlamStunSeconds > 0.f
            ? FString::Printf(TEXT("+%.1f m · %s s 晕 · +%d 层"), Now.SlamExtraRadiusCM / 100.f, *FString::SanitizeFloat(Now.SlamStunSeconds, 0), Now.SlamExtraChillStacks)
            : FString(TEXT("无")), Now.SlamStunSeconds > 0.f });
        Rows.Add({ TEXT("墙体生命 / 持续时长"),
            FString::Printf(TEXT("%.0f · %.1f s"), Base.MaxHealth, Base.Duration),
            FString::Printf(TEXT("%.0f · %.1f s"), Now.MaxHealth, Now.Duration),
            Now.MaxHealth > Base.MaxHealth + .5f || Now.Duration > Base.Duration + .05f });
        Rows.Add({ TEXT("荆棘霜壁（近战反伤 / 寒 / 削韧）"), TEXT("无"), Now.ThornDamageRatio > 0.f
            ? FString::Printf(TEXT("%.0f%% · +%d 层 · %.0f 削韧"), Now.ThornDamageRatio * 100.f, Now.ThornChillStacks, Now.ThornToughness)
            : FString(TEXT("无")), Now.ThornDamageRatio > 0.f });
        Rows.Add({ TEXT("寒雾光环（半径 / 层数 / 时长）"),
            FString::Printf(TEXT("%.2f m · %d 层 · %.1f s"), Base.ChillRadius / 100.f, Base.ChillStacks, Base.ChillDuration),
            FString::Printf(TEXT("%.2f m · %d 层 · %.1f s"), Now.ChillRadius / 100.f, Now.ChillStacks, Now.ChillDuration),
            Now.ChillRadius > Base.ChillRadius + .5f || Now.ChillStacks > Base.ChillStacks || Now.ChillDuration > Base.ChillDuration + .05f });
        Rows.Add({ TEXT("冷却 / 冰堡庇护（2.5 m 内）"),
            FString::Printf(TEXT("%.1f s · 无"), Base.Cooldown),
            Now.CoverDamageReduction > 0.f
                ? FString::Printf(TEXT("%.1f s · −%.0f%% 伤 / +%.0f MP/s"), Now.Cooldown, Now.CoverDamageReduction * 100.f, Now.CoverManaPerSecond)
                : FString::Printf(TEXT("%.1f s · 无"), Now.Cooldown),
            Now.Cooldown < Base.Cooldown - .05f || Now.CoverDamageReduction > 0.f });
        Rows.Add({ TEXT("核心 · 崩冰爆裂"), TEXT("未激活"), Now.bShatterBastionCore
            ? FString::Printf(TEXT("碎墙 %.0f m %.0f%%（自碎 %.0f m %.0f%% 冻结）"), Now.ShatterRadiusCM / 100.f, Now.ShatterDamageRatio * 100.f, Now.ShatterCasterRadiusCM / 100.f, Now.ShatterCasterDamageRatio * 100.f)
            : FString(TEXT("未激活")), Now.bShatterBastionCore });
    }
    else if(SpecSkill == TEXT("blizzard"))
    {
        const auto Base = Model->BlizzardStats(-1, false), Now = Model->BlizzardStats(-1, true);
        Rows.Add({ TEXT("每拍伤害 / 暴击率"),
            FString::Printf(TEXT("%.0f · %.1f%%"), Base.Damage, Base.CriticalChance),
            FString::Printf(TEXT("%.0f · %.1f%%"), Now.Damage, Now.CriticalChance),
            Now.Damage > Base.Damage + .5f || Now.CriticalChance > Base.CriticalChance + .1f });
        Rows.Add({ TEXT("圆形风暴半径 / 施法距离"),
            FString::Printf(TEXT("%.2f m · %.1f m"), Base.RadiusX / 100.f, Base.Range / 100.f),
            FString::Printf(TEXT("%.2f m · %.1f m"), Now.RadiusX / 100.f, Now.Range / 100.f),
            Now.RadiusX > Base.RadiusX + .5f || Now.Range > Base.Range + .5f });
        Rows.Add({ TEXT("每拍寒冷（层 / 时长 / 刷新）"),
            FString::Printf(TEXT("%d 层 · %.1f s"), Base.ChillStacks, Base.ChillSeconds),
            FString::Printf(TEXT("%d 层 · %.1f s%s"), Now.ChillStacks, Now.ChillSeconds, Now.bRefreshChillDuration ? TEXT(" · 刷新") : TEXT("")),
            Now.ChillStacks > Base.ChillStacks || Now.ChillSeconds > Base.ChillSeconds + .05f || Now.bRefreshChillDuration });
        Rows.Add({ TEXT("失温衰弱（≥6 寒 / 冻结）"), TEXT("无"), Now.HypothermiaMinChill > 0
            ? FString::Printf(TEXT("%.0f 削韧 · 虚弱 · +%.0f%%（冻 +%.0f%%）"), Now.HypothermiaToughness, Now.HypothermiaDamageBonus * 100.f, Now.HypothermiaDamageBonus * Now.HypothermiaFrozenMultiplier * 100.f)
            : FString(TEXT("无")), Now.HypothermiaMinChill > 0 });
        Rows.Add({ TEXT("重雹爆裂（暴击 2.4 m 溅射）"), TEXT("无"), Now.HailBurstDamageRatio > 0.f
            ? FString::Printf(TEXT("%.0f%% 单拍伤 · +%d 层寒"), Now.HailBurstDamageRatio * 100.f, Now.HailBurstChillStacks)
            : FString(TEXT("无")), Now.HailBurstDamageRatio > 0.f });
        Rows.Add({ TEXT("持续 / 蓝耗 / 冻杀回涌"),
            FString::Printf(TEXT("%.1f s · %.0f MP"), Base.Duration, Base.ManaCost),
            Now.RefluxMaxTriggers > 0
                ? FString::Printf(TEXT("%.1f s · %.0f MP · −%s s / +%.0f MP"), Now.Duration, Now.ManaCost, *FString::SanitizeFloat(Now.RefluxCooldownSeconds, 0), Now.RefluxManaAmount)
                : FString::Printf(TEXT("%.1f s · %.0f MP"), Now.Duration, Now.ManaCost),
            Now.Duration > Base.Duration + .05f || Now.ManaCost < Base.ManaCost - .5f || Now.RefluxMaxTriggers > 0 });
        Rows.Add({ TEXT("核心 · 风眼冰陨"), TEXT("未激活"), Now.bEyeOfStormCore
            ? FString::Printf(TEXT("聚拢 · 每 %s s 冰柱 %.0f%%（冻 %.0f%%）+%.0f 削韧"), *FString::SanitizeFloat(Now.SpireIntervalSeconds, 0), Now.SpireDamageRatio * 100.f, Now.SpireFrozenDamageRatio * 100.f, Now.SpireToughness)
            : FString(TEXT("未激活")), Now.bEyeOfStormCore });
    }
    else if(SpecSkill == TEXT("absoluteZero"))
    {
        const auto Base = Model->AbsoluteZeroStats(-1, false), Now = Model->AbsoluteZeroStats(-1, true);
        Rows.Add({ TEXT("寒冷增伤 / 封顶 / 叠寒"),
            FString::Printf(TEXT("+%.1f%% · %.0f%% · +%d/%d"), Base.ChillBonusPerStack * 100.f, Base.ChillBonusCap * 100.f, Base.InnerChillStacks, Base.OuterChillStacks),
            FString::Printf(TEXT("+%.1f%% · %.0f%% · +%d/%d"), Now.ChillBonusPerStack * 100.f, Now.ChillBonusCap * 100.f, Now.InnerChillStacks, Now.OuterChillStacks),
            Now.ChillBonusPerStack > Base.ChillBonusPerStack + .001f || Now.InnerChillStacks > Base.InnerChillStacks });
        Rows.Add({ TEXT("绝对脆裂（门槛 / 伤害 / 穿甲）"),
            FString::Printf(TEXT("≥%d 层 · %.0f · 0%%"), Base.ShatterChillThreshold, Base.ShatterDamage),
            FString::Printf(TEXT("≥%d 层 · %.0f · %.0f%% 穿甲%s"), Now.ShatterChillThreshold, Now.ShatterDamage, Now.ShatterArmorPenetration * 100.f,
                Now.ShatterPhysVulnBonus > 0.f ? *FString::Printf(TEXT(" / +%.0f%% 易伤"), Now.ShatterPhysVulnBonus * 100.f) : TEXT("")),
            Now.ShatterChillThreshold < Base.ShatterChillThreshold || Now.ShatterDamage > Base.ShatterDamage + .5f });
        Rows.Add({ TEXT("环浪半径 / 内圈 / 削韧"),
            FString::Printf(TEXT("%.1f m · %.1f m · %.0f"), Base.Radius / 100.f, Base.InnerRadius / 100.f, Base.ToughnessDamage),
            FString::Printf(TEXT("%.1f m · %.1f m · %.0f"), Now.Radius / 100.f, Now.InnerRadius / 100.f, Now.ToughnessDamage),
            Now.Radius > Base.Radius + .5f || Now.ToughnessDamage > Base.ToughnessDamage + .5f });
        Rows.Add({ TEXT("引爆冰墙（面数 / 破片 / 爆破）"),
            FString::Printf(TEXT("%d 面 · %.0f 伤 · %.0f m"), Base.MaxDetonatedWalls, Base.WallShardDamage, Base.WallShardRange / 100.f),
            Now.WallDetonateBlastRadiusCM > 0.f
                ? FString::Printf(TEXT("%d 面 · %.0f 伤 · %.0f m · %.0f%% 爆"), Now.MaxDetonatedWalls, Now.WallShardDamage, Now.WallShardRange / 100.f, Now.WallDetonateBlastDamageRatio * 100.f)
                : FString::Printf(TEXT("%d 面 · %.0f 伤 · %.0f m"), Now.MaxDetonatedWalls, Now.WallShardDamage, Now.WallShardRange / 100.f),
            Now.MaxDetonatedWalls > Base.MaxDetonatedWalls || Now.WallShardDamage > Base.WallShardDamage + .5f });
        Rows.Add({ TEXT("蓄寒时长 / 减伤 / 蓝耗"),
            FString::Printf(TEXT("%.2f s（甲 %.2f）· −%.0f%% · %.0f MP"), Base.ChannelSeconds, Base.ArmorChannelSeconds, Base.ChannelDamageReduction * 100.f, Base.ManaCost),
            FString::Printf(TEXT("%.2f s（甲 %.2f）· −%.0f%% · %.0f MP"), Now.ChannelSeconds, Now.ArmorChannelSeconds, Now.ChannelDamageReduction * 100.f, Now.ManaCost),
            Now.ChannelSeconds < Base.ChannelSeconds - .01f || Now.ManaCost < Base.ManaCost - .5f });
        Rows.Add({ TEXT("霜甲反哺（护盾 / 脆杀回涌）"), TEXT("无"), Now.BastionArmorSeconds > 0.f
            ? FString::Printf(TEXT("+%.0f s 冰甲/霜护 −%.0f%% · −%s s / +%.0f MP"), Now.BastionArmorSeconds, Now.BastionWardReduction * 100.f, *FString::SanitizeFloat(Now.BastionCooldownRefund, 0), Now.BastionManaRefund)
            : FString(TEXT("无")), Now.BastionArmorSeconds > 0.f });
        Rows.Add({ TEXT("核心 · 冰崩双震"), TEXT("未激活"), Now.bDualCollapseCore
            ? FString::Printf(TEXT("%s s 二段坍缩：扯 %.1f m · %.0f%% 主伤 + %.0f 削韧 + 二次脆裂"), *FString::SanitizeFloat(Now.CollapseDelaySeconds, 0), Now.CollapsePullCM / 100.f, Now.CollapseDamageRatio * 100.f, Now.CollapseToughness)
            : FString(TEXT("未激活")), Now.bDualCollapseCore });
    }
    else if(SpecSkill == TEXT("lightningStrike"))
    {
        const auto Base = Model->LightningStats(-1, true, false), Now = Model->LightningStats(-1, true, true);
        Rows.Add({ TEXT("传导目标 / 连锁距离"),
            FString::Printf(TEXT("%d 个 · %.1f m"), Base.Count, Base.ChainRange / 100.f),
            FString::Printf(TEXT("%d 个 · %.1f m"), Now.Count, Now.ChainRange / 100.f),
            Now.Count > Base.Count || Now.ChainRange > Base.ChainRange + .5f });
        Rows.Add({ TEXT("逐跳倍率 / 每跳削韧"),
            FString::Printf(TEXT("−%.0f%%/跳 · 0"), Base.ChainDecay * 100.f),
            Now.ChainRampPerHop > 0.f
                ? FString::Printf(TEXT("+%.0f%%/跳（限 %d 跳）· %.0f 削韧"), Now.ChainRampPerHop * 100.f, Now.ChainRampMaxHops, Now.HopToughness)
                : FString::Printf(TEXT("−%.0f%%/跳 · 0"), Now.ChainDecay * 100.f),
            Now.ChainRampPerHop > 0.f || Now.HopToughness > 0.f });
        Rows.Add({ TEXT("感电（层 / 时长 / 电伤）"),
            FString::Printf(TEXT("+%d 层 · %.1f s · +%.0f%%"), Base.ElectrifyStacks, Base.ElectrifyDuration, Base.ElectricBonusPerStack * 100.f),
            FString::Printf(TEXT("+%d 层 · %.1f s · +%.0f%%"), Now.ElectrifyStacks, Now.ElectrifyDuration, Now.ElectricBonusPerStack * 100.f),
            Now.ElectrifyStacks > Base.ElectrifyStacks || Now.ElectrifyDuration > Base.ElectrifyDuration + .05f || Now.ElectricBonusPerStack > Base.ElectricBonusPerStack + .001f });
        Rows.Add({ TEXT("过载（门槛 / 半径 / 伤害）"),
            FString::Printf(TEXT("%d 层 · %.2f m · %.0f"), Base.OverloadStacks, Base.OverloadRange / 100.f, Base.OverloadDamage),
            Now.OverloadMagicShredRatio > 0.f
                ? FString::Printf(TEXT("%d 层 · %.2f m · %.0f（蚀抗 −%.0f%%）"), Now.OverloadStacks, Now.OverloadRange / 100.f, Now.OverloadDamage, Now.OverloadMagicShredRatio * 100.f)
                : FString::Printf(TEXT("%d 层 · %.2f m · %.0f"), Now.OverloadStacks, Now.OverloadRange / 100.f, Now.OverloadDamage),
            Now.OverloadStacks < Base.OverloadStacks || Now.OverloadRange > Base.OverloadRange + .5f || Now.OverloadDamage > Base.OverloadDamage + .5f || Now.OverloadMagicShredRatio > 0.f });
        Rows.Add({ TEXT("射程 / 冷却 / 施法速度"),
            FString::Printf(TEXT("%.1f m · %.1f s · %.2f×"), Base.Range / 100.f, Base.Cooldown, Base.CastSpeed),
            FString::Printf(TEXT("%.1f m · %.1f s · %.2f×"), Now.Range / 100.f, Now.Cooldown, Now.CastSpeed),
            Now.Range > Base.Range + .5f || Now.Cooldown < Base.Cooldown - .05f || Now.CastSpeed > Base.CastSpeed + .01f });
        Rows.Add({ TEXT("暴击 / 暴伤 / 过载击杀回涌"),
            FString::Printf(TEXT("%.1f%% · +%.0f%% · 无"), Base.CriticalChance, Base.CriticalDamageBonus * 100.f),
            Now.RefluxMaxTriggers > 0
                ? FString::Printf(TEXT("%.1f%% · +%.0f%% · −%s s / +%.0f MP"), Now.CriticalChance, Now.CriticalDamageBonus * 100.f, *FString::SanitizeFloat(Now.RefluxCooldownRefund, 0), Now.RefluxManaRefund)
                : FString::Printf(TEXT("%.1f%% · +%.0f%% · 无"), Now.CriticalChance, Now.CriticalDamageBonus * 100.f),
            Now.CriticalChance > Base.CriticalChance + .1f || Now.CriticalDamageBonus > Base.CriticalDamageBonus + .001f || Now.RefluxMaxTriggers > 0 });
        Rows.Add({ TEXT("核心 · 孤雷回弹"), TEXT("未激活"), Now.bVoltaicBounceCore
            ? FString::Printf(TEXT("弹跳 %.0f%% · 孤敌天雷 +%.0f%%/段（限 %d 段）+%.0f 削韧"), Now.BounceRepeatDamageRatio * 100.f, Now.SkyThunderPerHopRatio * 100.f, Now.SkyThunderMaxHops, Now.SkyThunderToughness)
            : FString(TEXT("未激活")), Now.bVoltaicBounceCore });
    }
    else if(SpecSkill == TEXT("thunderLance"))
    {
        const auto Base = Model->ElectricMagicStats(TEXT("thunderLance"), -1, false), Now = Model->ElectricMagicStats(TEXT("thunderLance"), -1, true);
        Rows.Add({ TEXT("半宽 / 射程 / 击退"),
            FString::Printf(TEXT("%.2f m · %.0f m · %.2f m"), Base.HalfWidth / 100.f, Base.Hit.Range / 100.f, Base.Knockback / 100.f),
            FString::Printf(TEXT("%.2f m · %.0f m · %.2f m"), Now.HalfWidth / 100.f, Now.Hit.Range / 100.f, Now.Knockback / 100.f),
            Now.HalfWidth > Base.HalfWidth + .5f || Now.Hit.Range > Base.Hit.Range + 1.f || Now.Knockback > Base.Knockback + .5f });
        Rows.Add({ TEXT("贯体递增 / 削韧 / 终点爆"),
            TEXT("无"),
            Now.LanceToughness > 0.f || Now.EndBlastRadiusCM > 0.f
                ? FString::Printf(TEXT("+%.0f%%/穿（限 %d）· %.0f 削韧 · %.1f m %.0f%% 爆"), Now.PierceRampPerTarget * 100.f, Now.PierceRampMaxStacks, Now.LanceToughness, Now.EndBlastRadiusCM / 100.f, Now.EndBlastDamageRatio * 100.f)
                : FString(TEXT("无")),
            Now.LanceToughness > 0.f || Now.EndBlastRadiusCM > 0.f });
        Rows.Add({ TEXT("感电增伤 / 叠层 / 时长"),
            FString::Printf(TEXT("+%.0f%%/层 · +%d 层 · %.1f s"), Base.StackDamage * 100.f, Base.Hit.ElectrifyStacks, Base.Hit.ElectrifyDuration),
            FString::Printf(TEXT("+%.0f%%/层 · +%d 层 · %.1f s"), Now.StackDamage * 100.f, Now.Hit.ElectrifyStacks, Now.Hit.ElectrifyDuration),
            Now.StackDamage > Base.StackDamage + .001f || Now.Hit.ElectrifyStacks > Base.Hit.ElectrifyStacks || Now.Hit.ElectrifyDuration > Base.Hit.ElectrifyDuration + .05f });
        Rows.Add({ TEXT("穿魔狙心（魔穿 / 爆头暴伤 / 蚀抗）"),
            TEXT("0% · +0% · 无"),
            Now.Hit.MagicPenetration > Base.Hit.MagicPenetration + .001f || Now.HeadshotCritDamageBonus > 0.f || Now.MagicShredRatio > 0.f
                ? FString::Printf(TEXT("穿 %.0f%% · 爆伤 +%.0f%% · −%.0f%%（%.0f s）"), (Now.Hit.MagicPenetration - Base.Hit.MagicPenetration) * 100.f, Now.HeadshotCritDamageBonus * 100.f, Now.MagicShredRatio * 100.f, Now.MagicShredSeconds)
                : FString(TEXT("0% · +0% · 无")),
            Now.Hit.MagicPenetration > Base.Hit.MagicPenetration + .001f || Now.HeadshotCritDamageBonus > 0.f || Now.MagicShredRatio > 0.f });
        Rows.Add({ TEXT("满充时长 / 散射 / 蓝耗"),
            FString::Printf(TEXT("%.2f s · 100%% · %.0f MP"), Base.MaxCharge, Base.Hit.ManaCost),
            FString::Printf(TEXT("%.2f s · %.0f%% · %.0f MP"), Now.MaxCharge, Now.SpreadScale * 100.f, Now.Hit.ManaCost),
            Now.MaxCharge < Base.MaxCharge - .01f || Now.SpreadScale < .99f || Now.Hit.ManaCost < Base.Hit.ManaCost - .5f });
        Rows.Add({ TEXT("冷却 / 超导回充（限 4 次）"),
            FString::Printf(TEXT("%.1f s · 无"), Base.Hit.Cooldown),
            Now.RefluxMaxTriggers > 0
                ? FString::Printf(TEXT("%.1f s · −%s s / +%.0f MP"), Now.Hit.Cooldown, *FString::SanitizeFloat(Now.RefluxCooldownRefund, 0), Now.RefluxManaRefund)
                : FString::Printf(TEXT("%.1f s · 无"), Now.Hit.Cooldown),
            Now.Hit.Cooldown < Base.Hit.Cooldown - .05f || Now.RefluxMaxTriggers > 0 });
        Rows.Add({ TEXT("核心 · 行雷过充"),
            TEXT("未激活"),
            Now.bMobileOverchargeCore
                ? FString::Printf(TEXT("%.0f%% 移速 −%.0f%% 伤 · %.1f s 过充至 %.0f%% · 穿墙 %.1f m · %.1f s 强晕"), Now.MobileMoveSpeedScale * 100.f, Now.ChargeDamageReduction * 100.f, Now.OverchargeSeconds, (1.f + Now.OverchargeDamageBonus) * 100.f, Now.OverchargeWallPierceCM / 100.f, Now.OverchargeStunSeconds)
                : FString(TEXT("未激活")),
            Now.bMobileOverchargeCore });
    }
    else if(SpecSkill == TEXT("thunderJudgment"))
    {
        const auto Base = Model->ThunderJudgmentStats(-1, false), Now = Model->ThunderJudgmentStats(-1, true);
        Rows.Add({ TEXT("天劫半径 / 核心区 / 射程"),
            FString::Printf(TEXT("%.1f m · %.1f m · %.1f m"), Base.Radius / 100.f, Base.InnerRadius / 100.f, Base.Range / 100.f),
            FString::Printf(TEXT("%.1f m · %.1f m · %.1f m"), Now.Radius / 100.f, Now.InnerRadius / 100.f, Now.Range / 100.f),
            Now.Radius > Base.Radius + .5f || Now.InnerRadius > Base.InnerRadius + .5f || Now.Range > Base.Range + .5f });
        Rows.Add({ TEXT("每波落雷数 / 落雷削韧"),
            FString::Printf(TEXT("%d 道 · 0"), Base.BoltsPerWave),
            FString::Printf(TEXT("%d 道 · %.0f 削韧"), Now.BoltsPerWave, Now.BarrageToughness),
            Now.BoltsPerWave > Base.BoltsPerWave || Now.BarrageToughness > 0.f });
        Rows.Add({ TEXT("感电总爆（每层 / 过载门槛）"),
            FString::Printf(TEXT("+%.0f%%/层（限 %d）· ≥%d 层"), Base.DetonationBonusPerStack * 100.f, Base.DetonationMaxStacks, Base.DetonationOverloadThreshold),
            FString::Printf(TEXT("+%.0f%%/层（限 %d）· ≥%d 层"), Now.DetonationBonusPerStack * 100.f, Now.DetonationMaxStacks, Now.DetonationOverloadThreshold),
            Now.DetonationBonusPerStack > Base.DetonationBonusPerStack + .001f || Now.DetonationOverloadThreshold < Base.DetonationOverloadThreshold });
        Rows.Add({ TEXT("裂魔神裁（无视魔抗 / 蚀抗）"),
            TEXT("0% · 无"),
            Now.VerdictMagicPenetration > 0.f || Now.VerdictShredRatio > 0.f
                ? FString::Printf(TEXT("无视 %.0f%% · −%.0f%%（%.1f s）"), Now.VerdictMagicPenetration * 100.f, Now.VerdictShredRatio * 100.f, Now.VerdictShredSeconds)
                : FString(TEXT("0% · 无")),
            Now.VerdictMagicPenetration > 0.f || Now.VerdictShredRatio > 0.f });
        Rows.Add({ TEXT("预警时长 / 蓝耗 / 瞬凝雷护"),
            FString::Printf(TEXT("%.2f s · %.0f MP · 无"), Base.WarningSeconds, Base.ManaCost),
            Now.WardSeconds > 0.f
                ? FString::Printf(TEXT("%.2f s · %.0f MP · −%.0f%%（%.1f s）"), Now.WarningSeconds, Now.ManaCost, Now.WardReduction * 100.f, Now.WardSeconds)
                : FString::Printf(TEXT("%.2f s · %.0f MP · 无"), Now.WarningSeconds, Now.ManaCost),
            Now.WarningSeconds < Base.WarningSeconds - .01f || Now.ManaCost < Base.ManaCost - .5f || Now.WardSeconds > 0.f });
        Rows.Add({ TEXT("劫雷回涌（过载 / 击杀返还）"),
            TEXT("无"),
            Now.RefluxMaxTriggers > 0
                ? FString::Printf(TEXT("−%s s / +%.0f MP（限 %d 次）"), *FString::SanitizeFloat(Now.RefluxCooldownRefund, 0), Now.RefluxManaRefund, Now.RefluxMaxTriggers)
                : FString(TEXT("无")),
            Now.RefluxMaxTriggers > 0 });
        Rows.Add({ TEXT("核心 · 永劫磁核"),
            TEXT("未激活"),
            Now.bEternalCore
                ? FString::Printf(TEXT("%.1f s 磁核：牵引 %.0f cm · %d 弧 %.0f%% · 坍缩 %.0f%% 终末 +%.0f 削韧"), Now.CoreDuration, Now.CorePullCM, Now.CoreMaxArcTargets, Now.CoreArcBarrageRatio * 100.f, Now.CoreCollapseVerdictRatio * 100.f, Now.CoreCollapseToughness)
                : FString(TEXT("未激活")),
            Now.bEternalCore });
    }
    else if(SpecSkill == TEXT("holyLight"))
    {
        const auto Base = Model->HolyLightStats(-1, false), Now = Model->HolyLightStats(-1, true);
        Rows.Add({ TEXT("治疗量 / 圣光愈合"),
            Base.RenewalStacks > 0
                ? FString::Printf(TEXT("%.0f · %d 层 / %.0f s"), Base.Healing, Base.RenewalStacks, Base.RenewalSeconds)
                : FString::Printf(TEXT("%.0f · 无"), Base.Healing),
            Now.RenewalStacks > 0
                ? FString::Printf(TEXT("%.0f · %d 层 / %.0f s"), Now.Healing, Now.RenewalStacks, Now.RenewalSeconds)
                : FString::Printf(TEXT("%.0f · 无"), Now.Healing),
            Now.Healing > Base.Healing + .5f || Now.RenewalStacks > Base.RenewalStacks });
        Rows.Add({ TEXT("净罪圣佑（净化 / 圣佑 / 净化回血）"),
            TEXT("无"),
            Now.CleanseCount > 0
                ? FString::Printf(TEXT("净 %d 条 · −%.0f%%（%.1f s）· +%.0f%%/条"), Now.CleanseCount, Now.WardReduction * 100.f, Now.WardSeconds, Now.CleanseHealPercent * 100.f)
                : FString(TEXT("无")),
            Now.CleanseCount > 0 });
        Rows.Add({ TEXT("对敌伤害 / 僵尸倍率 / 削韧"),
            FString::Printf(TEXT("%.0f · %.1f× · 0"), Base.Damage, Base.ZombieMultiplier),
            FString::Printf(TEXT("%.0f · %.1f× · %.0f"), Now.Damage, Now.ZombieMultiplier, Now.SmiteToughness),
            Now.Damage > Base.Damage + .5f || Now.ZombieMultiplier > Base.ZombieMultiplier + .05f || Now.SmiteToughness > 0.f });
        Rows.Add({ TEXT("神罚烙印（魔穿 / 溅射 / 蚀抗虚弱）"),
            TEXT("0% · 无"),
            Now.SplashDamageRatio > 0.f || Now.MagicShredRatio > 0.f || Now.WeaknessStacks > 0
                ? FString::Printf(TEXT("穿 %.0f%% · %.1f m %.0f%% · −%.0f%% / %d 层虚弱"), (Now.MagicPenetration - Base.MagicPenetration) * 100.f, Now.SplashRadiusCM / 100.f, Now.SplashDamageRatio * 100.f, Now.MagicShredRatio * 100.f, Now.WeaknessStacks)
                : FString(TEXT("0% · 无")),
            Now.MagicPenetration > Base.MagicPenetration + .001f || Now.SplashDamageRatio > 0.f || Now.MagicShredRatio > 0.f || Now.WeaknessStacks > 0 });
        Rows.Add({ TEXT("射程 / 锁敌半径 / 施法速度"),
            FString::Printf(TEXT("%.1f m · %.1f m · %.2f×"), Base.Range / 100.f, Base.AimRadius / 100.f, Base.CastSpeed),
            FString::Printf(TEXT("%.1f m · %.1f m · %.2f×"), Now.Range / 100.f, Now.AimRadius / 100.f, Now.CastSpeed),
            Now.Range > Base.Range + .5f || Now.AimRadius > Base.AimRadius + .5f || Now.CastSpeed > Base.CastSpeed + .01f });
        Rows.Add({ TEXT("蓝耗 / 冷却 / 恩典涌流"),
            FString::Printf(TEXT("%.0f MP · %.1f s · 无"), Base.ManaCost, Base.Cooldown),
            Now.RefluxCooldownRefund > 0.f
                ? FString::Printf(TEXT("%.0f MP · %.1f s · +%d 加速 · −%s s / +%.0f MP"), Now.ManaCost, Now.Cooldown, Now.CastHasteStacks - Base.CastHasteStacks, *FString::SanitizeFloat(Now.RefluxCooldownRefund, 0), Now.RefluxManaRefund)
                : FString::Printf(TEXT("%.0f MP · %.1f s · 无"), Now.ManaCost, Now.Cooldown),
            Now.ManaCost < Base.ManaCost - .5f || Now.Cooldown < Base.Cooldown - .05f || Now.RefluxCooldownRefund > 0.f });
        Rows.Add({ TEXT("核心 · 光盾圣耀"),
            TEXT("未激活"),
            Now.bMartyrAegisCore
                ? FString::Printf(TEXT("溢疗 %.0f%% 盾（上限 %.0f%% HP · %.0f s）· %.1f m %.0f%% 圣爆 %.1f s 晕 · %.1f m %.1f s 致盲"), Now.ShieldConvertRatio * 100.f, Now.ShieldMaxHpRatio * 100.f, Now.ShieldDurationSeconds, Now.NovaRadiusCM / 100.f, Now.NovaDamageRatio * 100.f, Now.NovaStunSeconds, Now.BlindRadiusCM / 100.f, Now.BlindStunSeconds)
                : FString(TEXT("未激活")),
            Now.bMartyrAegisCore });
    }
    else if(SpecSkill == TEXT("sanctuaryDomain"))
    {
        const auto Base = Model->SanctuaryDomainStats(-1, false), Now = Model->SanctuaryDomainStats(-1, true);
        Rows.Add({ TEXT("每跳治疗 / 圣光续疗"),
            Base.RenewalStacks > 0
                ? FString::Printf(TEXT("%.0f · %d 层 / %.0f s"), Base.TickHeal, Base.RenewalStacks, Base.RenewalSeconds)
                : FString::Printf(TEXT("%.0f · 无"), Base.TickHeal),
            Now.RenewalStacks > 0
                ? FString::Printf(TEXT("%.0f · %d 层 / %.0f s"), Now.TickHeal, Now.RenewalStacks, Now.RenewalSeconds)
                : FString::Printf(TEXT("%.0f · 无"), Now.TickHeal),
            Now.TickHeal > Base.TickHeal + .5f || Now.RenewalStacks > Base.RenewalStacks });
        Rows.Add({ TEXT("净化间隔 / 净化回血 / 圣佑"),
            FString::Printf(TEXT("%.1f s · 无"), Base.CleanseIntervalSeconds),
            Now.CleanseHealPercent > 0.f || Now.CleanseWardReduction > 0.f
                ? FString::Printf(TEXT("%.1f s · +%.0f%% HP · −%.0f%%（%.0f s）"), Now.CleanseIntervalSeconds, Now.CleanseHealPercent * 100.f, Now.CleanseWardReduction * 100.f, Now.CleanseWardSeconds)
                : FString::Printf(TEXT("%.1f s · 无"), Now.CleanseIntervalSeconds),
            Now.CleanseIntervalSeconds < Base.CleanseIntervalSeconds - .05f || Now.CleanseHealPercent > 0.f });
        Rows.Add({ TEXT("领域半径 / 每跳光伤 / 亡灵倍率 / 减速"),
            FString::Printf(TEXT("%.2f m · %.0f · %.1f× · 无"), Base.RadiusCM / 100.f, Base.TickDamage, Base.ZombieMultiplier),
            Now.EnemySlowPercent > 0.f
                ? FString::Printf(TEXT("%.2f m · %.0f · %.1f× · −%.0f%% 移速"), Now.RadiusCM / 100.f, Now.TickDamage, Now.ZombieMultiplier, Now.EnemySlowPercent * 100.f)
                : FString::Printf(TEXT("%.2f m · %.0f · %.1f× · 无"), Now.RadiusCM / 100.f, Now.TickDamage, Now.ZombieMultiplier),
            Now.RadiusCM > Base.RadiusCM + .5f || Now.TickDamage != Base.TickDamage || Now.EnemySlowPercent > 0.f });
        Rows.Add({ TEXT("裁决震波（每 3 s 爆发 / 削韧 / 蚀抗）"),
            TEXT("未激活"),
            Now.PulseDamageRatio > 0.f
                ? FString::Printf(TEXT("%.0f%% 光伤 · %.0f 削韧 · −%.0f%% 魔抗（%.0f s）"), Now.PulseDamageRatio * 100.f, Now.PulseToughness, Now.PulseMagicShredRatio * 100.f, Now.PulseMagicShredSeconds)
                : FString(TEXT("未激活")),
            Now.PulseDamageRatio > 0.f });
        Rows.Add({ TEXT("持续 / 冷却 / 蓝耗 / 施法者减伤"),
            FString::Printf(TEXT("%.1f s · %.1f s · %.0f MP · 0%%"), Base.Duration, Base.Cooldown, Base.ManaCost),
            FString::Printf(TEXT("%.1f s · %.1f s · %.0f MP · −%.0f%%"), Now.Duration, Now.Cooldown, Now.ManaCost, Now.CasterDamageReduction * 100.f),
            Now.Duration > Base.Duration + .05f || Now.Cooldown < Base.Cooldown - .05f || Now.ManaCost < Base.ManaCost - .5f || Now.CasterDamageReduction > 0.f });
        Rows.Add({ TEXT("恩典回涌（击杀 / 净化返还）"),
            TEXT("无"),
            Now.RefluxMaxTriggers > 0
                ? FString::Printf(TEXT("−%.1f s / +%.0f MP（上限 %d 次）"), Now.RefluxCooldownRefund, Now.RefluxManaRefund, Now.RefluxMaxTriggers)
                : FString(TEXT("无")),
            Now.RefluxMaxTriggers > 0 });
        Rows.Add({ TEXT("核心形态"),
            TEXT("移动圣域（默认）"),
            Now.bRadiantCitadelCore
                ? FString::Printf(TEXT("圣城庇护：移动扩域 · 溢疗 %.0f%% 盾（上限 %.0f%% HP）· 友方移速 +%.0f%%"), Now.OverhealShieldRatio * 100.f, Now.OverhealShieldCapMaxHpRatio * 100.f, Now.AllyMoveSpeedBonus * 100.f)
                : Now.bBlazingSanctuaryCore
                    ? FString::Printf(TEXT("炽阳圣域：定点锚固 · 穿 +%.0f%% · 终局 %.0f%% 圣爆（%.0f 削韧 / %.1f s 晕）"), (Now.MagicPenetration - Base.MagicPenetration) * 100.f, Now.FinaleDamageRatio * 100.f, Now.FinaleToughness, Now.FinaleStunSeconds)
                    : FString(TEXT("移动圣域（默认）")),
            Now.bRadiantCitadelCore || Now.bBlazingSanctuaryCore });
    }
    else if(SpecSkill == TEXT("stormDomain"))
    {
        const auto Base = Model->ElectricMagicStats(TEXT("stormDomain"), -1, false), Now = Model->ElectricMagicStats(TEXT("stormDomain"), -1, true);
        Rows.Add({ TEXT("领域半径 / 持续 / 落雷间隔"),
            FString::Printf(TEXT("%.2f m · %.1f s · %.2f s"), Base.Radius / 100.f, Base.Duration, Base.StrikeSeconds),
            FString::Printf(TEXT("%.2f m · %.1f s · %.2f s"), Now.Radius / 100.f, Now.Duration, Now.StrikeSeconds),
            Now.Radius > Base.Radius + .5f || Now.Duration > Base.Duration + .05f || Now.StrikeSeconds < Base.StrikeSeconds - .01f });
        Rows.Add({ TEXT("每拍副雷 / 传导距离 / 逐跳衰减"),
            FString::Printf(TEXT("+0 道 · %.1f m · %.0f%%"), Base.Hit.ChainRange / 100.f, Base.Hit.ChainDecay * 100.f),
            Now.DomainExtraBolts > 0
                ? FString::Printf(TEXT("+%d 道（%.0f%%）· %.1f m · %.0f%%"), Now.DomainExtraBolts, Now.DomainSubBoltDamageRatio * 100.f, Now.Hit.ChainRange / 100.f, Now.Hit.ChainDecay * 100.f)
                : FString::Printf(TEXT("+0 道 · %.1f m · %.0f%%"), Now.Hit.ChainRange / 100.f, Now.Hit.ChainDecay * 100.f),
            Now.DomainExtraBolts > 0 || Now.Hit.ChainRange > Base.Hit.ChainRange + .5f || Now.Hit.ChainDecay < Base.Hit.ChainDecay - .01f });
        Rows.Add({ TEXT("落雷伤害 / 眩晕 / 主雷削韧"),
            FString::Printf(TEXT("%.0f · %.2f s · 0"), Base.Hit.Damage, Base.Hit.StunSeconds),
            FString::Printf(TEXT("%.0f · %.2f s · %.0f"), Now.Hit.Damage, Now.Hit.StunSeconds, Now.DomainToughness),
            Now.Hit.Damage > Base.Hit.Damage + .5f || Now.Hit.StunSeconds > Base.Hit.StunSeconds + .01f || Now.DomainToughness > 0.f });
        Rows.Add({ TEXT("感电 / 过载伤害 / 范围 / 蚀抗"),
            FString::Printf(TEXT("+%d 层 %.1f s · %.0f · %.1f m · 无"), Base.Hit.ElectrifyStacks, Base.Hit.ElectrifyDuration, Base.Hit.OverloadDamage, Base.Hit.OverloadRange / 100.f),
            Now.DomainOverloadShredRatio > 0.f
                ? FString::Printf(TEXT("+%d 层 %.1f s · %.0f · %.1f m · −%.0f%%"), Now.Hit.ElectrifyStacks, Now.Hit.ElectrifyDuration, Now.Hit.OverloadDamage, Now.Hit.OverloadRange / 100.f, Now.DomainOverloadShredRatio * 100.f)
                : FString::Printf(TEXT("+%d 层 %.1f s · %.0f · %.1f m · 无"), Now.Hit.ElectrifyStacks, Now.Hit.ElectrifyDuration, Now.Hit.OverloadDamage, Now.Hit.OverloadRange / 100.f),
            Now.Hit.ElectrifyStacks > Base.Hit.ElectrifyStacks || Now.Hit.OverloadDamage > Base.Hit.OverloadDamage + .5f || Now.DomainOverloadShredRatio > 0.f });
        Rows.Add({ TEXT("巡航移速 / 全伤减免 / 蓝耗"),
            FString::Printf(TEXT("+0%% · −0%% · %.0f MP"), Base.Hit.ManaCost),
            FString::Printf(TEXT("+%.0f%% · −%.0f%% · %.0f MP"), (Now.DomainMoveSpeedScale - 1.f) * 100.f, Now.DomainDamageReduction * 100.f, Now.Hit.ManaCost),
            Now.DomainMoveSpeedScale > 1.001f || Now.DomainDamageReduction > 0.f || Now.Hit.ManaCost < Base.Hit.ManaCost - .5f });
        Rows.Add({ TEXT("冷却 / 过载击杀回涌（限 5 次）"),
            FString::Printf(TEXT("%.1f s · 无"), Base.Hit.Cooldown),
            Now.DomainRefluxMaxTriggers > 0
                ? FString::Printf(TEXT("%.1f s · −%s s / +%.0f MP"), Now.Hit.Cooldown, *FString::SanitizeFloat(Now.DomainRefluxCooldownRefund, 0), Now.DomainRefluxManaRefund)
                : FString::Printf(TEXT("%.1f s · 无"), Now.Hit.Cooldown),
            Now.Hit.Cooldown < Base.Hit.Cooldown - .05f || Now.DomainRefluxMaxTriggers > 0 });
        Rows.Add({ TEXT("核心 A · 雷脉共鸣（二选一）"),
            TEXT("未激活"),
            Now.bConduitResonanceCore
                ? FString::Printf(TEXT("雷系命中补落 %.0f%% 共鸣雷 +%d 感电 · 全雷暴击率+%.0f%% · 延至 +%.1f s"), Now.ResonanceDamageRatio * 100.f, Now.ResonanceElectrifyStacks, Now.ResonanceCritChanceBonus, Now.ResonanceMaxExtendSeconds)
                : (Now.bStormBeaconCore ? FString(TEXT("已选风暴信标（互斥）")) : FString(TEXT("未激活"))),
            Now.bConduitResonanceCore });
        Rows.Add({ TEXT("核心 B · 风暴信标（二选一）"),
            TEXT("未激活"),
            Now.bStormBeaconCore
                ? FString::Printf(TEXT("再按锚定 +%.0f s / 频 +%.0f%% / 径 +%.0f%% · 终幕 %.0f m %.0f%% 伤 %.1f s 晕"), Now.BeaconExtendSeconds, Now.BeaconStrikeRateBonus * 100.f, Now.BeaconRadiusBonus * 100.f, Now.BeaconFinaleRadiusCM / 100.f, Now.BeaconFinaleDamageRatio * 100.f, Now.BeaconFinaleStunSeconds)
                : (Now.bConduitResonanceCore ? FString(TEXT("已选雷脉共鸣（互斥）")) : FString(TEXT("未激活"))),
            Now.bStormBeaconCore });
    }
    else if(SpecSkill == TEXT("shieldCharge"))
    {
        const auto Base = Model->ShieldChargeStats(-1, false), Now = Model->ShieldChargeStats(-1, true);
        Rows.Add({ TEXT("冲撞伤害 / 削韧 / 横扫宽度"),
            FString::Printf(TEXT("%.0f · %.0f · %.2f m"), Base.Damage, Base.ToughnessDamage, Base.HitWidthCM / 100.f),
            FString::Printf(TEXT("%.0f · %.0f · %.2f m"), Now.Damage, Now.ToughnessDamage, Now.HitWidthCM / 100.f),
            Now.Damage > Base.Damage + .5f || Now.ToughnessDamage > Base.ToughnessDamage + .5f || Now.HitWidthCM > Base.HitWidthCM + .5f });
        Rows.Add({ TEXT("碎甲重震（物易伤 / 暴易伤 / 撞墙领主）"),
            TEXT("无"),
            Now.PhysicalVulnerabilityBonus > 0.f || Now.ArrestWallBonusDamageRatio > 0.f
                ? FString::Printf(TEXT("+%.0f%% / %d 层 · +%.0f%% 伤 +%s s 晕"), Now.PhysicalVulnerabilityBonus * 100.f, Now.CritVulnerabilityStacks, Now.ArrestWallBonusDamageRatio * 100.f, *FString::SanitizeFloat(Now.ArrestWallBonusStunSeconds, 0))
                : FString(TEXT("无")),
            Now.PhysicalVulnerabilityBonus > 0.f || Now.ArrestWallBonusDamageRatio > 0.f });
        Rows.Add({ TEXT("正面减伤 / 格挡扇区 / 铁壁余势"),
            FString::Printf(TEXT("%.0f%% · %.0f° · 无"), Base.FrontalDamageReduction * 100.f, Base.GuardHalfAngleDegrees * 2.f),
            Now.PostWardSeconds > 0.f
                ? FString::Printf(TEXT("%.0f%% · %.0f° · −%.0f%%（%s s）"), Now.FrontalDamageReduction * 100.f, Now.GuardHalfAngleDegrees * 2.f, Now.PostWardDamageReduction * 100.f, *FString::SanitizeFloat(Now.PostWardSeconds, 0))
                : FString::Printf(TEXT("%.0f%% · %.0f° · 无"), Now.FrontalDamageReduction * 100.f, Now.GuardHalfAngleDegrees * 2.f),
            Now.FrontalDamageReduction > Base.FrontalDamageReduction + .001f || Now.GuardHalfAngleDegrees > Base.GuardHalfAngleDegrees + 1.f || Now.PostWardSeconds > 0.f });
        Rows.Add({ TEXT("逆势蓄震（挡击增伤 / 气浪虚弱 / 回体）"),
            TEXT("无"),
            Now.CounterShockMaxStacks > 0
                ? FString::Printf(TEXT("+%.0f%%/层（限 %d）· %.1f m %d 层虚弱 · +%.0f 体"), Now.CounterShockDamageBonusPerStack * 100.f, Now.CounterShockMaxStacks, Now.CounterShockRadiusCM / 100.f, Now.CounterShockWeaknessStacks, Now.CounterShockStaminaRefund)
                : FString(TEXT("无")),
            Now.CounterShockMaxStacks > 0 });
        Rows.Add({ TEXT("突进距离 / 击退距离 / 体力消耗"),
            FString::Printf(TEXT("%.2f m · %.2f m · %.0f 体"), Base.ChargeDistanceCM / 100.f, Base.KnockbackCM / 100.f, Base.StaminaCost),
            FString::Printf(TEXT("%.2f m · %.2f m · %.0f 体"), Now.ChargeDistanceCM / 100.f, Now.KnockbackCM / 100.f, Now.StaminaCost),
            Now.ChargeDistanceCM > Base.ChargeDistanceCM + .5f || Now.KnockbackCM > Base.KnockbackCM + .5f || Now.StaminaCost < Base.StaminaCost - .5f });
        Rows.Add({ TEXT("冷却 / 破阵回涌（击杀翻倍，限 5 次）"),
            FString::Printf(TEXT("%.1f s · 无"), Base.CooldownSeconds),
            Now.RefluxMaxTriggers > 0
                ? FString::Printf(TEXT("%.1f s · −%s s / +%.0f 体"), Now.CooldownSeconds, *FString::SanitizeFloat(Now.RefluxCooldownRefund, 0), Now.RefluxStaminaRefund)
                : FString::Printf(TEXT("%.1f s · 无"), Now.CooldownSeconds),
            Now.CooldownSeconds < Base.CooldownSeconds - .05f || Now.RefluxMaxTriggers > 0 });
        Rows.Add({ TEXT("核心 A · 撼地终结（二选一）"),
            TEXT("未激活"),
            Now.bEarthshatterCore
                ? FString::Printf(TEXT("裹挟≤%d 敌（终点强倒 %.1f / %.1f s）· %.1f m %.0f%%（急停 %.1f m %.0f%% +%.0f%%/敌限%d）+%.0f 削韧"),
                    Now.EarthshatterMaxCarryTargets, Now.EarthshatterCarryKnockdownSeconds, Now.EarthshatterArrestCarryKnockdownSeconds,
                    Now.EarthshatterRadiusCM / 100.f, Now.EarthshatterDamageRatio * 100.f,
                    Now.EarthshatterArrestRadiusCM / 100.f, Now.EarthshatterArrestDamageRatio * 100.f,
                    Now.EarthshatterCarryArrestBonusPerTarget * 100.f, Now.EarthshatterCarryArrestBonusMaxStacks, Now.EarthshatterToughness)
                : (Now.bVanguardComboCore ? FString(TEXT("已选战阵连击（互斥）")) : FString(TEXT("未激活"))),
            Now.bEarthshatterCore });
        Rows.Add({ TEXT("核心 B · 战阵连击（二选一）"),
            TEXT("未激活"),
            Now.bVanguardComboCore
                ? FString::Printf(TEXT("240° 格挡免减速 · %.0f s 乘胜：重置免体盾击 +%.0f%% 伤 +%.0f 削韧 +%.0f%% 攻速"), Now.MomentumSeconds, Now.MomentumDamageBonus * 100.f, Now.MomentumToughnessBonus, Now.MomentumAttackSpeedBonus * 100.f)
                : (Now.bEarthshatterCore ? FString(TEXT("已选撼地终结（互斥）")) : FString(TEXT("未激活"))),
            Now.bVanguardComboCore });
    }
    else if(SpecSkill == TEXT("shieldSlam"))
    {
        const auto Base = Model->ShieldSlamStats(-1, false), Now = Model->ShieldSlamStats(-1, true);
        Rows.Add({ TEXT("扇形半径 / 角度 / 削韧"),
            FString::Printf(TEXT("%.2f m · %.0f° · %.0f"), Base.RangeCM / 100.f, Base.FanHalfAngleDegrees * 2.f, Base.ToughnessDamage),
            FString::Printf(TEXT("%.2f m · %.0f° · %.0f"), Now.RangeCM / 100.f, Now.FanHalfAngleDegrees * 2.f, Now.ToughnessDamage),
            Now.RangeCM > Base.RangeCM + .5f || Now.FanHalfAngleDegrees > Base.FanHalfAngleDegrees + .5f || Now.ToughnessDamage > Base.ToughnessDamage + .5f });
        Rows.Add({ TEXT("猛击伤害 / 眩晕 / 破甲腐蚀 / 撞墙"),
            FString::Printf(TEXT("%.0f · 无 · 无"), Base.Damage),
            Now.ArmorCorrosionStacks > 0 || Now.StunSeconds > 0.f
                ? FString::Printf(TEXT("%.0f · %s s 晕 · %d 层破甲 · 撞墙 +%.0f%%"), Now.Damage, *FString::SanitizeFloat(Now.StunSeconds, 0), Now.ArmorCorrosionStacks, Now.WallSlamBonusRatio * 100.f)
                : FString::Printf(TEXT("%.0f · 无 · 无"), Now.Damage),
            Now.Damage > Base.Damage + .5f || Now.ArmorCorrosionStacks > 0 || Now.StunSeconds > 0.f });
        Rows.Add({ TEXT("起手减伤 / 磐石钢护（每敌 / 上限）"),
            TEXT("0% · 无"),
            Now.CastFrontalDamageReduction > 0.f || Now.AegisDefenseMultiplier > 0.f
                ? FString::Printf(TEXT("−%.0f%% · 盾防×%s（上限 %.0f%% HP · %.0f s）"), Now.CastFrontalDamageReduction * 100.f, *FString::SanitizeFloat(Now.AegisDefenseMultiplier, 0), Now.AegisMaxHpCapRatio * 100.f, Now.AegisSeconds)
                : FString(TEXT("0% · 无")),
            Now.CastFrontalDamageReduction > 0.f || Now.AegisDefenseMultiplier > 0.f });
        Rows.Add({ TEXT("招架瞬扫（格挡 / 招架减 CD · 反扫）"),
            TEXT("无"),
            Now.ParryCooldownRefund > 0.f
                ? FString::Printf(TEXT("−%s / −%s s · 免体 +%.0f%% 伤 +%.0f 削韧"), *FString::SanitizeFloat(Now.BlockCooldownRefund, 0), *FString::SanitizeFloat(Now.ParryCooldownRefund, 0), Now.ParryCounterDamageBonus * 100.f, Now.ParryCounterToughnessBonus)
                : FString(TEXT("无")),
            Now.ParryCooldownRefund > 0.f });
        Rows.Add({ TEXT("击退距离 / 体力消耗 / 基础冷却"),
            FString::Printf(TEXT("%.2f m · %.0f 体 · %.1f s"), Base.KnockbackCM / 100.f, Base.StaminaCost, Base.CooldownSeconds),
            FString::Printf(TEXT("%.2f m · %.0f 体 · %.1f s"), Now.KnockbackCM / 100.f, Now.StaminaCost, Now.CooldownSeconds),
            Now.KnockbackCM > Base.KnockbackCM + .5f || Now.StaminaCost < Base.StaminaCost - .5f || Now.CooldownSeconds < Base.CooldownSeconds - .05f });
        Rows.Add({ TEXT("横扫回涌（每敌回体 / 双减 CD / 疾行）"),
            TEXT("无"),
            Now.RefluxMaxTriggers > 0
                ? FString::Printf(TEXT("+%.0f 体 · 猛击/冲撞 −%s s · ≥%d 敌移速 +%.0f%%"), Now.RefluxStaminaRefund, *FString::SanitizeFloat(Now.RefluxCooldownRefund, 0), Now.SwiftMinHits, Now.SwiftMoveSpeedBonus * 100.f)
                : FString(TEXT("无")),
            Now.RefluxMaxTriggers > 0 });
        Rows.Add({ TEXT("核心 A · 气浪重锤（二选一）"),
            TEXT("未激活"),
            Now.bGaleBlastCore
                ? FString::Printf(TEXT("%.1f m 穿透气浪 %.0f%% 伤 + 碎弹 · 破韧处决 +%.0f%% 击飞"), Now.GaleWaveRangeCM / 100.f, Now.GaleWaveDamageRatio * 100.f, Now.BrokenExecuteBonus * 100.f)
                : (Now.bBastionCounterCore ? FString(TEXT("已选铁壁反杀（互斥）")) : FString(TEXT("未激活"))),
            Now.bGaleBlastCore });
        Rows.Add({ TEXT("核心 B · 铁壁反杀（二选一）"),
            TEXT("未激活"),
            Now.bBastionCounterCore
                ? FString::Printf(TEXT("%.1f m 360° 回震 %.0f%% 满盾 · %.0f s 格挡−%.0f%% 招架+%.0f%% 自动反击波"), Now.AftershockRadiusCM / 100.f, Now.AftershockDamageRatio * 100.f, Now.BastionSeconds, Now.BastionGuardStaminaReduction * 100.f, Now.BastionParryWindowBonus * 100.f)
                : (Now.bGaleBlastCore ? FString(TEXT("已选气浪重锤（互斥）")) : FString(TEXT("未激活"))),
            Now.bBastionCounterCore });
    }
    else if(SpecSkill == TEXT("shieldThrow"))
    {
        const auto Base = Model->ShieldThrowStats(-1, false), Now = Model->ShieldThrowStats(-1, true);
        Rows.Add({ TEXT("弹射目标 / 弹射半径 / 碰墙追踪 / 削韧"),
            FString::Printf(TEXT("%d 个 · %.1f m · %.1f m · %.0f"), Base.MaxTargets, Base.RicochetRadiusCM / 100.f, Base.WallBankSearchRadiusCM / 100.f, Base.ToughnessDamage),
            FString::Printf(TEXT("%d 个 · %.1f m · %.1f m · %.0f"), Now.MaxTargets, Now.RicochetRadiusCM / 100.f, Now.WallBankSearchRadiusCM / 100.f, Now.ToughnessDamage),
            Now.MaxTargets > Base.MaxTargets || Now.RicochetRadiusCM > Base.RicochetRadiusCM + .5f || Now.WallBankSearchRadiusCM > Base.WallBankSearchRadiusCM + .5f || Now.ToughnessDamage > Base.ToughnessDamage + .5f });
        Rows.Add({ TEXT("飞盾伤害 / 递进弹射 / 破甲与暴击易伤"),
            FString::Printf(TEXT("%.0f · 无 · 无"), Base.Damage),
            Now.BounceDamageBonusPerHit > 0.f || Now.ArmorCorrosionStacks > 0
                ? FString::Printf(TEXT("%.0f · +%.0f%%/层（限 %d 层最高 +%.0f%%）· %d 层破甲 / %d 层暴易伤"),
                    Now.Damage, Now.BounceDamageBonusPerHit * 100.f, Now.BounceMaxStacks,
                    Now.BounceDamageBonusPerHit * float(Now.BounceMaxStacks) * 100.f,
                    Now.ArmorCorrosionStacks, Now.CritVulnerabilityStacks)
                : FString::Printf(TEXT("%.0f · 无 · 无"), Now.Damage),
            Now.Damage > Base.Damage + .5f || Now.BounceDamageBonusPerHit > 0.f || Now.ArmorCorrosionStacks > 0 });
        Rows.Add({ TEXT("脱手减伤 / 归盾磐石钢护（每敌 / 上限）"),
            TEXT("0% · 无"),
            Now.InFlightDamageReduction > 0.f || Now.AegisDefenseMultiplier > 0.f
                ? FString::Printf(TEXT("−%.0f%% · 盾防×%s（上限 %.0f%% HP · %.0f s）"), Now.InFlightDamageReduction * 100.f, *FString::SanitizeFloat(Now.AegisDefenseMultiplier, 0), Now.AegisMaxHpCapRatio * 100.f, Now.AegisSeconds)
                : FString(TEXT("0% · 无")),
            Now.InFlightDamageReduction > 0.f || Now.AegisDefenseMultiplier > 0.f });
        Rows.Add({ TEXT("单手协战（右手速 / 右手伤 / 接盾回体补弹）"),
            TEXT("无"),
            Now.SynergyActionSpeedBonus > 0.f || Now.SynergyRightHandDamageBonus > 0.f
                ? FString::Printf(TEXT("+%.0f%% 速 / +%.0f%% 伤（归后 %.1f s）· +%.0f 体 / 补弹 %.0f%%"), Now.SynergyActionSpeedBonus * 100.f, Now.SynergyRightHandDamageBonus * 100.f, Now.SynergyPostCatchSeconds, Now.CatchStaminaRestore, Now.CatchPistolReloadRatio * 100.f)
                : FString(TEXT("无")),
            Now.SynergyActionSpeedBonus > 0.f || Now.SynergyRightHandDamageBonus > 0.f });
        Rows.Add({ TEXT("恒定飞行速度 / 首段射程 / 体力消耗"),
            FString::Printf(TEXT("%.1f m/s · %.1f m · %.0f 体"), Base.FlightSpeedCMPerSec / 100.f, Base.RangeCM / 100.f, Base.StaminaCost),
            FString::Printf(TEXT("%.1f m/s · %.1f m · %.0f 体"), Now.FlightSpeedCMPerSec / 100.f, Now.RangeCM / 100.f, Now.StaminaCost),
            Now.FlightSpeedCMPerSec > Base.FlightSpeedCMPerSec + 1.f || Now.RangeCM > Base.RangeCM + .5f || Now.StaminaCost < Base.StaminaCost - .5f });
        Rows.Add({ TEXT("基础冷却 / 回旋涌流（每敌减 CD · 回体 · 疾行）"),
            FString::Printf(TEXT("%.1f s · 无"), Base.CooldownSeconds),
            Now.RefluxMaxTriggers > 0
                ? FString::Printf(TEXT("%.1f s · 飞盾−%s / 盾技−%s s · +%.0f 体 · ≥%d 敌 +%s%% 速"), Now.CooldownSeconds, *FString::SanitizeFloat(Now.RefluxCooldownRefund, 0), *FString::SanitizeFloat(Now.RefluxOtherShieldCdRefund, 0), Now.RefluxStaminaRefund, Now.SwiftMinHits, *FString::SanitizeFloat(Now.SwiftMoveSpeedBonus * 100.f, 0))
                : FString::Printf(TEXT("%.1f s · 无"), Now.CooldownSeconds),
            Now.CooldownSeconds < Base.CooldownSeconds - .05f || Now.RefluxMaxTriggers > 0 });
        Rows.Add({ TEXT("核心 A · 裁决震环（二选一）"),
            TEXT("未激活"),
            Now.bJudgmentVortexCore
                ? FString::Printf(TEXT("末跳 %.1f m %.0f%% 震环（折返 %.1f m %.0f%%）+%.0f 削韧 · 破韧处决 +%.0f%%"), Now.VortexRadiusCM / 100.f, Now.VortexDamageRatio * 100.f, Now.BankVortexRadiusCM / 100.f, Now.BankVortexDamageRatio * 100.f, Now.VortexToughness, Now.BrokenExecuteBonus * 100.f)
                : (Now.bBoomerangDuelistCore ? FString(TEXT("已选多重弹射（互斥）")) : FString(TEXT("未激活"))),
            Now.bJudgmentVortexCore });
        const float MinReboundM = [&]()
        {
            if (const auto* Spec = ColdSteelSkillTree::Get().Specs.Find(ShieldThrow::SkillId))
                if (const auto* Node = Spec->Find(TEXT("boomerangDuelistCore")))
                    return FMath::Clamp(Node->Param(TEXT("surfaceReboundMinDistanceMeters"), 2.2f), 1.5f, 3.8f);
            return 2.2f;
        }();
        Rows.Add({ TEXT("核心 B · 多重弹射（二选一）"),
            TEXT("未激活"),
            Now.bBoomerangDuelistCore
                ? FString::Printf(TEXT("往复弹射（复击 %.0f%%/%.0f%%/%.0f%% 伤 · %.0f/%.0f/%.0f 削韧 · %.1f s 晕）· 孤敌借 %.1f–%.1f m 硬面折返 · 回程穿透 %.0f%% 伤（不吃递进）· ≥%d 击 −%.0f%% CD 且 %.0f s 下次盾技免体"),
                    Now.LonePingPongDamageRatio * 100.f, Now.RepeatHitDamageRatio2 * 100.f, Now.RepeatHitDamageRatioFloor * 100.f,
                    Now.LonePingPongToughness, Now.RepeatHitToughness2, Now.RepeatHitToughnessFloor, Now.RepeatHitStunSeconds,
                    MinReboundM, Now.LonePingPongDistanceCM / 100.f, Now.ReturnSweepDamageRatio * 100.f,
                    Now.CatchMinHitsForTempo, Now.CatchCdPercentRefund * 100.f, Now.FreeShieldSkillSeconds)
                : (Now.bJudgmentVortexCore ? FString(TEXT("已选裁决震环（互斥）")) : FString(TEXT("未激活"))),
            Now.bBoomerangDuelistCore });
    }
    else if(SpecSkill == TEXT("flameArmor"))
    {
        const auto Base = Model->FireMagicStats(TEXT("flameArmor"), -1, false), Now = Model->FireMagicStats(TEXT("flameArmor"), -1, true);
        Rows.Add({ TEXT("武器附伤 / 武器灼烧"),
            FString::Printf(TEXT("%.0f · 无"), Base.Damage),
            Now.ArmorWeaponBurnMultiplier > 0.f
                ? FString::Printf(TEXT("%.0f · 1 层 %.1f s（×%.2f）"), Now.Damage, Now.ArmorWeaponBurnSeconds, Now.ArmorWeaponBurnMultiplier)
                : FString::Printf(TEXT("%.0f · 无"), Now.Damage),
            Now.Damage > Base.Damage + .5f || Now.ArmorWeaponBurnMultiplier > 0.f });
        Rows.Add({ TEXT("焰蚀破防（魔穿 / 易伤 / 削韧）"),
            TEXT("0% · 无"),
            Now.MagicPenetration > Base.MagicPenetration + .001f || Now.ArmorSunderFireVuln > 0.f
                ? FString::Printf(TEXT("无视 %.0f%% · +%.0f%% 火伤 · %.0f 削韧"), (Now.MagicPenetration - Base.MagicPenetration) * 100.f, Now.ArmorSunderFireVuln * 100.f, Now.ArmorSunderToughness)
                : FString(TEXT("0% · 无")),
            Now.MagicPenetration > Base.MagicPenetration + .001f || Now.ArmorSunderFireVuln > 0.f });
        Rows.Add({ TEXT("光环半径 / 每拍近身灼烧"),
            FString::Printf(TEXT("%.2f m · %.0f"), Base.AuraRadius / 100.f, Base.AuraDamage),
            FString::Printf(TEXT("%.2f m · %.0f"), Now.AuraRadius / 100.f, Now.AuraDamage),
            Now.AuraRadius > Base.AuraRadius + .5f || Now.AuraDamage > Base.AuraDamage + .5f });
        Rows.Add({ TEXT("余烬压迫（灼烧 / 减速 / 群敌增伤）"),
            TEXT("无"),
            Now.ArmorAuraBurnEveryTicks > 0
                ? FString::Printf(TEXT("每 %d 拍灼烧 · −%.0f%% 速 · +%.0f%%/敌（限 %d）"), Now.ArmorAuraBurnEveryTicks, Now.ArmorAuraSlowPercent * 100.f, Now.ArmorCrowdBonusPerTarget * 100.f, Now.ArmorCrowdMaxTargets)
                : FString(TEXT("无")),
            Now.ArmorAuraBurnEveryTicks > 0 });
        Rows.Add({ TEXT("持续 / 冷却 / 蓝耗"),
            FString::Printf(TEXT("%.0f s · %.1f s · %.0f MP"), Base.Duration, Base.Cooldown, Base.ManaCost),
            FString::Printf(TEXT("%.0f s · %.1f s · %.0f MP"), Now.Duration, Now.Cooldown, Now.ManaCost),
            Now.Duration > Base.Duration + .05f || Now.Cooldown < Base.Cooldown - .05f || Now.ManaCost < Base.ManaCost - .5f });
        Rows.Add({ TEXT("火衣护体（减伤 / 近战反击 / 击杀回涌）"),
            TEXT("无"),
            Now.ArmorDamageReduction > 0.f || Now.ArmorKillRefluxMax > 0
                ? FString::Printf(TEXT("−%.0f%% 伤 · %.0f%% 炎浪 · −%s s / +%.0f MP"), Now.ArmorDamageReduction * 100.f, Now.ArmorRetaliateRatio * 100.f, *FString::SanitizeFloat(Now.ArmorKillCooldownRefund, 0), Now.ArmorKillManaRefund)
                : FString(TEXT("无")),
            Now.ArmorDamageReduction > 0.f || Now.ArmorKillRefluxMax > 0 });
        Rows.Add({ TEXT("核心 · 焚锋引爆"),
            TEXT("未激活"),
            Now.bArmorCinderDetonateCore
                ? FString::Printf(TEXT("≥%d 灼引爆 %.1f m（%.0f%% 附伤+%.0f%%/层）%.0f 削韧 · 延至 +%.0f s"), Now.ArmorDetonateMinStacks, Now.ArmorDetonateRadiusCM / 100.f, Now.ArmorDetonateWeaponRatio * 100.f, Now.ArmorDetonateMagicPerStack * 100.f, Now.ArmorDetonateToughness, Now.ArmorDetonateMaxExtendSeconds)
                : FString(TEXT("未激活")),
            Now.bArmorCinderDetonateCore });
    }
    else if(SpecSkill == TEXT("iceArmor"))
    {
        const auto Base = Model->IceArmorStats(-1, false), Now = Model->IceArmorStats(-1, true);
        Rows.Add({ TEXT("物防 / 魔防 / 最终减伤"),
            FString::Printf(TEXT("+%.0f · +%.0f · 0%%"), Base.PhysicalDefense, Base.MagicDefense),
            FString::Printf(TEXT("+%.0f · +%.0f · −%.0f%%"), Now.PhysicalDefense, Now.MagicDefense, Now.DamageReduction * 100.f),
            Now.PhysicalDefense > Base.PhysicalDefense + .5f || Now.MagicDefense > Base.MagicDefense + .5f || Now.DamageReduction > 0.f });
        Rows.Add({ TEXT("寒刺反噬（近战反伤 / 远程反寒）"),
            TEXT("近战 +1 寒 · 无反伤"),
            Now.ThornsMagicRatio > 0.f || Now.ThornsRangedChill > 0
                ? FString::Printf(TEXT("%.0f%% 魔攻+%.0f%% 物防 · +%d 寒 %.0f 削韧 · 远程 +%d 寒"), Now.ThornsMagicRatio * 100.f, Now.ThornsDefRatio * 100.f, Now.ThornsExtraMeleeChill, Now.ThornsToughness, Now.ThornsRangedChill)
                : FString(TEXT("近战 +1 寒 · 无反伤")),
            Now.ThornsMagicRatio > 0.f || Now.ThornsRangedChill > 0 });
        Rows.Add({ TEXT("脉冲半径 / 间隔 / 寒冷时长"),
            FString::Printf(TEXT("%.2f m · %.1f s · %.1f s"), Base.Radius / 100.f, Base.PulseSeconds, Base.ChillSeconds),
            FString::Printf(TEXT("%.2f m · %.1f s · %.1f s"), Now.Radius / 100.f, Now.PulseSeconds, Now.ChillSeconds),
            Now.Radius > Base.Radius + .5f || Now.PulseSeconds < Base.PulseSeconds - .05f || Now.ChillSeconds > Base.ChillSeconds + .05f });
        Rows.Add({ TEXT("极寒压制（脉冲冰伤 / 虚弱 / 深寒削韧）"),
            TEXT("无"),
            Now.PulseMagicRatio > 0.f
                ? FString::Printf(TEXT("%.0f+%.0f%% 魔攻 · 虚弱 · ≥%d 寒额外 +%d 寒 %.0f 削韧"), Now.PulseBaseDamage, Now.PulseMagicRatio * 100.f, Now.DeepChillThreshold, Now.DeepExtraChill, Now.DeepChillToughness)
                : FString(TEXT("无")),
            Now.PulseMagicRatio > 0.f });
        Rows.Add({ TEXT("持续 / 冷却 / 蓝耗"),
            FString::Printf(TEXT("%.0f s · %.1f s · %.0f MP"), Base.Duration, Base.Cooldown, Base.ManaCost),
            FString::Printf(TEXT("%.0f s · %.1f s · %.0f MP"), Now.Duration, Now.Cooldown, Now.ManaCost),
            Now.Duration > Base.Duration + .05f || Now.Cooldown < Base.Cooldown - .05f || Now.ManaCost < Base.ManaCost - .5f });
        Rows.Add({ TEXT("冰心回涌（续航 / 受击冻敌缩冷却）"),
            TEXT("无"),
            Now.ManaRegenPerSecond > 0.f || Now.CooldownRefundPerTrigger > 0.f
                ? FString::Printf(TEXT("+%s MP/s · +%s HP/s · −%s s（限 %d 次）"), *FString::SanitizeFloat(Now.ManaRegenPerSecond, 0), *FString::SanitizeFloat(Now.HpRegenPerSecond, 0), *FString::SanitizeFloat(Now.CooldownRefundPerTrigger, 0), Now.MaxCooldownRefundTriggers)
                : FString(TEXT("无")),
            Now.ManaRegenPerSecond > 0.f || Now.CooldownRefundPerTrigger > 0.f });
        Rows.Add({ TEXT("核心 · 碎甲寒爆"),
            TEXT("未激活"),
            Now.bShatterAegisCore
                ? FString::Printf(TEXT("%.0f 寒冰护盾 · %.1f m 寒爆（%.0f%% 魔攻+%.0f%% 物防）+%d 寒 / %.1f s 冻"), Now.FrostShieldMax, Now.NovaRadiusCM / 100.f, Now.NovaMagicRatio * 100.f, Now.NovaDefRatio * 100.f, Now.NovaChillStacks, Now.NovaFreezeSeconds)
                : FString(TEXT("未激活")),
            Now.bShatterAegisCore });
    }
    else if(SpecSkill == TEXT("lightningHaste"))
    {
        const auto Base = Model->LightningHasteStats(-1, false), Now = Model->LightningHasteStats(-1, true);
        Rows.Add({ TEXT("移动速度 / 动作速度"),
            FString::Printf(TEXT("+%.1f%% · +%.1f%%"), Base.MoveBonus * 100.f, Base.ActionBonus * 100.f),
            FString::Printf(TEXT("+%.1f%% · +%.1f%%"), Now.MoveBonus * 100.f, Now.ActionBonus * 100.f),
            Now.MoveBonus > Base.MoveBonus + .001f || Now.ActionBonus > Base.ActionBonus + .001f });
        Rows.Add({ TEXT("雷闪轻身（闪避距 / 耗体 / 回体）"),
            TEXT("+0 m · 100% · +0%"),
            Now.DodgeDistanceBonusCM > 0.f || Now.StaminaCostMultiplier < .999f
                ? FString::Printf(TEXT("+%.2f m · −%.0f%% 耗体 · +%.0f%% 回体"), Now.DodgeDistanceBonusCM / 100.f, (1.f - Now.StaminaCostMultiplier) * 100.f, (Now.StaminaRegenMultiplier - 1.f) * 100.f)
                : FString(TEXT("+0 m · 100% · +0%")),
            Now.DodgeDistanceBonusCM > 0.f || Now.StaminaCostMultiplier < .999f });
        Rows.Add({ TEXT("静电充盈（暴击率 / 暴击伤害）"),
            TEXT("+0% · +0%"),
            FString::Printf(TEXT("+%.0f%% · +%.0f%%"), Now.CritChanceBonus, Now.CritDamageBonus * 100.f),
            Now.CritChanceBonus > .01f || Now.CritDamageBonus > .001f });
        Rows.Add({ TEXT("奔雷连势（击杀叠层 / 续航）"),
            TEXT("无"),
            Now.MomentumMaxStacks > 0
                ? FString::Printf(TEXT("限 %d 层（+%.1f%% 动/+%.0f%% 移）· +%.0f 体/+%.0f 蓝"), Now.MomentumMaxStacks, Now.MomentumActionPerStack * 100.f, Now.MomentumMovePerStack * 100.f, Now.MomentumKillStamina, Now.MomentumKillMana)
                : FString(TEXT("无")),
            Now.MomentumMaxStacks > 0 });
        Rows.Add({ TEXT("持续 / 冷却 / 蓝耗"),
            FString::Printf(TEXT("%.1f s · %.1f s · %.0f MP"), Base.Duration, Base.Cooldown, Base.ManaCost),
            FString::Printf(TEXT("%.1f s · %.1f s · %.0f MP"), Now.Duration, Now.Cooldown, Now.ManaCost),
            Now.Duration > Base.Duration + .05f || Now.Cooldown < Base.Cooldown - .05f || Now.ManaCost < Base.ManaCost - .5f });
        Rows.Add({ TEXT("电弧护体（减伤 / 闪避回涌）"),
            TEXT("无"),
            Now.DamageReduction > 0.f || Now.MaxDodgeRefundTriggers > 0
                ? FString::Printf(TEXT("−%.0f%% 伤 · 躲攻 −%s s / +%.0f 体（限 %d 次）"), Now.DamageReduction * 100.f, *FString::SanitizeFloat(Now.DodgeCooldownRefund, 0), Now.DodgeStaminaRefund, Now.MaxDodgeRefundTriggers)
                : FString(TEXT("无")),
            Now.DamageReduction > 0.f || Now.MaxDodgeRefundTriggers > 0 });
        Rows.Add({ TEXT("核心 · 瞬雷残影"),
            TEXT("未激活"),
            Now.bBlinkArcCore
                ? FString::Printf(TEXT("闪避 %.1f m 闪弧（%.0f+%.0f%% 魔攻）%.1f s 晕 · 杀延 +%.1f s（限 +%.0f s）+%.1f m 追弧"), Now.DodgeArcRadiusCM / 100.f, Now.DodgeArcBaseDamage, Now.DodgeArcMagicRatio * 100.f, Now.DodgeArcStunSeconds, Now.KillExtendSeconds, Now.KillMaxExtendSeconds, Now.KillArcRangeCM / 100.f)
                : FString(TEXT("未激活")),
            Now.bBlinkArcCore });
    }
    auto Table = SNew(SVerticalBox);
    auto Line = [&](const FString& A, const FString& B, const FString& C, const FLinearColor& CColor, bool bHead)
    {
        const FSlateFontInfo Head = TextFont(12 * .75f, true), Value = NumberFont(14 * .75f);
        Table->AddSlot().AutoHeight()[SNew(SBorder).BorderImage(&TreeStyle.RowBrush).Padding(FMargin(12, 7))[SNew(SHorizontalBox)
            + SHorizontalBox::Slot().FillWidth(1.4f)[SNew(STextBlock).Text(FText::FromString(A)).Font(bHead ? Head : TextFont(14 * .75f)).ColorAndOpacity(bHead ? HUDGold : TextSecondary)]
            + SHorizontalBox::Slot().FillWidth(1)[SNew(STextBlock).Text(FText::FromString(B)).Font(bHead ? Head : Value).ColorAndOpacity(bHead ? HUDGold : TextTertiary)]
            + SHorizontalBox::Slot().FillWidth(1)[SNew(STextBlock).Text(FText::FromString(C)).Font(bHead ? Head : Value).ColorAndOpacity(bHead ? HUDGold : CColor)]]];
    };
    Line(TEXT("属性"), TEXT("基础"), TEXT("专精后"), HUDGold, true);
    for(const auto& R : Rows) Line(R.Name, R.Base, R.Now, R.bGain ? Success : TextTertiary, false);
    return SNew(SBox).MaxDesiredWidth(760)[Section(TEXT("当前效果"), FString(), Table)];
}

