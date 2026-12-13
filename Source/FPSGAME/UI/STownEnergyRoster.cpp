#include "STownEnergyRoster.h"
#include "STownEnergyRosterStyle.h"
#include "ColdSteelScrollBar.h"
#include "ColdSteelStatusModel.h"
#include "ColdSteelUIAudio.h"
#include "../NPC/ChapelDialogueComponent.h"
#include "../WorldGeneration/ChapelShrine.h"
#include "../WorldGeneration/TownEnergy.h"
#include "Engine/GameInstance.h"
#include "Engine/Texture2D.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "InputCoreTypes.h"
#include "Widgets/Images/SImage.h"
#include "Widgets/Input/SButton.h"
#include "Widgets/Input/SEditableTextBox.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/Layout/SScaleBox.h"
#include "Widgets/Layout/SScrollBox.h"
#include "Widgets/Layout/SSpacer.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/SOverlay.h"
#include "Widgets/Text/STextBlock.h"

void STownEnergyRoster::Construct(const FArguments& Args)
{
    using namespace TownRoster;
    Talk = Args._Conversation;
    OnBack = Args._OnBack;
    const TCHAR* Files[] = {
        TEXT("Fortification.jpg"), TEXT("Ballista.jpg"), TEXT("SmartTurret.jpg"),
        TEXT("LightningSpire.jpg"), TEXT("HotOil.jpg"), TEXT("Searchlight12.jpg"),
        TEXT("Trebuchet.jpg"), TEXT("TownEnergyCrystal.jpg")
    };
    for (int32 I = 0; I < UE_ARRAY_COUNT(Files); ++I)
    {
        auto& Data = Art[I];
        Data.Texture.Reset(ArtCache().Get(I, Files[I]));
        if (!Data.Texture.IsValid()) continue;
        Data.Brush.SetResourceObject(Data.Texture.Get());
        Data.Brush.DrawAs = ESlateBrushDrawType::Image;
        Data.Brush.SetImageSize(FVector2D(Data.Texture->GetSizeX(), Data.Texture->GetSizeY()));
    }

    SAssignNew(Shelf, SScrollBox);
    ColdSteelUI::ApplyGoldScroll(Shelf.ToSharedRef());

    PanelInner = SNew(SVerticalBox)
        + SVerticalBox::Slot().AutoHeight()
        [
            SNew(SBorder).BorderImage(&Paper().HeaderBand).Padding(FMargin(18.f, 10.f, 18.f, 9.f))
            [SAssignNew(HeaderPanel, SBox)]
        ]
        + SVerticalBox::Slot().AutoHeight()[Line()]
        + SVerticalBox::Slot().AutoHeight().Padding(FMargin(16.f, 9.f, 16.f, 9.f))
        [SAssignNew(MetricsPanel, SBox)]
        + SVerticalBox::Slot().FillHeight(1.f).Padding(FMargin(16.f, 0.f, 16.f, 9.f))
        [
            SNew(SHorizontalBox)
            + SHorizontalBox::Slot().FillWidth(1.f)
            [
                SNew(SBorder).BorderImage(&Paper().Card).Padding(FMargin(12.f, 9.f))
                [
                    SNew(SVerticalBox)
                    + SVerticalBox::Slot().AutoHeight()
                    [
                        SNew(SHorizontalBox)
                        + SHorizontalBox::Slot().FillWidth(1.f).VAlign(VAlign_Center)[SAssignNew(Filters, SBox)]
                        + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(8.f, 0.f, 0.f, 0.f)
                        [
                            SNew(SBox).WidthOverride(224.f).HeightOverride(32.f)
                            [
                                SAssignNew(SearchBox, SEditableTextBox).Style(&Paper().Input)
                                .Font(ColdSteelNpcDialogueTheme::Font(13.f))
                                .HintText(FText::FromString(TEXT("搜索名称、编号或坐标")))
                                .OnTextChanged_Lambda([this](const FText& Text)
                                {
                                    Query = Text.ToString().TrimStartAndEnd().ToLower();
                                    Query.ReplaceInline(TEXT("−"), TEXT("-"));
                                    Shelf->ScrollToStart();
                                    ListRows();
                                })
                            ]
                        ]
                    ]
                    + SVerticalBox::Slot().AutoHeight().Padding(0.f, 7.f, 0.f, 0.f)[SAssignNew(ChipsPanel, SBox)]
                    + SVerticalBox::Slot().AutoHeight().Padding(0.f, 7.f, 0.f, 6.f)[Line()]
                    + SVerticalBox::Slot().FillHeight(1.f)[Shelf.ToSharedRef()]
                ]
            ]
            + SHorizontalBox::Slot().AutoWidth().Padding(12.f, 0.f, 0.f, 0.f)
            [SAssignNew(DetailPanel, SBox).WidthOverride(344.f)]
        ]
        + SVerticalBox::Slot().AutoHeight()[Line()]
        + SVerticalBox::Slot().AutoHeight()
        [
            SNew(SBorder).BorderImage(&Paper().FooterBand).Padding(FMargin(18.f, 9.f, 18.f, 9.f))
            [SAssignNew(FooterPanel, SBox)]
        ];

    ChildSlot
    [
        SAssignNew(Backdrop, SBorder).BorderImage(&Paper().Shade).Padding(10.f)
        [
            SNew(SScaleBox).Stretch(EStretch::ScaleToFit).StretchDirection(EStretchDirection::DownOnly)
            .HAlign(HAlign_Center).VAlign(VAlign_Center)
            [
                SAssignNew(Frame, SBox).WidthOverride(Extent.X).HeightOverride(Extent.Y)
                [
                    SNew(SOverlay)
                    + SOverlay::Slot()
                    [
                        SAssignNew(Body, SBox)
                        [SAssignNew(ChromeHost, SBox)]
                    ]
                    + SOverlay::Slot()[SAssignNew(PopupHost, SBox)]
                ]
            ]
        ]
    ];
    EnsureChrome();
    Sync();
}

void STownEnergyRoster::EnsureChrome()
{
    const int8 Want = Grid.bOffline ? 1 : 0;
    if (ChromeOfflineState == Want || !ChromeHost || !PanelInner) return;
    ChromeOfflineState = Want;
    ChromeHost->SetContent(ColdSteelNpcDialogueTheme::MakeCardChrome(
        PanelInner.ToSharedRef(),
        Grid.bOffline ? ColdSteelNpcDialogueTheme::EDialogueAccent::Crimson
                      : ColdSteelNpcDialogueTheme::EDialogueAccent::Gold));
}

void STownEnergyRoster::Tick(const FGeometry& Geometry, double Now, float Delta)
{
    SCompoundWidget::Tick(Geometry, Now, Delta);
    if (Popup == EPopup::Survey)
    {
        if (!SurveyValid())
        {
            EndSurvey();
            Notice = TEXT("当前设施或视角已变化，已返回名册。");
            bWarning = true;
            PaintDraft();
        }
        else
        {
            FIntPoint Viewport;
            SurveyController->GetViewportSize(Viewport.X, Viewport.Y);
            if (Viewport != SurveyViewport) FrameSurvey();
        }
    }
    const FVector2D Size = Geometry.GetLocalSize();
    const FVector2D Next(
        FMath::Clamp(FMath::FloorToDouble(Size.X) - 28., 1100., 1400.),
        FMath::Clamp(FMath::FloorToDouble(Size.Y) - 24., 660., 868.));
    if (Next == Extent) return;
    Extent = Next;
    Frame->SetWidthOverride(Extent.X);
    Frame->SetHeightOverride(Extent.Y);
    const int32 NewCols = Extent.X >= 1320. ? 3 : 2;
    const bool Compact = Extent.Y < 760.;
    if (Cols == NewCols && bShort == Compact) return;
    Cols = NewCols;
    bShort = Compact;
    if (DetailPanel) DetailPanel->SetWidthOverride(bShort ? 316.f : 344.f);
    PaintDraft();
}

TSharedRef<SWidget> STownEnergyRoster::Click(TSharedRef<SWidget> Child, TFunction<void()> Callback,
    bool Enabled, const FButtonStyle* Style)
{
    return SNew(SButton).ButtonStyle(Style ? Style : &TownRoster::Paper().Quiet).IsFocusable(false)
        .ContentPadding(0).IsEnabled(Enabled).HAlign(HAlign_Fill).VAlign(VAlign_Center)
        .OnClicked_Lambda([this, Callback = MoveTemp(Callback)]()
        {
            const auto KeepAlive = SharedThis(this);
            if (auto* Owner = Talk.Get()) ColdSteelUIAudio::Play(Owner, ColdSteelUIAudio::ECue::Button);
            const bool WasSurvey = Popup == EPopup::Survey;
            Callback();
            if (WasSurvey || Popup == EPopup::Survey)
                return FReply::Handled().SetUserFocus(KeepAlive, EFocusCause::SetDirectly);
            return FReply::Handled();
        })[Child];
}

TSharedRef<SWidget> STownEnergyRoster::Button(const FString& TitleText, TFunction<void()> Callback,
    bool Enabled, bool Primary, const FString& Shortcut, bool DangerTone, float Height)
{
    using namespace TownRoster;
    const FButtonStyle* Style = DangerTone ? &Paper().DangerBtn : Primary ? &Paper().Primary : &Paper().Secondary;
    const FLinearColor TextColor = !Enabled ? TextTertiary
        : DangerTone ? FLinearColor::FromSRGBColor(FColor(255, 214, 220, 255))
        : Primary ? HUDGoldLight : TextPrimary;
    auto Row = SNew(SHorizontalBox);
    if (!Shortcut.IsEmpty())
    {
        Row->AddSlot().AutoWidth().VAlign(VAlign_Center).Padding(0.f, 0.f, 7.f, 0.f)[Keycap(Shortcut)];
    }
    Row->AddSlot().AutoWidth().VAlign(VAlign_Center)
        [Label(TitleText, Height <= 28.f ? 12.f : 13.5f, TextColor, true)];
    return Click(
        SNew(SBox).HeightOverride(Height)
            .Padding(Height <= 28.f ? FMargin(9.f, 0.f) : FMargin(13.f, 0.f))
            .HAlign(HAlign_Center).VAlign(VAlign_Center)[Row],
        MoveTemp(Callback), Enabled, Style);
}

void STownEnergyRoster::Sync()
{
    const auto* Owner = Talk.Get();
    const auto* Core = Owner ? Owner->EnergySpeaker() : nullptr;
    if (!Core) return;

    const UWorld* World = Owner->GetWorld();
    const UGameInstance* GI = World ? World->GetGameInstance() : nullptr;
    const UColdSteelStatusModel* Model = GI ? GI->GetSubsystem<UColdSteelStatusModel>() : nullptr;
    const int32 NewTier = FMath::Max(1, Core->PowerTier);
    const int32 NewMaxLife = FMath::Max(1, FMath::RoundToInt(Core->MaxDurability));
    const int32 NewLife = FMath::Clamp(FMath::CeilToInt(Core->Durability), 0, NewMaxLife);
    const int64 NewIngots = TownEnergy::Carried(Model);
    const int64 NewSouls = Owner->WorkshopBalance();
    const int64 NewBlocks = TownEnergy::CarriedCrystalBlocks(Model);
    const bool bTelemetryChanged = (NewTier != CoreTier || NewLife != CoreLife || NewMaxLife != CoreMaxLife
        || NewIngots != PlayerIngots || NewSouls != PlayerSouls || NewBlocks != PlayerCrystalBlocks);
    CoreTier = NewTier;
    CoreLife = NewLife;
    CoreMaxLife = NewMaxLife;
    PlayerIngots = NewIngots;
    PlayerSouls = NewSouls;
    PlayerCrystalBlocks = NewBlocks;

    bool bHandledAction = false;
    if (bSending)
    {
        Notice = Owner->Message;
        bWarning = false;
        if (Owner->IsPending() || (Owner->bGridApplied && Grid.Revision == Core->Grid.Revision))
        {
            PaintDraft();
            return;
        }
        bSending = false;
        bHandledAction = true;
        bWarning = !Owner->bGridApplied;
        if (!bWarning) ResetFilter(0);
    }
    else if (bBuyingCore)
    {
        Notice = Owner->Message;
        bWarning = false;
        if (Owner->IsPending())
        {
            PaintDraft();
            return;
        }
        if (!Owner->LastActionSucceeded())
        {
            bBuyingCore = false;
            bHandledAction = true;
            bWarning = true;
        }
        else
        {
            const bool bReplicatedCore = (NewTier != ModalQuotedTier || NewLife != ModalQuotedLife
                || Core->Grid.Revision != Grid.Revision);
            if (!bReplicatedCore)
            {
                PaintDraft();
                return;
            }
            bBuyingCore = false;
            bHandledAction = true;
            bWarning = false;
            if (Popup == EPopup::Upgrade || Popup == EPopup::Repair) Popup = EPopup::None;
        }
    }

    const bool bGridChanged = (!Grid.Revision || Grid.Revision != Core->Grid.Revision);
    if (!bGridChanged)
    {
        if (!bTelemetryChanged && !bHandledAction) return;
        PaintDraft();
        return;
    }

    if (Grid.Revision && !bHandledAction)
    {
        bWarning = Dirty();
        Notice = bWarning ? TEXT("供能或设施已变化，未应用的调整已撤回，请重新分配。") : TEXT("已同步最新名册。");
    }

    if (Popup == EPopup::Survey) EndSurvey();
    const FGuid Previous = Grid.Rows.IsValidIndex(Selected) ? Grid.Rows[Selected].Id : FGuid();
    Grid = Core->Grid;
    Order.Reset();
    Draft = {};
    Undo.Reset();
    Popup = EPopup::None;
    Selected = INDEX_NONE;
    for (int32 I = 0; I < Grid.Rows.Num(); ++I)
    {
        Order.Add(I);
        Draft.Feeds.Add(Grid.Rows[I].Feed);
        if (Grid.Rows[I].Id == Previous) Selected = I;
    }
    Order.Sort([this](int32 A, int32 B)
    {
        static constexpr int32 Priority[] = { 2, 4, 0, 5, 1, 3 };
        const auto& L = Grid.Rows[A];
        const auto& R = Grid.Rows[B];
        if (L.Side != R.Side) return L.Side < R.Side;
        const int32 LG = TownRoster::SafeGroup(L.Group) - TownEnergy::Gate;
        const int32 RG = TownRoster::SafeGroup(R.Group) - TownEnergy::Gate;
        if (LG != RG) return Priority[LG] < Priority[RG];
        return L.Serial < R.Serial;
    });
    if (Selected == INDEX_NONE && Order.Num()) Selected = Order[0];
    PaintDraft();
}

bool STownEnergyRoster::Changed(int32 Index) const { return Draft.Feeds[Index] != Grid.Rows[Index].Feed; }
bool STownEnergyRoster::Dirty() const { return DeltaCount > 0 || (Draft.bAuto && Grid.bManual); }
bool STownEnergyRoster::Editable() const { return !Busy() && !Grid.bOffline && Grid.Revision && Talk.IsValid() && !Talk->IsPending(); }

void STownEnergyRoster::Push()
{
    if (Undo.Num() >= 64) Undo.RemoveAt(0);
    Undo.Add(Draft);
    Notice.Reset();
    bWarning = false;
}

void STownEnergyRoster::Toggle(int32 Index)
{
    using namespace TownEnergy;
    if (!Editable() || !Grid.Rows.IsValidIndex(Index)) return;
    Selected = Index;
    const auto& Row = Grid.Rows[Index];
    const int32 Cost = Units[TownRoster::SafeGroup(Row.Group)];
    if (Draft.Feeds[Index] != Supplied && Free < Cost)
    {
        bWarning = true;
        Notice = FString::Printf(TEXT("%s 还差 %d 点，请先停用其他设施或升级魔晶。"),
            *TownRoster::Title(Row), Cost - Free);
    }
    else
    {
        Push();
        Draft.Feeds[Index] = Draft.Feeds[Index] == Supplied ? Disabled : Supplied;
        Draft.bAuto = false;
    }
    PaintDraft();
}

void STownEnergyRoster::Apply(bool Confirmed)
{
    if (!Editable() || !Dirty() || Free < 0) return;
    if (!Confirmed)
    {
        for (int32 I : Order)
        {
            if (Grid.Rows[I].Group == TownEnergy::Gate && Grid.Rows[I].Feed == TownEnergy::Supplied && Changed(I))
            {
                Show(EPopup::Gates);
                return;
            }
        }
    }
    Popup = EPopup::None;
    bSending = true;
    const TArray<uint8> Data = Draft.bAuto ? TArray<uint8>() : Draft.Feeds;
    Talk->CommitEnergyGrid(Grid.Revision, Draft.bAuto, Data, Confirmed);
}

void STownEnergyRoster::StartCorePurchase(bool bUpgrade)
{
    auto* Owner = Talk.Get();
    const auto* Core = Owner ? Owner->EnergySpeaker() : nullptr;
    if (!Owner || !Core || Busy() || Owner->IsPending()) return;
    ModalQuotedTier = Core->PowerTier;
    ModalQuotedLife = FMath::CeilToInt(Core->Durability);
    bBuyingCore = true;
    bWarning = false;
    Notice = TEXT("正在结算…");
    Owner->BuyEnergy(bUpgrade, ModalQuotedTier, ModalQuotedLife);
}

void STownEnergyRoster::Back()
{
    const auto KeepAlive = SharedThis(this);
    if (Busy()) return;
    if (Popup != EPopup::None) { Show(EPopup::None); return; }
    if (Dirty()) { Show(EPopup::Discard); return; }
    OnBack.ExecuteIfBound();
}

void STownEnergyRoster::Show(EPopup Mode)
{
    if (Mode == EPopup::Survey)
    {
        if (!BeginSurvey(Selected))
        {
            Notice = TEXT("未找到该设施的实景模型，请等待设施载入后重试。");
            bWarning = true;
            PaintDraft();
            return;
        }
    }
    else if (Popup == EPopup::Survey) EndSurvey();
    Popup = Mode;
    BuildPopup();
}

void STownEnergyRoster::ResetFilter(int32 Value)
{
    Filter = Value;
    if (Value == 0)
    {
        ZoneFilter = -1;
        GroupFilter = -1;
    }
    if (!Query.IsEmpty()) SearchBox->SetText(FText::GetEmpty());
    Shelf->ScrollToStart();
}

FReply STownEnergyRoster::HandleKey(const FKeyEvent& Event)
{
    const FKey Key = Event.GetKey();
    if (Key == EKeys::Escape || Key == EKeys::Gamepad_FaceButton_Right)
    {
        if (!Event.IsRepeat()) Back();
        return FReply::Handled();
    }
    if (Popup == EPopup::Survey)
    {
        if (!Event.IsRepeat())
        {
            if (Key == EKeys::SpaceBar) Toggle(Selected);
            if (Key == EKeys::Left || Key == EKeys::Right) Cycle(Key == EKeys::Right ? 1 : -1);
            if (Event.IsControlDown() && Key == EKeys::Enter) Apply(false);
        }
        return FReply::Handled();
    }
    if (Popup != EPopup::None) return FReply::Handled();
    if (SearchBox->HasKeyboardFocus() || SearchBox->HasFocusedDescendants()) return FReply::Unhandled();
    if (!Event.IsRepeat() && Event.IsControlDown())
    {
        if (Key == EKeys::Enter) { Apply(false); return FReply::Handled(); }
        if (Key == EKeys::Z) { UndoStep(); return FReply::Handled(); }
    }
    return FReply::Unhandled();
}

void STownEnergyRoster::UndoStep()
{
    if (!Editable() || Undo.IsEmpty()) return;
    Draft = Undo.Pop();
    Notice.Reset();
    bWarning = false;
    PaintDraft();
}

bool STownEnergyRoster::Matches(const FTownCircuit& Row) const
{
    if (Query.IsEmpty()) return true;
    FString Term = Query;
    Term.RemoveFromEnd(TEXT("m"));
    Term.TrimStartAndEndInline();
    for (const TCHAR* Separator : { TEXT(","), TEXT("，"), TEXT("、"), TEXT("/"), TEXT(";"), TEXT("；") })
        Term.ReplaceInline(Separator, TEXT(" "));
    const bool bX = Term.StartsWith(TEXT("x")), bY = Term.StartsWith(TEXT("y"));
    Term.ReplaceInline(TEXT("x"), TEXT(" "));
    Term.ReplaceInline(TEXT("y"), TEXT(" "));
    TArray<FString> Terms;
    Term.ParseIntoArrayWS(Terms);
    if (Terms.Num() == 2 && Terms[0].IsNumeric() && Terms[1].IsNumeric())
        return FCString::Atoi(*Terms[0]) == Row.X && FCString::Atoi(*Terms[1]) == Row.Y;
    if ((bX || bY) && Terms.Num() == 1 && Terms[0].IsNumeric())
        return FCString::Atoi(*Terms[0]) == (bX ? Row.X : Row.Y);
    const FString Haystack = TownRoster::Title(Row) + TownEnergy::Name(TownRoster::SafeGroup(Row.Group))
        + TownRoster::Sides[TownRoster::SafeSide(Row.Side)] + TownRoster::Coords(Row);
    return Haystack.Replace(TEXT(" "), TEXT("")).Contains(Query.Replace(TEXT(" "), TEXT("")));
}

FString STownEnergyRoster::Status(int32 Index) const
{
    if (Grid.bOffline) return TEXT("魔晶停机");
    if (Draft.Feeds[Index] == TownEnergy::Supplied) return TEXT("供电中");
    if (Draft.Feeds[Index] == TownEnergy::Disabled) return TEXT("已停用");
    return Free >= TownEnergy::Units[TownRoster::SafeGroup(Grid.Rows[Index].Group)] ? TEXT("待分配") : TEXT("缺电");
}

FLinearColor STownEnergyRoster::Tint(int32 Index) const
{
    using namespace TownRoster;
    if (Grid.bOffline) return Danger;
    if (Draft.Feeds[Index] == Disabled) return TextSecondary;
    return Draft.Feeds[Index] == Supplied ? Success : Warning;
}

void STownEnergyRoster::Select(int32 Index, bool Reveal)
{
    if (!Grid.Rows.IsValidIndex(Index)) return;
    Selected = Index;
    if (Reveal) ResetFilter(0);
    PaintDraft();
    if (Reveal && SelectedTile)
        Shelf->ScrollDescendantIntoView(SelectedTile, false, EDescendantScrollDestination::IntoView);
}

void STownEnergyRoster::Cycle(int32 Step)
{
    const int32 At = Order.IndexOfByKey(Selected);
    if (At == INDEX_NONE || Order.Num() < 2) return;
    for (int32 Offset = 1; Offset < Order.Num(); ++Offset)
    {
        const int32 Next = Order[(At + Step * Offset + Order.Num() * Offset) % Order.Num()];
        if (BeginSurvey(Next))
        {
            Notice.Reset();
            bWarning = false;
            Select(Next, false);
            return;
        }
    }
    EndSurvey();
    Notice = TEXT("其他设施尚未载入，已返回名册。");
    bWarning = true;
    PaintDraft();
}

void STownEnergyRoster::PaintDraft()
{
    using namespace TownRoster;
    EnsureChrome();

    Free = Grid.Available();
    PoweredCount = WaitingCount = DisabledCount = DeltaCount = Released = Assigned = 0;
    int32 SideTotals[4] = {};
    int32 GroupTotals[TownEnergy::Count] = {};
    for (int32 I : Order)
    {
        const auto& Row = Grid.Rows[I];
        const int32 Grp = SafeGroup(Row.Group);
        const int32 Cost = Units[Grp];
        ++SideTotals[SafeSide(Row.Side)];
        ++GroupTotals[Grp];
        if (!Grid.bOffline && Draft.Feeds[I] == Supplied) { Free -= Cost; ++PoweredCount; }
        else if (Draft.Feeds[I] == Waiting) ++WaitingCount;
        else ++DisabledCount;
        if (!Changed(I)) continue;
        ++DeltaCount;
        if (Grid.Rows[I].Feed == Supplied) Released += Cost;
        if (Draft.Feeds[I] == Supplied) Assigned += Cost;
    }
    if (Grid.bOffline) { Free = 0; PoweredCount = 0; }
    if (ZoneFilter >= 0 && SideTotals[ZoneFilter] == 0) ZoneFilter = -1;
    if (GroupFilter >= 0 && GroupTotals[GroupFilter] == 0) GroupFilter = -1;

    // 1. Header Band
    auto HeaderLeft = SNew(SHorizontalBox)
        + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0.f, 0.f, 10.f, 0.f)
        [SNew(SBox).WidthOverride(3.f).HeightOverride(20.f)[Rule(Grid.bOffline ? Danger : HUDGold)]]
        + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0.f, 0.f, 12.f, 0.f)
        [Label(TEXT("城镇能源中枢"), 19.f, TextPrimary, true)]
        + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0.f, 0.f, 12.f, 0.f)
        [
            StatusPill(
                Grid.bOffline ? TEXT("魔晶离线") : Dirty() ? TEXT("待应用调整") : Grid.bManual ? TEXT("手动分配") : TEXT("运转中"),
                Grid.bOffline ? &Paper().DangerPill : Dirty() ? &Paper().GoldPill : &Paper().OkPill,
                Grid.bOffline ? Danger : Dirty() ? HUDGoldLight : Success)
        ]
        + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0.f, 0.f, 12.f, 0.f)[VSep(16.f)]
        + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0.f, 0.f, 12.f, 0.f)
        [MonoLabel(FString::Printf(TEXT("%d / %d 供电中"), PoweredCount, Order.Num()), 13.f, Grid.bOffline ? Danger : Success, true)];
    if (WaitingCount && !Grid.bOffline)
    {
        HeaderLeft->AddSlot().AutoWidth().VAlign(VAlign_Center).Padding(0.f, 0.f, 12.f, 0.f)
            [MonoLabel(FString::Printf(TEXT("%d 待供电"), WaitingCount), 13.f, Warning, true)];
    }
    if (DisabledCount)
    {
        HeaderLeft->AddSlot().AutoWidth().VAlign(VAlign_Center).Padding(0.f, 0.f, 12.f, 0.f)
            [MonoLabel(FString::Printf(TEXT("%d 已停用"), DisabledCount), 13.f, TextSecondary, false)];
    }
    HeaderPanel->SetContent(Pair(HeaderLeft,
        Button(TEXT("返回"), [this] { Back(); }, !Busy(), false, TEXT("Esc"), false, 32.f)));

    // 2. Telemetry Strip
    MetricsPanel->SetContent(Summary());

    // 3. Status Filter Tabs (5 tabs with 2px gold active underline)
    auto Tabs = SNew(SHorizontalBox);
    const TCHAR* Captions[] = { TEXT("全部设施"), TEXT("供电中"), TEXT("待供电"), TEXT("已停用"), TEXT("本次调整") };
    const int32 Counts[] = { Order.Num(), PoweredCount, Grid.bOffline ? 0 : WaitingCount, DisabledCount, DeltaCount };
    for (int32 I = 0; I < 5; ++I)
    {
        const bool bActive = Filter == I;
        const FLinearColor TabTextColor = bActive ? HUDGoldLight : TextSecondary;
        const FLinearColor CountColor = bActive ? HUDGoldLight
            : (I == 2 && Counts[I] > 0) ? Warning
            : (I == 4 && Counts[I] > 0) ? HUDGold : TextTertiary;
        auto TabBody = SNew(SVerticalBox)
            + SVerticalBox::Slot().FillHeight(1.f).VAlign(VAlign_Center).Padding(FMargin(10.f, 0.f))
            [
                SNew(SHorizontalBox)
                + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)[Label(Captions[I], 13.f, TabTextColor, bActive)]
                + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(5.f, 0.f, 0.f, 0.f)
                [MonoLabel(FString::FromInt(Counts[I]), 12.f, CountColor, true)]
            ]
            + SVerticalBox::Slot().AutoHeight()
            [SNew(SBox).HeightOverride(2.f)[Rule(bActive ? HUDGold : FLinearColor::Transparent)]];
        Tabs->AddSlot().AutoWidth().Padding(0.f, 0.f, 3.f, 0.f)
        [
            Click(SNew(SBox).HeightOverride(32.f)[TabBody],
                [this, I] { Filter = I; Shelf->ScrollToStart(); PaintDraft(); },
                true, bActive ? &Paper().TabActive : &Paper().TabIdle)
        ];
    }
    Filters->SetContent(Tabs);

    // 4. Secondary Chips Row (Zones on left + Active Categories on right)
    auto MakeChip = [&](const FString& Caption, bool bOn, TFunction<void()> OnClick) -> TSharedRef<SWidget>
    {
        return Click(
            SNew(SBox).HeightOverride(24.f).Padding(FMargin(8.f, 0.f)).VAlign(VAlign_Center)
            [Label(Caption, 11.5f, bOn ? HUDGoldLight : TextSecondary, bOn)],
            MoveTemp(OnClick), true, bOn ? &Paper().ChipActive : &Paper().ChipIdle);
    };
    auto ZoneChips = SNew(SHorizontalBox);
    ZoneChips->AddSlot().AutoWidth().Padding(0.f, 0.f, 4.f, 0.f)
        [MakeChip(TEXT("全部防区"), ZoneFilter < 0, [this] { ZoneFilter = -1; Shelf->ScrollToStart(); PaintDraft(); })];
    for (int32 S = 0; S < 4; ++S)
    {
        if (SideTotals[S] <= 0) continue;
        ZoneChips->AddSlot().AutoWidth().Padding(0.f, 0.f, 4.f, 0.f)
        [
            MakeChip(FString::Printf(TEXT("%s %d"), Sides[S], SideTotals[S]), ZoneFilter == S,
                [this, S] { ZoneFilter = (ZoneFilter == S) ? -1 : S; Shelf->ScrollToStart(); PaintDraft(); })
        ];
    }
    auto GroupChips = SNew(SHorizontalBox);
    GroupChips->AddSlot().AutoWidth().Padding(0.f, 0.f, 4.f, 0.f)
        [MakeChip(TEXT("全品类"), GroupFilter < 0, [this] { GroupFilter = -1; Shelf->ScrollToStart(); PaintDraft(); })];
    for (int32 G = TownEnergy::Gate; G < TownEnergy::Count; ++G)
    {
        if (GroupTotals[G] <= 0) continue;
        GroupChips->AddSlot().AutoWidth().Padding(0.f, 0.f, 4.f, 0.f)
        [
            MakeChip(FString::Printf(TEXT("%s %d"), GroupShort(G), GroupTotals[G]), GroupFilter == G,
                [this, G] { GroupFilter = (GroupFilter == G) ? -1 : G; Shelf->ScrollToStart(); PaintDraft(); })
        ];
    }
    ChipsPanel->SetContent(Pair(ZoneChips, GroupChips));

    // 5. Flowing Zone Grid + Right Inspector & Ledger
    ListRows();
    DetailPanel->SetContent(SNew(SVerticalBox)
        + SVerticalBox::Slot().AutoHeight()[Detail()]
        + SVerticalBox::Slot().FillHeight(1.f).Padding(0.f, 10.f, 0.f, 0.f)[Ledger()]);

    // 6. Footer Band
    FString Message = Notice;
    if (Grid.bOffline && Message.IsEmpty())
        Message = TEXT("魔晶已损毁，全部供电已停止。可直接在上方或右侧使用灵魂原地修复。");
    else if (Message.IsEmpty() && Draft.bAuto && Dirty())
        Message = TEXT("已切换至自动分配预览，点击「应用分配」后生效。");
    else if (Message.IsEmpty() && Dirty())
        Message = FString::Printf(TEXT("已调整 %d 台 · 释放 %d 点 · 分配 %d 点 · 点击「应用分配」生效"),
            DeltaCount, Released, Assigned);
    else if (Message.IsEmpty())
        Message = TEXT("点击设施卡片检视或点击缩略图 ◎ 进入实景俯视；右侧开关实时试算分配。");

    const FLinearColor FootColor = (Grid.bOffline || bWarning) ? Danger : Dirty() ? HUDGoldLight : TextSecondary;
    auto Controls = SNew(SHorizontalBox)
        + SHorizontalBox::Slot().AutoWidth()
        [
            Button(TEXT("恢复自动"), [this]
            {
                Push();
                Draft.Feeds = Grid.Automatic();
                Draft.bAuto = true;
                ResetFilter(0);
                PaintDraft();
            }, Editable() && (Grid.bManual || Dirty()) && !Draft.bAuto, false, FString(), false, 34.f)
        ]
        + SHorizontalBox::Slot().AutoWidth().Padding(6.f, 0.f)
        [Button(TEXT("撤销一步"), [this] { UndoStep(); }, Editable() && Undo.Num() > 0, false, TEXT("Ctrl+Z"), false, 34.f)]
        + SHorizontalBox::Slot().AutoWidth()
        [Button(TEXT("应用分配"), [this] { Apply(false); }, Editable() && Dirty() && Free >= 0, true, TEXT("Ctrl+Enter"), false, 34.f)];
    FooterPanel->SetContent(Pair(Label(Message, 13.f, FootColor, bWarning || Dirty()), Controls));

    BuildPopup();
}
