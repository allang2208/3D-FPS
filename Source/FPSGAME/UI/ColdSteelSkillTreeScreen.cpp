#include "ColdSteelSkillTreeScreen.h"
#include "ColdSteelDataIconCache.h"
#include "ColdSteelSkillPage.h"
#include "ColdSteelQuickDrag.h"
#include "ColdSteelQuickBarTypes.h"
#include "ColdSteelMagicQuickCast.h"
#include "ColdSteelMagicWheel.h"
#include "ColdSteelQuickSlot.h"
#include "ColdSteelProgressNotification.h"
#include "ColdSteelHUDWidget.h"
#include "ColdSteelStatusModel.h"
#include "ColdSteelScrollBar.h"
#include "ColdSteelUIStyle.h"
#include "ColdSteelUIAudio.h"
#include "../Skills/ColdSteelSkillTree.h"
#include "Engine/GameInstance.h"
#include "Engine/Texture2D.h"
#include "Framework/Application/SlateApplication.h"
#include "ImageUtils.h"
#include "Misc/Paths.h"
#include "Widgets/Input/SButton.h"
#include "Widgets/Images/SImage.h"
#include "Widgets/Input/SEditableTextBox.h"
#include "Widgets/Layout/SBackgroundBlur.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/Layout/SDPIScaler.h"
#include "Widgets/Layout/SScrollBox.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/SOverlay.h"
#include "Widgets/Text/STextBlock.h"


TSharedRef<SWidget> UColdSteelSkillTreeScreen::RebuildWidget()
{ using namespace ColdSteelUI;
    Model = GetGameInstance() ? GetGameInstance()->GetSubsystem<UColdSteelStatusModel>() : nullptr;
    SetIsFocusable(true);
    TreeStyle.Initialize();
    SlotBrush = RoundedBrush(Content, 7, Border, 1);
    KeyChip = RoundedBrush(Gray(200, 9), 5, Gray(222, 26), 1);
    KeyChipEmpty = RoundedBrush(FLinearColor::Transparent, 5, Gray(222, 18), 1);
    KeyChipOn = RoundedBrush(FLinearColor(HUDGold.R, HUDGold.G, HUDGold.B, .18f), 5, HUDGoldLight, 1.2f);
    GoldDot = RoundedBrush(HUDGoldLight, 3, FLinearColor::Transparent, 0);
    SpecGlowBrush = RoundedBrush(FLinearColor::White, ButtonRadius + 3.f, FLinearColor::Transparent, 0);
    SpecFrameBrush = RoundedBrush(FLinearColor::White, ButtonRadius + 1.f, FLinearColor::Transparent, 0);
    SpecFillBrush = RoundedBrush(FLinearColor::White, ButtonRadius, FLinearColor::Transparent, 0);
    SpecBadgeBrush = RoundedBrush(FLinearColor::White, 5.f, FLinearColor::Transparent, 0);
    SAssignNew(TreeCanvas, SColdSteelSkillTreeCanvas).OnCardClicked_Lambda([this](FName Id) { Select(Id); });
    SAssignNew(SpecCanvas, SColdSteelSkillTreeCanvas).bFitWidth(false).bPannable(false).OnCardClicked_Lambda([this](FName Id) { SelectSpecNode(Id); });
    SpecCanvas->SetCanTick(false);
    Relayout(false);
    if(!Notices) Notices = CreateWidget<UColdSteelProgressNotification>(GetOwningPlayer());
    if(StripSlots.IsEmpty() && HUD.IsValid())
        for(int32 I = ColdSteelQuickBar::ItemOffset; I < ColdSteelQuickBar::Count; ++I)   // number keys 1-0 only
        { auto* QuickSlot = CreateWidget<UColdSteelQuickSlot>(GetOwningPlayer()); QuickSlot->Configure(HUD.Get(), I); StripSlots.Add(QuickSlot); }
    if(!DetailPage)
    {
        DetailPage = CreateWidget<UColdSteelSkillPage>(GetOwningPlayer());
        if(DetailPage)
        {
            DetailPage->SetEmbeddedMode();
            if(HUD.IsValid()) DetailPage->SetHUD(HUD.Get());
        }
    }
    WheelPanel.Reset();
    auto Main = SNew(SVerticalBox)
        + SVerticalBox::Slot().FillHeight(1)[SNew(SOverlay)
            + SOverlay::Slot()[SAssignNew(TreePage, SBox)[SNew(SVerticalBox)
                + SVerticalBox::Slot().AutoHeight()[BuildLegend()]
                + SVerticalBox::Slot().FillHeight(1)[TreeCanvas.ToSharedRef()]]]
            + SOverlay::Slot()[SAssignNew(SpecPage, SBox).Visibility(EVisibility::Collapsed)[BuildSpecPage()]]]
        + SVerticalBox::Slot().AutoHeight()[BuildQuickStrip()];
    SAssignNew(DetailHost, SBox);
    // Notices already convert their own pixel scale and remain outside the common frame.
    return SNew(SOverlay)
        + SOverlay::Slot()[ColdSteelTreePanel::Frame(this, TreeStyle, BuildHeader(), Main, DetailHost.ToSharedRef())]
        + SOverlay::Slot()[Notices ? Notices->TakeWidget() : SNullWidget::NullWidget];
}

void UColdSteelSkillTreeScreen::NativeConstruct()
{ using namespace ColdSteelUI;
    Super::NativeConstruct();
    if(!bScreenOpen) SetScreenOpen(true);
}
void UColdSteelSkillTreeScreen::NativeDestruct()
{ using namespace ColdSteelUI;
    if(Model && ChangedHandle.IsValid()) { Model->OnChanged.Remove(ChangedHandle); ChangedHandle.Reset(); }
    bScreenOpen = false;
    Super::NativeDestruct();
}
void UColdSteelSkillTreeScreen::NativeTick(const FGeometry& Geometry, float Delta)
{ using namespace ColdSteelUI;
    Super::NativeTick(Geometry, Delta);
    if(!bScreenOpen) return;
    SpecPulseTime += Delta;
    // Text wrap widths and the embedded skill page are built for one column width; rebuild after a resize.
    if(DetailHost && !bWheelOpen && !FMath::IsNearlyEqual(DetailWidth(), BuiltDetailWidth, .5f)) ShowDetail();
}
void UColdSteelSkillTreeScreen::ReleaseSlateResources(bool bReleaseChildren)
{ using namespace ColdSteelUI;
    Super::ReleaseSlateResources(bReleaseChildren);
    TreeCanvas.Reset(); SpecCanvas.Reset(); TreePage.Reset(); SpecPage.Reset(); DetailHost.Reset(); SpecPreview.Reset(); WheelPanel.Reset();
    if(bReleaseChildren && Notices) static_cast<UVisual*>(Notices.Get())->ReleaseSlateResources(true);
    if(bReleaseChildren && DetailPage) static_cast<UVisual*>(DetailPage.Get())->ReleaseSlateResources(true);
}
bool UColdSteelSkillTreeScreen::HandleEscapeKey()
{ using namespace ColdSteelUI;
    if(bWheelOpen) { ToggleWheel(false); return true; }
    if(bSpec) { CloseSpec(); return true; }
    Close();
    return true;
}
FReply UColdSteelSkillTreeScreen::NativeOnPreviewKeyDown(const FGeometry& Geometry, const FKeyEvent& Event)
{ using namespace ColdSteelUI;
    const FKey Key = Event.GetKey();
    if(Key == EKeys::Escape)
    {
        if(!Event.IsRepeat()) HandleEscapeKey();
        return FReply::Handled();
    }
    if(Key == EKeys::T)
    {
        if(FSlateApplication::IsInitialized())
        {
            if(const TSharedPtr<SWidget> Focused = FSlateApplication::Get().GetKeyboardFocusedWidget())
            {
                const FString FocusedType = Focused->GetTypeAsString();
                if(FocusedType == TEXT("SEditableText") || FocusedType == TEXT("SEditableTextBox"))
                    return Super::NativeOnPreviewKeyDown(Geometry, Event);
            }
        }
        if(!Event.IsRepeat()) Close();
        return FReply::Handled();
    }
    return Super::NativeOnPreviewKeyDown(Geometry, Event);
}
FReply UColdSteelSkillTreeScreen::NativeOnKeyDown(const FGeometry& Geometry, const FKeyEvent& Event)
{ using namespace ColdSteelUI;
    const FKey Key = Event.GetKey();
    if(Key == EKeys::Escape) { if(!Event.IsRepeat()) HandleEscapeKey(); return FReply::Handled(); }
    if(Key == EKeys::T) { if(!Event.IsRepeat()) Close(); return FReply::Handled(); }
    return Super::NativeOnKeyDown(Geometry, Event);
}
void UColdSteelSkillTreeScreen::SetHUD(UColdSteelHUDWidget* Owner) { using namespace ColdSteelUI; HUD = Owner; }
void UColdSteelSkillTreeScreen::SetInitialSelection(FName Skill)
{
    if(!Skill.IsNone() && ColdSteelSkillTree::InTree(Skill)) Selected = Skill;
}
void UColdSteelSkillTreeScreen::SetScreenOpen(bool bOpen, FName InitialSkill)
{
    if(!bOpen)
    {
        bScreenOpen = false;
        PendingDrag = NAME_None;
        ActionError.Reset();
        if(Model && ChangedHandle.IsValid()) { Model->OnChanged.Remove(ChangedHandle); ChangedHandle.Reset(); }
        if(bWheelOpen)
        {
            bWheelOpen = false;
            LastDetailSignature = 0;
        }
        if(WheelConfig) WheelConfig->SetActiveListening(false);
        if(bSpec)
        {
            bSpec = false;
            if(TreePage) TreePage->SetVisibility(EVisibility::Visible);
            if(SpecPage) SpecPage->SetVisibility(EVisibility::Collapsed);
            LastDetailSignature = 0;
        }
        if(TreeCanvas) TreeCanvas->SetCanTick(false);
        if(SpecCanvas) SpecCanvas->SetCanTick(false);
        if(Notices) Notices->SetVisibility(ESlateVisibility::Collapsed);
        SetVisibility(ESlateVisibility::Collapsed);
        return;
    }

    bScreenOpen = true;
    SetVisibility(ESlateVisibility::Visible);
    if(Notices) Notices->SetVisibility(ESlateVisibility::HitTestInvisible);
    if(Model && !ChangedHandle.IsValid()) ChangedHandle = Model->OnChanged.AddUObject(this, &ThisClass::OnModelChanged);
    if(TreeCanvas) TreeCanvas->SetCanTick(!bSpec);
    if(SpecCanvas) SpecCanvas->SetCanTick(bSpec);

    if(!InitialSkill.IsNone() && ColdSteelSkillTree::InTree(InitialSkill))
    {
        if(Selected != InitialSkill) ActionError.Reset();
        Selected = InitialSkill;
        if(TreeCanvas && !TreeCanvas->GetLayout().Card(InitialSkill)) { Group = NAME_None; Relayout(false); }
        if(TreeCanvas) TreeCanvas->Reveal(InitialSkill);
        RefreshAll(true);
    }
    else
    {
        if(TreeCanvas && !Selected.IsNone()) TreeCanvas->Reveal(Selected);
        RefreshAll(false);
    }
}
void UColdSteelSkillTreeScreen::Close() { using namespace ColdSteelUI; if(auto* Owner = HUD.Get()) Owner->CloseSkillTree(); else RemoveFromParent(); }

void UColdSteelSkillTreeScreen::Select(FName Skill)
{ using namespace ColdSteelUI;
    if(!ColdSteelSkillTree::InTree(Skill)) return;
    if(Selected != Skill) ActionError.Reset();
    Selected = Skill;
    if(TreeCanvas && !TreeCanvas->GetLayout().Card(Skill)) { Group = NAME_None; Relayout(false); }
    if(TreeCanvas) TreeCanvas->Reveal(Skill);
    RefreshAll(true);
}
void UColdSteelSkillTreeScreen::Relayout(bool bRefresh)
{ using namespace ColdSteelUI;
    if(!TreeCanvas) return;
    ColdSteelSkillTreeLayout::FConfig Config;
    TreeCanvas->SetLayout(ColdSteelSkillTreeLayout::Build(TreeRows(), Config));
    LastTreeSignature = 0;
    if(bRefresh) RefreshAll(true);
}
void UColdSteelSkillTreeScreen::OnModelChanged()
{
    if(!bScreenOpen) return;
    RefreshAll(false);
}
void UColdSteelSkillTreeScreen::UpdateHeaderSummary()
{
    int32 CombatLearned = 0, CombatTotal = 0, LifeLearned = 0, LifeTotal = 0, Ready = 0;
    if(Model) for(const auto& N : ColdSteelSkillTree::Get().Nodes)
    {
        const bool bLife = (N.Kind == TEXT("life"));
        if(bLife) { ++LifeTotal; if(Model->IsSkillLearned(N.Id)) ++LifeLearned; else if(Model->CanLearnSkill(N.Id)) ++Ready; }
        else { ++CombatTotal; if(Model->IsSkillLearned(N.Id)) ++CombatLearned; else if(Model->CanLearnSkill(N.Id)) ++Ready; }
    }
    HeaderSummaryText = FText::FromString(Ready > 0
        ? FString::Printf(TEXT("角色等级 %d　·　战斗 %d / %d　·　生活 %d / %d　·　可习得 %d"), Model ? Model->ProfileView().Level : 1, CombatLearned, CombatTotal, LifeLearned, LifeTotal, Ready)
        : FString::Printf(TEXT("角色等级 %d　·　战斗 %d / %d　·　生活 %d / %d"), Model ? Model->ProfileView().Level : 1, CombatLearned, CombatTotal, LifeLearned, LifeTotal));
}
uint64 UColdSteelSkillTreeScreen::ComputeTreeSignature() const
{
    uint64 H = 14695981039346656037ull;
    auto Mix = [&H](uint64 V) { H ^= V; H *= 1099511628211ull; };
    Mix(GetTypeHash(Group));
    Mix(GetTypeHash(Selected));
    Mix(GetTypeHash(Query));
    Mix(bSpec ? 1ull : 0ull);
    Mix(GetTypeHash(SpecSkill));
    Mix(GetTypeHash(SpecNode));
    if(Model)
    {
        const auto& P = Model->ProfileView();
        Mix(uint64(P.Level));
        Mix(uint64(P.LearnedSkills.Num()));
        for(const FName& Id : P.LearnedSkills) Mix(GetTypeHash(Id));
        Mix(uint64(P.Skills.Num()));
        for(const auto& Pair : P.Skills)
        {
            Mix(GetTypeHash(Pair.Key));
            Mix(uint64(Pair.Value.Level));
            Mix(uint64(Pair.Value.Experience));
        }
        Mix(uint64(P.SkillSpecs.Num()));
        for(const auto& SpecPair : P.SkillSpecs)
        {
            Mix(GetTypeHash(SpecPair.Key));
            for(const auto& NodePair : SpecPair.Value.Ranks)
            {
                Mix(GetTypeHash(NodePair.Key));
                Mix(uint64(NodePair.Value));
            }
        }
    }
    return H ? H : 1ull;
}
uint64 UColdSteelSkillTreeScreen::ComputeDetailSignature() const
{
    uint64 H = ComputeTreeSignature();
    auto Mix = [&H](uint64 V) { H ^= V; H *= 1099511628211ull; };
    Mix(uint64(FMath::RoundToInt(DetailWidth())));
    Mix(GetTypeHash(ActionError));
    Mix(bWheelOpen ? 1ull : 0ull);
    if(Model)
    {
        const auto& P = Model->ProfileView();
        Mix(uint64(P.Points));
        Mix(uint64(P.ActiveWeaponSlot));
        Mix(uint64(P.Attributes.Num()));
        for(const auto& Attr : P.Attributes)
        {
            Mix(GetTypeHash(Attr.Key));
            Mix(uint64(Attr.Value));
        }
        Mix(uint64(FMath::RoundToInt(Model->Derived(TEXT("atk")) * 10.f)));
        Mix(uint64(FMath::RoundToInt(Model->Derived(TEXT("matk")) * 10.f)));
        Mix(uint64(FMath::RoundToInt(Model->Derived(TEXT("crit")) * 100.f)));
        Mix(uint64(FMath::RoundToInt(Model->Derived(TEXT("cdr")) * 100.f)));
    }
    return H ? H : 1ull;
}
void UColdSteelSkillTreeScreen::RefreshAll(bool bForce)
{ using namespace ColdSteelUI;
    const uint64 TreeSig = ComputeTreeSignature();
    const uint64 DetailSig = ComputeDetailSignature();
    const bool bTreeDirty = bForce || TreeSig != LastTreeSignature;
    const bool bDetailDirty = bForce || DetailSig != LastDetailSignature;

    if(bTreeDirty)
    {
        LastTreeSignature = TreeSig;
        UpdateHeaderSummary();
        if(TreeCanvas) TreeCanvas->SetSource(TreeSource());
        if(SpecCanvas && bSpec) SpecCanvas->SetSource(SpecSource());
        if(SpecPreview && bSpec) SpecPreview->SetContent(BuildSpecPreview());
    }
    // The wheel panel is built once; its UMG wheel repaints itself from the model.
    if(DetailHost && !bWheelOpen && bDetailDirty)
    {
        LastDetailSignature = DetailSig;
        ShowDetail();
    }
    for(const auto& QuickSlot : StripSlots) if(QuickSlot) QuickSlot->Refresh();
}
void UColdSteelSkillTreeScreen::OpenSpec(FName Skill)
{ using namespace ColdSteelUI;
    const auto* Spec = ColdSteelSkillTree::FindSpec(Skill);
    if(!Spec || Spec->Nodes.IsEmpty() || !SpecCanvas) return;
    bSpec = true; bWheelOpen = false; SpecSkill = Skill; SpecNode = Spec->Nodes[0].Id; ActionError.Reset();
    ColdSteelSkillTreeLayout::FConfig Config; Config.W = 196; Config.Gap = 112; Config.OX = 132; Config.OY = 56; Config.Columns = Spec->Columns.Num();
    const auto Layout = ColdSteelSkillTreeLayout::Build(SpecRows(Skill), Config);
    SpecCanvas->SetLayout(Layout);
    if(TreePage) TreePage->SetVisibility(EVisibility::Collapsed);
    if(SpecPage) SpecPage->SetVisibility(EVisibility::Visible);
    if(TreeCanvas) TreeCanvas->SetCanTick(false);
    if(SpecCanvas) SpecCanvas->SetCanTick(bScreenOpen);
    RefreshAll(true);
}
void UColdSteelSkillTreeScreen::CloseSpec()
{ using namespace ColdSteelUI;
    bSpec = false; ActionError.Reset();
    if(TreePage) TreePage->SetVisibility(EVisibility::Visible);
    if(SpecPage) SpecPage->SetVisibility(EVisibility::Collapsed);
    if(TreeCanvas) TreeCanvas->SetCanTick(bScreenOpen);
    if(SpecCanvas) SpecCanvas->SetCanTick(false);
    RefreshAll(true);
}
void UColdSteelSkillTreeScreen::SelectSpecNode(FName Node) { using namespace ColdSteelUI; if(SpecNode != Node) ActionError.Reset(); SpecNode = Node; RefreshAll(true); }

const FSlateBrush* UColdSteelSkillTreeScreen::Icon(const FString& Path)
{ using namespace ColdSteelUI;
    if(Path.IsEmpty()) return nullptr;
    if(auto* Cache = GetGameInstance() ? GetGameInstance()->GetSubsystem<UColdSteelDataIconCache>() : nullptr)
        return Cache->GetBrush(Path, FVector2D(64.0, 64.0));
    return nullptr;
}

TSharedRef<SWidget> UColdSteelSkillTreeScreen::BuildHeader()
{ using namespace ColdSteelUI;
    const TArray<ColdSteelTreePanel::FTab> Items = {{NAME_None, TEXT("全部")}, {TEXT("magic"), TEXT("魔法")},
        {TEXT("ranged"), TEXT("远程")}, {TEXT("melee"), TEXT("近战")}, {TEXT("general"), TEXT("通用")},
        {TEXT("life"), TEXT("生活")}};
    auto TabRow = ColdSteelTreePanel::Tabs(TreeStyle, Items,
        TAttribute<FName>::CreateLambda([this] { return Group; }), TAttribute<bool>::CreateLambda([this] { return !bSpec; }),
        [this](FName G) { Group = G; if(bSpec) CloseSpec(); Relayout(); });
    ColdSteelTreePanel::FHeader Header;
    Header.Title = TEXT("技能"); Header.SearchHint = TEXT("搜索技能"); Header.CloseKey = TEXT("Esc / T");
    Header.Breadcrumb = TAttribute<FText>::CreateLambda([this] { return FText::FromString(bSpec ? TEXT("技能树  /  ") + SkillName(SpecSkill) + TEXT("专精") : TEXT("技能树")); });
    Header.Summary = TAttribute<FText>::CreateLambda([this] { return HeaderSummaryText; });
    Header.OnSearch = [this](const FText& T) { Query = T.ToString().TrimStartAndEnd(); RefreshAll(true); };
    Header.OnClose = [this] { Close(); };
    auto Wheel = SNew(SButton).ButtonStyle(&TreeStyle.Muted).ContentPadding(FMargin(12, 0)).OnClicked_Lambda([this] { ToggleWheel(!bWheelOpen); return FReply::Handled(); })
        [SNew(SBox).HeightOverride(ActionHeight).VAlign(VAlign_Center)[SNew(STextBlock).Text(FText::FromString(TEXT("魔法轮盘")))
            .Font_Lambda([this] { return TextFont(14 * .75f, bWheelOpen); }).ColorAndOpacity_Lambda([this] { return FSlateColor(bWheelOpen ? HUDGoldLight : TextPrimary); })]];
    return ColdSteelTreePanel::Header(TreeStyle, Header, TabRow, Wheel);
}

TSharedRef<SWidget> UColdSteelSkillTreeScreen::BuildLegend()
{
    return ColdSteelTreePanel::Legend(TreeStyle, TreeCanvas, TEXT("技能"));
}

TSharedRef<SWidget> UColdSteelSkillTreeScreen::BuildSpecPage()
{ using namespace ColdSteelUI;
    auto Points = [this]
    {
        if(!Model || SpecSkill.IsNone()) return FText::GetEmpty();
        const auto& P = Model->ProfileView();
        return FText::FromString(FString::Printf(TEXT("可用专精点 %d　·　已投入 %d / 获得 %d"), Model->SpecPointsFree(SpecSkill),
            ColdSteelSkillTree::SpecPointsSpent(P, SpecSkill), ColdSteelSkillTree::SpecPointsEarned(P, SpecSkill)));
    };
    return ColdSteelUI::ApplyGoldScroll(SNew(SScrollBox)
    + SScrollBox::Slot()
    [
        SNew(SVerticalBox)
        + SVerticalBox::Slot().AutoHeight()
        [
            SNew(SBorder).BorderImage(FCoreStyle::Get().GetBrush("WhiteBrush")).BorderBackgroundColor(Gray(18, 184)).Padding(FMargin(18, 10))
            [
                SNew(SHorizontalBox)
                + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, 18, 0)
                    [SNew(SButton).ButtonStyle(&TreeStyle.Muted).ContentPadding(FMargin(12, 0)).OnClicked_Lambda([this] { CloseSpec(); return FReply::Handled(); })
                        [SNew(SBox).HeightOverride(ActionHeight).VAlign(VAlign_Center)[Label(TEXT("返回技能树"), 14, TextPrimary)]]]
                + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, 12, 0)
                    [SNew(SBox).WidthOverride(44).HeightOverride(44)[SNew(SImage).Image_Lambda([this] { return Icon(Model ? Model->DevelopmentSkillDefinition(SpecSkill).Icon : FString()); })]]
                + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
                    [SNew(SVerticalBox)
                        + SVerticalBox::Slot().AutoHeight()[SNew(STextBlock).Text_Lambda([this] { return FText::FromString(SkillName(SpecSkill) + TEXT(" · 专精")); }).Font(TextFont(18 * .75f, true)).ColorAndOpacity(TextPrimary)]
                        + SVerticalBox::Slot().AutoHeight()[SNew(STextBlock).Font(TextFont(12 * .75f)).ColorAndOpacity(TextTertiary).Text_Lambda([this]
                        {
                            const auto* Spec = ColdSteelSkillTree::FindSpec(SpecSkill);
                            return FText::FromString(FString::Printf(TEXT("%s Lv %d · 每级获得 1 点，点满全部需要 %d 点 · 重置：F6 开发面板 · 基本调参"),
                                *SkillName(SpecSkill), Model ? ColdSteelSkillTree::SkillLevel(Model->ProfileView(), SpecSkill) : 0, Spec ? Spec->TotalCost() : 0));
                        })]]
                + SHorizontalBox::Slot().FillWidth(1)
                + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)[SNew(STextBlock).Text_Lambda(Points).Font(TextFont(14 * .75f, true)).ColorAndOpacity(HUDGoldLight)]
            ]
        ]
        + SVerticalBox::Slot().AutoHeight().Padding(0, 8)[SpecCanvas.ToSharedRef()]
        + SVerticalBox::Slot().AutoHeight().Padding(FMargin(18, 0, 18, 20))[SAssignNew(SpecPreview, SBox)]
    ], FVector2D(5.5f, 5.5f), FMargin(4, 0, 0, 0), true);
}

// ---- quickbar strip + staff magic wheel (2026-11-16, user picked layout A without a detail tab) ----
TSharedRef<SWidget> UColdSteelSkillTreeScreen::BuildQuickStrip()
{ using namespace ColdSteelUI;
    const FSlateBrush* White = FCoreStyle::Get().GetBrush("WhiteBrush");
    auto Row = SNew(SHorizontalBox);
    Row->AddSlot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, 14, 0)[Label(TEXT("快捷栏"), 12, HUDGold, true)];
    for(int32 I = 0; I < StripSlots.Num(); ++I)
    {
        // UColdSteelQuickSlot sizes itself in UMG units (px / PixelScale); undo this screen's raw-pixel scaler.
        Row->AddSlot().AutoWidth().Padding(3, 0)
        [
            SNew(SBorder).BorderImage(&SlotBrush).Padding(0)
            [SNew(SBox).WidthOverride(52).HeightOverride(52)
                [SNew(SDPIScaler).DPIScale_Lambda([this] { return FMath::Max(.1f, PixelScale(this)); })[StripSlots[I]->TakeWidget()]]]
        ];
    }
    Row->AddSlot().AutoWidth().VAlign(VAlign_Center).Padding(16, 0, 0, 0)[Label(TEXT("拖入卡片绑定 · 格间拖动交换 · 拖出或右键清除"), 12, TextTertiary)];
    return SNew(SVerticalBox)
        + SVerticalBox::Slot().AutoHeight()[SNew(SBox).HeightOverride(1)[SNew(SBorder).BorderImage(White).BorderBackgroundColor(Border)]]
        + SVerticalBox::Slot().AutoHeight()[SNew(SBorder).BorderImage(White).BorderBackgroundColor(Gray(18, 235)).Padding(FMargin(16, 8)).HAlign(HAlign_Center)[Row]];
}

TSharedRef<SWidget> UColdSteelSkillTreeScreen::BuildWheelPanel()
{ using namespace ColdSteelUI;
    const FSlateBrush* White = FCoreStyle::Get().GetBrush("WhiteBrush");
    auto Used = [this]
    {
        int32 N = 0; if(Model) for(FName Skill : Model->MagicBindings()) N += Skill.IsNone() ? 0 : 1;
        return FText::FromString(FString::Printf(TEXT("法杖专用 · 已登记 %d / %d"), N, ColdSteelMagicQuickCast::Count));
    };
    auto Help = [this](const TCHAR* Key, const TCHAR* Text)
    {
        return SNew(SHorizontalBox)
            + SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 10, 0)[SNew(SBox).WidthOverride(52)[Label(Key, 12, HUDGold, true)]]
            + SHorizontalBox::Slot().FillWidth(1)[Label(Text, 12, TextSecondary, false, true)];
    };
    return SNew(SVerticalBox)
        + SVerticalBox::Slot().AutoHeight().Padding(FMargin(28, 22, 28, 8))
        [
            SNew(SHorizontalBox)
            + SHorizontalBox::Slot().FillWidth(1)[SNew(SVerticalBox)
                + SVerticalBox::Slot().AutoHeight()[Label(TEXT("魔法轮盘"), 20, TextPrimary, true)]
                + SVerticalBox::Slot().AutoHeight().Padding(0, 2, 0, 0)[SNew(STextBlock).Text_Lambda(Used).Font(TextFont(12 * .75f)).ColorAndOpacity(HUDGold)]]
            + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
                [SNew(SButton).ButtonStyle(&TreeStyle.Muted).ContentPadding(FMargin(12, 0)).OnClicked_Lambda([this] { ToggleWheel(false); return FReply::Handled(); })
                    [SNew(SBox).HeightOverride(32).VAlign(VAlign_Center)[Label(TEXT("收起"), 14, TextPrimary)]]]
        ]
        // The configuration wheel paints its own sectors, centre and footer hints (ColdSteelMagicWheel.cpp).
        + SVerticalBox::Slot().FillHeight(1).Padding(FMargin(10, 0)).VAlign(VAlign_Top)
            [SNew(SBox).HeightOverride_Lambda([this] { return FOptionalSize(FMath::Clamp(DetailWidth() - 140, 460.f, 620.f)); })[SNew(SDPIScaler).DPIScale_Lambda([this] { return FMath::Max(.1f, PixelScale(this)); })
                [WheelConfig ? WheelConfig->TakeWidget() : SNullWidget::NullWidget]]]
        + SVerticalBox::Slot().AutoHeight().Padding(FMargin(28, 0))[SNew(SBox).HeightOverride(1)[SNew(SBorder).BorderImage(White).BorderBackgroundColor(Border)]]
        + SVerticalBox::Slot().AutoHeight().Padding(FMargin(28, 14, 28, 0))[Help(TEXT("登记"), TEXT("把已习得的魔法卡片拖进扇区，同一魔法再拖会移位或交换"))]
        + SVerticalBox::Slot().AutoHeight().Padding(FMargin(28, 10, 28, 0))[Help(TEXT("战斗中"), TEXT("装备法杖，长按 R 打开轮盘，松开选择；左键施放当前魔法"))]
        + SVerticalBox::Slot().AutoHeight().Padding(FMargin(28, 12, 28, 22))
            [Label(TEXT("轮盘只放魔法；武技、被动和物品请用快捷栏。两者互不影响，同一魔法可以同时在两处。"), 12, TextTertiary, false, true)];
}

// Detach first: the embedded skill page widget must leave its old container before it is placed again.
void UColdSteelSkillTreeScreen::ShowDetail()
{ using namespace ColdSteelUI;
    if(!DetailHost) return;
    BuiltDetailWidth = DetailWidth();
    DetailHost->SetContent(SNullWidget::NullWidget);
    DetailHost->SetContent(bSpec ? BuildSpecDetail() : BuildSkillDetail());
}

void UColdSteelSkillTreeScreen::ToggleWheel(bool bOpen)
{ using namespace ColdSteelUI;
    if(bOpen && bSpec) CloseSpec();
    bWheelOpen = bOpen;
    if(!DetailHost) return;
    if(bOpen)
    {
        if(!WheelConfig && HUD.IsValid())
        {
            WheelConfig = CreateWidget<UColdSteelMagicWheel>(GetOwningPlayer());
            if(WheelConfig) WheelConfig->Configure(HUD.Get());
        }
        if(WheelConfig) WheelConfig->SetActiveListening(true);
        if(!WheelPanel) WheelPanel = BuildWheelPanel();
        DetailHost->SetContent(WheelPanel.ToSharedRef());
    }
    else
    {
        if(WheelConfig) WheelConfig->SetActiveListening(false);
        LastDetailSignature = 0;
        ShowDetail();
    }
}

// Learned active cards drag to the quickbar strip or the wheel through the HUD's quick drag (same
// operation, visual and drop rules as the old skill page). Other cards and empty canvas keep panning.
FReply UColdSteelSkillTreeScreen::NativeOnPreviewMouseButtonDown(const FGeometry& Geometry, const FPointerEvent& Event)
{ using namespace ColdSteelUI;
    PendingDrag = NAME_None;
    const FVector2D At = Event.GetScreenSpacePosition();
    if(Event.GetEffectingButton() == EKeys::RightMouseButton && Model)
        for(int32 I = 0; I < StripSlots.Num(); ++I)
            if(StripSlots[I] && StripSlots[I]->GetCachedGeometry().IsUnderLocation(At))
            { const int32 Index = ColdSteelQuickBar::ItemOffset + I; if(!Model->QuickBinding(Index).IsEmpty()) { ColdSteelUIAudio::Play(this, ColdSteelUIAudio::ECue::Button); Model->ClearQuickBinding(Index); } return FReply::Handled(); }
    if(Event.GetEffectingButton() == EKeys::LeftMouseButton && !bSpec && Model && TreeCanvas && TreeCanvas->GetTickSpaceGeometry().IsUnderLocation(At))
    {
        const FName Id = TreeCanvas->CardAtScreen(At);
        if(!Id.IsNone() && Model->CanBindQuickSkill(Id))
        { ColdSteelUIAudio::Play(this, ColdSteelUIAudio::ECue::Slot); PendingDrag = Id; return FReply::Handled().CaptureMouse(TakeWidget()).DetectDrag(TakeWidget(), EKeys::LeftMouseButton); }
    }
    return Super::NativeOnPreviewMouseButtonDown(Geometry, Event);
}
FReply UColdSteelSkillTreeScreen::NativeOnMouseButtonUp(const FGeometry& Geometry, const FPointerEvent& Event)
{ using namespace ColdSteelUI;
    if(!PendingDrag.IsNone() && Event.GetEffectingButton() == EKeys::LeftMouseButton)
    { const FName Id = PendingDrag; PendingDrag = NAME_None; Select(Id); return FReply::Handled().ReleaseMouseCapture(); }
    return Super::NativeOnMouseButtonUp(Geometry, Event);
}
// Same rule as the HUD hotbar (ColdSteelHotbarDrag.cpp NativeOnDrop): a quick-drag released outside every
// slot clears its source slot (card drags have no source and just end); over the open wheel panel it cancels.
bool UColdSteelSkillTreeScreen::NativeOnDrop(const FGeometry& Geometry, const FDragDropEvent& Event, UDragDropOperation* Operation)
{ using namespace ColdSteelUI;
    auto* Quick = Cast<UColdSteelQuickDrag>(Operation);
    if(!Quick || !HUD.IsValid()) return Super::NativeOnDrop(Geometry, Event, Operation);
    if(bWheelOpen && DetailHost && DetailHost->GetTickSpaceGeometry().IsUnderLocation(Event.GetScreenSpacePosition()))
        return HUD->DropMagicDrag(Quick, INDEX_NONE);
    return HUD->DropQuickDrag(Quick, INDEX_NONE);
}
void UColdSteelSkillTreeScreen::NativeOnDragDetected(const FGeometry& Geometry, const FPointerEvent& Event, UDragDropOperation*& Out)
{ using namespace ColdSteelUI;
    const FName Id = PendingDrag; PendingDrag = NAME_None;
    if(Id.IsNone() || !HUD.IsValid() || !Model) return;
    Out = HUD->StartQuickDrag(Id, INDEX_NONE, Icon(Model->DevelopmentSkillDefinition(Id).Icon), Event.GetScreenSpacePosition());
}
