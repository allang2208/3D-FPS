#pragma once

#include "Widgets/SCompoundWidget.h"
#include "UObject/StrongObjectPtr.h"
#include "../WorldGeneration/TownEnergyRoster.h"

class ACameraActor;
class APlayerController;
class APawn;
class AVillageDefenseSection;
class SBorder;
class SBox;
class SScrollBox;
class SEditableTextBox;
class UChapelDialogueComponent;
class UTexture2D;

class STownEnergyRoster final : public SCompoundWidget
{
public:
    SLATE_BEGIN_ARGS(STownEnergyRoster) : _Conversation(nullptr) {}
        SLATE_ARGUMENT(UChapelDialogueComponent*, Conversation)
        SLATE_EVENT(FSimpleDelegate, OnBack)
    SLATE_END_ARGS()
    void Construct(const FArguments& Args);
    virtual ~STownEnergyRoster() override;
    void EndSurvey();
    virtual FReply OnMouseWheel(const FGeometry& Geometry, const FPointerEvent& Event) override;
    virtual int32 OnPaint(const FPaintArgs& Args, const FGeometry& Geometry, const FSlateRect& Clip,
        FSlateWindowElementList& Elements, int32 Layer, const FWidgetStyle& Style, bool ParentEnabled) const override;
    virtual bool SupportsKeyboardFocus() const override { return true; }
    virtual void Tick(const FGeometry& Geometry, double Now, float Delta) override;
    void Sync();
    void Back();
    FReply HandleKey(const FKeyEvent& Event);

private:
    enum class EPopup { None, Shops, Survey, Gates, Discard, Upgrade, Repair };
    TWeakObjectPtr<ACameraActor> SurveyCamera;
    TWeakObjectPtr<APlayerController> SurveyController;
    TWeakObjectPtr<APawn> SurveyPawn;
    TWeakObjectPtr<AActor> PriorView;
    TWeakObjectPtr<AVillageDefenseSection> SurveyTarget;
    TSharedPtr<SBorder> Backdrop;
    FVector SurveyFocus = FVector::ZeroVector;
    FRotator SurveyAngle = FRotator::ZeroRotator;
    FBox SurveyBounds = FBox(ForceInit);
    FBox2D SurveyFrame = FBox2D(ForceInit);
    FIntPoint SurveyViewport = FIntPoint::ZeroValue;
    double SurveyRange = 0.;
    int32 ZoomSteps = 0;
    bool BeginSurvey(int32 Index);
    bool SurveyValid() const;
    void FrameSurvey();
    TSharedRef<SWidget> SurveyControls();

    struct FDraft { TArray<uint8> Feeds; bool bAuto = false; };
    struct FArt { TStrongObjectPtr<UTexture2D> Texture; FSlateBrush Brush; };
    TWeakObjectPtr<UChapelDialogueComponent> Talk;
    FSimpleDelegate OnBack;
    FTownGrid Grid;
    TArray<int32> Order;
    FDraft Draft;
    TArray<FDraft> Undo;
    FArt Art[8]; // 0..6 SiegeWorkshop defenses, 7 = TownEnergyCrystal
    FSlateBrush DefenseCardBrush;

    TSharedPtr<SBox> Frame, ChromeHost, HeaderPanel, MetricsPanel, Filters, ChipsPanel, DetailPanel, FooterPanel, PopupHost, Body;
    TSharedPtr<SWidget> PanelInner;
    TSharedPtr<SScrollBox> Shelf;
    TSharedPtr<SWidget> SelectedTile;
    TSharedPtr<SEditableTextBox> SearchBox;
    FString Query, Notice;
    EPopup Popup = EPopup::None;
    int32 Filter = 0;       // 0=All, 1=Powered, 2=Waiting, 3=Disabled, 4=Changed
    int32 ZoneFilter = -1;  // -1=All, 0..3=W/E/N/S
    int32 GroupFilter = -1; // -1=All, Gate..Search
    int32 Selected = INDEX_NONE, Cols = 3;
    int32 Free = 0, PoweredCount = 0, WaitingCount = 0, DisabledCount = 0, DeltaCount = 0, Released = 0, Assigned = 0;
    int32 CoreTier = 1, CoreLife = 3600, CoreMaxLife = 3600;
    int32 ModalQuotedTier = 1, ModalQuotedLife = 3600;
    int64 PlayerIngots = 0, PlayerSouls = 0, PlayerCrystalBlocks = 0;
    FVector2D Extent = FVector2D(1400, 868);
    bool bSending = false, bBuyingCore = false, bShort = false, bWarning = false;
    int8 ChromeOfflineState = -1;

    bool Dirty() const;
    bool Changed(int32 Index) const;
    bool Editable() const;
    bool Busy() const { return bSending || bBuyingCore; }
    bool Matches(const FTownCircuit& Item) const;
    FString Status(int32 Index) const;
    FLinearColor Tint(int32 Index) const;
    void Push();
    void UndoStep();
    void Toggle(int32 Index);
    void Apply(bool Confirmed);
    void StartCorePurchase(bool bUpgrade);
    void Select(int32 Index, bool Reveal);
    void Cycle(int32 Step);
    void Show(EPopup Mode);
    void ResetFilter(int32 Value);
    void EnsureChrome();
    void PaintDraft();
    void ListRows();
    void BuildPopup();
    TSharedRef<SWidget> Summary();
    TSharedRef<SWidget> Detail();
    TSharedRef<SWidget> Ledger();
    TSharedRef<SWidget> Tile(int32 Index);
    TSharedRef<SWidget> Photo(int32 Index, float Width, float Height);
    TSharedRef<SWidget> Switch(int32 Index);
    TSharedRef<SWidget> Action(int32 Index);
    TSharedRef<SWidget> Click(TSharedRef<SWidget> Child, TFunction<void()> Callback, bool Enabled = true,
        const FButtonStyle* Style = nullptr);
    TSharedRef<SWidget> Button(const FString& Title, TFunction<void()> Callback, bool Enabled = true,
        bool Primary = false, const FString& Shortcut = FString(), bool DangerTone = false, float Height = 36.f);
};
