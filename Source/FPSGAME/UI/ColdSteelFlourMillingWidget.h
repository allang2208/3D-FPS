#pragma once

#include "CoreMinimal.h"
#include "Blueprint/UserWidget.h"
#include "ColdSteelWorkbenchTheme.h"
#include "ColdSteelFlourMillingWidget.generated.h"

class AActor;
class UBackgroundBlur;
class UBorder;
class UButton;
class UCanvasPanel;
class UCanvasPanelSlot;
class UGridPanel;
class UGridSlot;
class UHorizontalBox;
class UHorizontalBoxSlot;
class UImage;
class UOverlay;
class UProgressBar;
class UScaleBox;
class UScrollBox;
class USizeBox;
class UTextBlock;
class UTexture2D;
class UVerticalBox;
class UVerticalBoxSlot;
class UColdSteelHUDWidget;
class UColdSteelStatusModel;
class UFlourMillingSystem;
class UColdSteelWorkbenchChrome;

/**
 * Windmill Flour Milling drawer (Cold-Steel Workbench template + Blast-Furnace Smelting progress bar & format).
 *
 * - Opened via AVillageMillKeeper dialogue ("制作面粉") when the windmill is repaired.
 * - Recipe: 10 x wheat -> 1 x flour (2x2 inventory sack), 12 in-game hours per bag (batchable 1..20).
 * - Layout follows UColdSteelWorkbenchWidget (glass shell, HeaderTint header/footer, StatusCard stack,
 *   3-column material table, 3-column KPI summary, dual-column preview icon + parameters, instructions).
 * - Milling progress card reproduces UColdSteelSmeltingWidget's 12px 4-color gradient UProgressBar,
 *   breathing Head + HeadGlow, 3 sliding shine bands SweepA/B/C, completion FlashBand, 25/50/75% BarTicks,
 *   active Showcase (wheat -> flour inside breathing ShowRing), and pulsing green CollectGlow button.
 */
UCLASS()
class FPSGAME_API UColdSteelFlourMillingWidget : public UUserWidget
{
    GENERATED_BODY()

public:
    void Configure(UColdSteelHUDWidget* Owner);
    void OpenForKeeper(AActor* Keeper);
    void SetLayoutWidth(float PixelsX);
    void SetInputReady(bool bReady) { bInputReady = bReady; }
    bool IsInputReady() const { return bInputReady; }

protected:
    virtual void NativeOnInitialized() override;
    virtual void NativeConstruct() override;
    virtual void NativeDestruct() override;
    virtual void NativeTick(const FGeometry& MyGeometry, float InDeltaTime) override;

private:
    struct FTextEntry
    {
        TWeakObjectPtr<UTextBlock> Widget;
        float Pixels = 14.f;
        bool Numeric = false;
        bool Medium = false;
    };
    struct FRowSpacing
    {
        TWeakObjectPtr<UVerticalBoxSlot> Slot;
        FMargin Padding;
    };

    UTextBlock* Text(const FString& Caption, float Pixels, const FLinearColor& Color,
                     bool Numeric = false, bool Medium = false, bool bWrap = false);
    UButton* Button(const FString& Caption, UTextBlock*& OutLabel);
    UVerticalBox* Card(UVerticalBox* Parent);
    void Space(UVerticalBoxSlot* RowSlot, FMargin RowPadding);
    void AddMaterialCell(UWidget* Widget, int32 Row, int32 Column);
    void AddPreviewRow(int32 Row, const FString& Label, const FString& Value);
    void UpdateScale();
    void UpdatePreviewLayout();
    void RefreshAll();
    void AnimateProgress(float DeltaSeconds);
    void SetStatus(const FString& Line, bool bError = false);
    const FSlateBrush* IconFor(const FString& Definition);

    UFUNCTION() void HandleClose();
    UFUNCTION() void HandleRulesToggle();
    UFUNCTION() void HandleBatchMinus();
    UFUNCTION() void HandleBatchPlus();
    UFUNCTION() void HandleBatch1();
    UFUNCTION() void HandleBatch5();
    UFUNCTION() void HandleBatch10();
    UFUNCTION() void HandleBatchMax();
    UFUNCTION() void HandleStart();
    UFUNCTION() void HandleCollect();
    void ApplyQuickBatch(int64 NewBatch);

    void HandleModelChanged();
    void HandleNetworkResult(const FString& Mode, bool bSuccess, const FString& Message);

    UPROPERTY(Transient) TObjectPtr<UColdSteelHUDWidget> HUD;
    UPROPERTY(Transient) TObjectPtr<UColdSteelStatusModel> Model;
    UPROPERTY(Transient) TObjectPtr<UFlourMillingSystem> MillSystem;
    TWeakObjectPtr<AActor> MillKeeper;

    // Workbench-template glass shell
    UPROPERTY(Transient) TObjectPtr<UBorder> ShellOutline;
    UPROPERTY(Transient) TObjectPtr<UBackgroundBlur> Blur;
    UPROPERTY(Transient) TObjectPtr<UBorder> Shell;
    UPROPERTY(Transient) TObjectPtr<UColdSteelWorkbenchChrome> Chrome;
    UPROPERTY(Transient) TObjectPtr<USizeBox> BadgeSize;
    UPROPERTY(Transient) TObjectPtr<UBorder> BadgeBorder;
    UPROPERTY(Transient) TObjectPtr<UTextBlock> BadgeGlyph;
    UPROPERTY(Transient) TObjectPtr<UBorder> SupplyPill;
    UPROPERTY(Transient) TObjectPtr<UTextBlock> SupplyPillLabel;
    UPROPERTY(Transient) TObjectPtr<UButton> RulesButton;
    UPROPERTY(Transient) TObjectPtr<UTextBlock> RulesButtonLabel;
    UPROPERTY(Transient) TObjectPtr<USizeBox> RulesSize;
    UPROPERTY(Transient) TObjectPtr<UButton> CloseButton;
    UPROPERTY(Transient) TObjectPtr<UBorder> InstructionsCard;
    UPROPERTY(Transient) TObjectPtr<UTextBlock> MaterialSourceLabel;
    UPROPERTY(Transient) TObjectPtr<UButton> BatchQuick1;
    UPROPERTY(Transient) TObjectPtr<UButton> BatchQuick5;
    UPROPERTY(Transient) TObjectPtr<UButton> BatchQuick10;
    UPROPERTY(Transient) TObjectPtr<UButton> BatchQuickMax;
    bool bRulesExpanded = false;
    UPROPERTY(Transient) TObjectPtr<UBorder> HeaderSurface;
    UPROPERTY(Transient) TObjectPtr<USizeBox> HeaderSize;
    UPROPERTY(Transient) TObjectPtr<USizeBox> CloseSize;
    UPROPERTY(Transient) TObjectPtr<UScrollBox> Scroll;
    UPROPERTY(Transient) TObjectPtr<UBorder> Body;
    UPROPERTY(Transient) TObjectPtr<UBorder> FooterBand;

    // Blast-furnace smelting style Progress Card & active Showcase
    UPROPERTY(Transient) TObjectPtr<USizeBox> JobIconSize;
    UPROPERTY(Transient) TObjectPtr<UImage> JobIcon;
    UPROPERTY(Transient) TObjectPtr<UTextBlock> JobTitle;
    UPROPERTY(Transient) TObjectPtr<UTextBlock> JobDetail;
    UPROPERTY(Transient) TObjectPtr<USizeBox> BarSize;
    UPROPERTY(Transient) TObjectPtr<UOverlay> MillOverlay;
    UPROPERTY(Transient) TObjectPtr<UProgressBar> MillBar;
    UPROPERTY(Transient) TObjectPtr<UCanvasPanel> MillCanvas;
    UPROPERTY(Transient) TObjectPtr<UImage> Head;
    UPROPERTY(Transient) TObjectPtr<UImage> HeadGlow;
    UPROPERTY(Transient) TObjectPtr<UImage> SweepA;
    UPROPERTY(Transient) TObjectPtr<UImage> SweepB;
    UPROPERTY(Transient) TObjectPtr<UImage> SweepC;
    UPROPERTY(Transient) TObjectPtr<UImage> FlashBand;
    TArray<TWeakObjectPtr<UImage>> BarTicks;
    UPROPERTY(Transient) TObjectPtr<UTextBlock> JobTime;

    UPROPERTY(Transient) TObjectPtr<UBorder> Showcase;
    UPROPERTY(Transient) TObjectPtr<USizeBox> ShowInSize;
    UPROPERTY(Transient) TObjectPtr<UImage> ShowInIcon;
    UPROPERTY(Transient) TObjectPtr<UBorder> ShowRing;
    UPROPERTY(Transient) TObjectPtr<USizeBox> ShowOutSize;
    UPROPERTY(Transient) TObjectPtr<UImage> ShowOutIcon;
    UPROPERTY(Transient) TObjectPtr<UTextBlock> ShowCaption;

    // Workbench-template Recipe & Material Table + KPI Summary
    UPROPERTY(Transient) TObjectPtr<UTextBlock> RecipeTitle;
    UPROPERTY(Transient) TObjectPtr<UGridPanel> MaterialGrid;
    UPROPERTY(Transient) TObjectPtr<UTextBlock> WheatOwnedText;
    UPROPERTY(Transient) TObjectPtr<UTextBlock> WheatNeedText;
    UPROPERTY(Transient) TObjectPtr<UTextBlock> WheatStateText;
    UPROPERTY(Transient) TObjectPtr<UTextBlock> StatAffordable;
    UPROPERTY(Transient) TObjectPtr<UTextBlock> StatBatch;
    UPROPERTY(Transient) TObjectPtr<UTextBlock> StatDuration;

    // Workbench-template Dual-Column Product Preview (Icon + Parameters)
    UPROPERTY(Transient) TObjectPtr<USizeBox> BoardSize;
    UPROPERTY(Transient) TObjectPtr<UGridPanel> PreviewLayout;
    UPROPERTY(Transient) TObjectPtr<UGridSlot> PreviewIconSlot;
    UPROPERTY(Transient) TObjectPtr<UGridSlot> PreviewDetailsSlot;
    UPROPERTY(Transient) TObjectPtr<USizeBox> IconFrameSize;
    UPROPERTY(Transient) TObjectPtr<UScaleBox> IconScale;
    UPROPERTY(Transient) TObjectPtr<UImage> PreviewIcon;
    UPROPERTY(Transient) TObjectPtr<UTextBlock> PreviewEmpty;
    UPROPERTY(Transient) TObjectPtr<UScrollBox> PreviewScroll;
    UPROPERTY(Transient) TObjectPtr<UGridPanel> PreviewParameterGrid;

    // Footer controls (BatchRow + StartButton + CollectGlow/CollectButton + StatusLine)
    UPROPERTY(Transient) TObjectPtr<UTextBlock> StatusLine;
    UPROPERTY(Transient) TObjectPtr<UTextBlock> ActionHint;
    UPROPERTY(Transient) TObjectPtr<UHorizontalBox> BatchRow;
    UPROPERTY(Transient) TObjectPtr<UVerticalBoxSlot> BatchRowSlot;
    UPROPERTY(Transient) TObjectPtr<UButton> BatchMinus;
    UPROPERTY(Transient) TObjectPtr<UTextBlock> BatchText;
    UPROPERTY(Transient) TObjectPtr<UButton> BatchPlus;
    UPROPERTY(Transient) TObjectPtr<USizeBox> StartSize;
    UPROPERTY(Transient) TObjectPtr<UButton> StartButton;
    UPROPERTY(Transient) TObjectPtr<UTextBlock> StartButtonLabel;
    UPROPERTY(Transient) TObjectPtr<UBorder> CollectGlow;
    UPROPERTY(Transient) TObjectPtr<USizeBox> CollectSize;
    UPROPERTY(Transient) TObjectPtr<UButton> CollectButton;
    UPROPERTY(Transient) TObjectPtr<UTextBlock> CollectButtonLabel;

    // Style & layout caches
    TArray<FTextEntry> Labels;
    TArray<FRowSpacing> RowSpacings;
    TArray<TWeakObjectPtr<UBorder>> Cards;
    TArray<TWeakObjectPtr<UButton>> Buttons;
    TArray<TWeakObjectPtr<USizeBox>> ButtonSizes;
    TArray<TWeakObjectPtr<UGridSlot>> MaterialCellSlots;
    TArray<TWeakObjectPtr<UGridSlot>> PreviewCellSlots;
    TArray<ColdSteelWorkbenchTheme::FSectionDivider> Dividers;
    TArray<ColdSteelWorkbenchTheme::FInsetFrame> InsetFrames;
    TArray<TWeakObjectPtr<UHorizontalBoxSlot>> KpiCardSlots;

    // Icon cache
    UPROPERTY(Transient) TArray<TObjectPtr<UTexture2D>> IconTextures;
    TMap<FString, FSlateBrush> IconBrushes;
    TSet<FString> FailedIcons;

    FDelegateHandle ModelChangedHandle;
    FDelegateHandle NetResultHandle;

    float Scale = 1.f;
    float LayoutWidth = 720.f;
    int64 Batch = 1;
    bool bInputReady = false;
    bool bMilling = false;
    bool bWasDone = false;
    float AnimT = 0.f;
    float AnimTime = 0.f;
    float FlashT = -1.f;
    float RefreshAccum = 0.f;
};
