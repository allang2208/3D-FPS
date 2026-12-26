#pragma once
#include "CoreMinimal.h"
#include "Blueprint/UserWidget.h"
#include "ColdSteelWorkbenchTheme.h"
#include "Components/ComboBoxString.h"
#include "ColdSteelWoodworkingManagementWidget.generated.h"
class UColdSteelWoodworkingWidget;
class UColdSteelStatusModel;
class UWoodworkingSystem;
class UColdSteelForgeBoard;
class UColdSteelGunRecipeOptionWidget;
class UBackgroundBlur;
class UBorder;
class UButton;
class UTextBlock;
class UWrapBox;
class USizeBox;
class UProgressBar;
class UTexture2D;
struct FColdSteelCraftingRecipe;
class UVerticalBox;
class UVerticalBoxSlot;
class UHorizontalBoxSlot;
class UHorizontalBox;
class UGridPanel;
class UGridSlot;
class UScrollBox;
class UImage;
class UColdSteelWorkbenchChrome;
class UColdSteelWorkbenchStatBar;
class UColdSteelWoodworkingManagementWidget;
struct FWoodworkingCore;

UCLASS()
class UColdSteelWoodChipProxy : public UObject
{
    GENERATED_BODY()
public:
    TWeakObjectPtr<UColdSteelWoodworkingManagementWidget> Panel;
    int32 Index = 0;
    bool bLeather = false;
    UFUNCTION() void Clicked();
};

UCLASS()
class FPSGAME_API UColdSteelWoodworkingManagementWidget : public UUserWidget
{
    GENERATED_BODY()
public:
    void Configure(UColdSteelWoodworkingWidget* Owner);
    bool IsRecipeMenuOpen() const;
protected:
    virtual void NativeOnInitialized() override;
    virtual void NativeConstruct() override;
    virtual void NativeDestruct() override;
    virtual void NativeTick(const FGeometry& Geometry,float DeltaTime) override;
    virtual FReply NativeOnMouseButtonDown(const FGeometry&,const FPointerEvent&) override;
private:
    UFUNCTION() void HandleAction();
    UFUNCTION() void HandleDiscard();
    UFUNCTION() void HandleClose();
    UFUNCTION() void HandleRulesToggle();
    UFUNCTION() void HandleCoreSelected(FString Option,ESelectInfo::Type SelectionType);
    UFUNCTION() void HandleLeatherSelected(FString Option,ESelectInfo::Type SelectionType);
    UFUNCTION() void HandleRecipeSelected(FString Option,ESelectInfo::Type SelectionType);
    UFUNCTION() UWidget* GenerateRecipeOption(FString Option);
    void HandleChipClicked(int32 Index, bool bLeather);
    friend class UColdSteelWoodChipProxy;
    void RebuildMaterialChips(bool bMetal, bool bPaired);
    void UpdateMaterialChipStates(bool bEnabled, bool bPaired);
    UTextBlock* Text(const FString& Caption,float Pixels,bool bNumeric=false,bool bMedium=false);
    UButton* Button(const FString& Caption,UTextBlock*& Label);
    UVerticalBox* Card(UVerticalBox* Parent);
    void Space(UVerticalBoxSlot* Slot,FMargin Padding);
    void Refresh();
    void UpdateScale();
    const FColdSteelCraftingRecipe* Recipe() const;
    void CacheProductImages();
    void RefreshProductPreview();
    void AddMaterialCell(UWidget* Widget,int32 Row,int32 Column);
    void EnsureMaterialRows(int32 Count);
    FName ObservedPattern,ObservedCore,ObservedLeather;
    FString ObservedJobId;
    bool bObservedFinished=false,bObservedBusy=false,bObservedFree=false;
    uint8 ObservedPhase=255;
    FDelegateHandle ChangedHandle;
    float Scale=0,RefreshClock=0,BoardHeight=0;
    bool bMaterialsDirty=true,bCanStart=false,bCanDiscard=false;
    FString StartReason;
    struct FLabel {TWeakObjectPtr<UTextBlock> Widget;float Pixels;bool Numeric,Medium;};
    TArray<FLabel> Labels;
    // Slate owns the option's SObjectWidget; this cache only updates visible rows for DPI changes.
    TArray<TWeakObjectPtr<UColdSteelGunRecipeOptionWidget>> RecipeOptionWidgets;
    TArray<TWeakObjectPtr<UButton>> Buttons;
    TArray<TWeakObjectPtr<USizeBox>> ButtonSizes;
    TArray<TWeakObjectPtr<UBorder>> Cards;
    struct FRowSpacing {TWeakObjectPtr<UVerticalBoxSlot> Slot;FMargin Padding;};
    TArray<FRowSpacing> RowSpacings;
    TWeakObjectPtr<UColdSteelWoodworkingWidget> OwnerWidget;
    TWeakObjectPtr<UTextBlock> LessonHint;
    UPROPERTY(Transient) TObjectPtr<UColdSteelStatusModel> Model;
    UPROPERTY(Transient) TObjectPtr<UWoodworkingSystem> System;
    UPROPERTY(Transient) TObjectPtr<UColdSteelForgeBoard> Board;
    UPROPERTY(Transient) TMap<FString,TObjectPtr<UTexture2D>> ProductImages;
    UPROPERTY(Transient) TObjectPtr<UTextBlock> RulesText;
    UPROPERTY(Transient) TObjectPtr<UBackgroundBlur> Blur;
    UPROPERTY(Transient) TObjectPtr<UBorder> Shell;
    UPROPERTY(Transient) TObjectPtr<UBorder> Header;
    UPROPERTY(Transient) TObjectPtr<UBorder> Body;
    UPROPERTY(Transient) TObjectPtr<UBorder> Footer;
    UPROPERTY(Transient) TObjectPtr<USizeBox> BoardSize;
    UPROPERTY(Transient) TObjectPtr<UHorizontalBoxSlot> PreviewParameterSlot;
    UPROPERTY(Transient) TObjectPtr<UGridPanel> PreviewParameterGrid;
    UPROPERTY(Transient) TObjectPtr<UTextBlock> PreviewName;
    UPROPERTY(Transient) TObjectPtr<UTextBlock> PreviewScope;
    UPROPERTY(Transient) TObjectPtr<UTextBlock> PreviewStage;
    struct FPreviewRow { TWeakObjectPtr<UTextBlock> Name,Value; };
    TArray<FPreviewRow> PreviewRows;
    TArray<TWeakObjectPtr<UGridSlot>> PreviewCellSlots;
    UPROPERTY(Transient) TObjectPtr<USizeBox> CloseSize;
    UPROPERTY(Transient) TObjectPtr<USizeBox> TimerSize;
    UPROPERTY(Transient) TObjectPtr<UScrollBox> Scroll;
    UPROPERTY(Transient) TObjectPtr<UHorizontalBoxSlot> DiscardActionSlot;
    UPROPERTY(Transient) TObjectPtr<UTextBlock> RecipeTitle;
    UPROPERTY(Transient) TObjectPtr<UTextBlock> Materials;
    UPROPERTY(Transient) TObjectPtr<UTextBlock> Stage;
    UPROPERTY(Transient) TObjectPtr<UTextBlock> Stats;
    UPROPERTY(Transient) TObjectPtr<UTextBlock> StatLegend;
    UPROPERTY(Transient) TObjectPtr<UWrapBox> ResultMetrics;
    UPROPERTY(Transient) TObjectPtr<UTextBlock> ScoreValue;
    UPROPERTY(Transient) TObjectPtr<UTextBlock> ClearanceValue;
    UPROPERTY(Transient) TObjectPtr<UTextBlock> DamageValue;
    UPROPERTY(Transient) TObjectPtr<UTextBlock> QualityBonusValue;
    UPROPERTY(Transient) TObjectPtr<UTextBlock> MaterialBonusValue;
    UPROPERTY(Transient) TObjectPtr<UTextBlock> ProcessingBonusValue;
    UPROPERTY(Transient) TObjectPtr<UTextBlock> CoreInfo;
    UPROPERTY(Transient) TObjectPtr<UTextBlock> CoreCaption;
    bool bShowingMetals=false;
    bool bShowingLeather=false;
    UPROPERTY(Transient) TObjectPtr<UComboBoxString> LeatherChoice;
    UPROPERTY(Transient) TObjectPtr<USizeBox> LeatherSize;
    UPROPERTY(Transient) TObjectPtr<UWrapBox> BonusMetrics;
    UPROPERTY(Transient) TObjectPtr<UComboBoxString> CoreChoice;
    UPROPERTY(Transient) TObjectPtr<UTextBlock> RefundPreview;
    UPROPERTY(Transient) TObjectPtr<UTextBlock> Status;
    UPROPERTY(Transient) TObjectPtr<UTextBlock> ActionLabel;
    UPROPERTY(Transient) TObjectPtr<UTextBlock> DiscardLabel;
    UPROPERTY(Transient) TObjectPtr<UButton> ActionButton;
    UPROPERTY(Transient) TObjectPtr<UButton> DiscardButton;
    UPROPERTY(Transient) TObjectPtr<UProgressBar> Timer;
    TArray<FName> VisiblePlans;
    int32 SeenPlanRevision=INDEX_NONE;
    UPROPERTY(Transient) TObjectPtr<UComboBoxString> RecipeChoice;
    // Reused on data changes; the widget tree owns these children.
    struct FMaterialRow
    {
        TWeakObjectPtr<UTextBlock> Name,Owned,Separator,Required,State;
        TWeakObjectPtr<UHorizontalBox> Amount;
    };
    TArray<FMaterialRow> MaterialRows;
    TWeakObjectPtr<UGridPanel> MaterialGrid;
    TArray<TWeakObjectPtr<UGridSlot>> MaterialCellSlots;
    TWeakObjectPtr<UTextBlock> MaterialQuantityHeader,MaterialSource;
    // Cold Steel V2 visual unification (2026-12-25): appended cleanly.
    UPROPERTY(Transient) TObjectPtr<UColdSteelWorkbenchChrome> Chrome;
    UPROPERTY(Transient) TObjectPtr<UBorder> TintSurface;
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
    UPROPERTY(Transient) TObjectPtr<UGridPanel> CoreChipsBox;
    UPROPERTY(Transient) TObjectPtr<UGridPanel> LeatherChipsBox;
    UPROPERTY(Transient) TObjectPtr<UColdSteelWorkbenchStatBar> MasteryBar;
    UPROPERTY(Transient) TObjectPtr<USizeBox> MasteryBarSize;
    UPROPERTY(Transient) TArray<TObjectPtr<UColdSteelWoodChipProxy>> ChipProxies;
    struct FWoodChip
    {
        TWeakObjectPtr<UButton> Button;
        TWeakObjectPtr<USizeBox> BoxSize;
        TWeakObjectPtr<UBorder> IconFrame;
        TWeakObjectPtr<USizeBox> IconSize;
        TWeakObjectPtr<UImage> Icon;
        TWeakObjectPtr<UTextBlock> Name, Bonus, Stock;
        FName ItemId;
        double BonusVal = 0.0;
    };
    TArray<FWoodChip> CoreChips;
    TArray<FWoodChip> LeatherChips;
    TArray<ColdSteelWorkbenchTheme::FSectionDivider> Dividers;
    TArray<ColdSteelWorkbenchTheme::FInsetFrame> InsetFrames;
    bool bRulesExpanded = false;
    bool bLastInTownSupply = false;
    bool bSupplyInit = false;
};
