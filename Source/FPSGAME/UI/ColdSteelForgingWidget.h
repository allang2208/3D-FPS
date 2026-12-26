#pragma once
#include "CoreMinimal.h"
#include "Blueprint/UserWidget.h"
#include "ColdSteelWorkbenchTheme.h"
#include "Components/ComboBoxString.h"
#include "ColdSteelForgingWidget.generated.h"
class UColdSteelHUDWidget;
class UColdSteelStatusModel;
class UColdSteelForgingSystem;
class UColdSteelForgeBoard;
class UColdSteelGunRecipeOptionWidget;
class UDevelopmentItemPicker;
class UBackgroundBlur;
class UBorder;
class UButton;
class UTextBlock;
class UWrapBox;
class USizeBox;
class UProgressBar;
class UTexture2D;
class AVoxelBuildWorld;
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
class UColdSteelForgingWidget;
struct FColdSteelForgeMetal;

UCLASS()
class UColdSteelForgeChipProxy : public UObject
{
    GENERATED_BODY()
public:
    TWeakObjectPtr<UColdSteelForgingWidget> Panel;
    int32 Index = 0;
    UFUNCTION() void Clicked();
};

UCLASS()
class FPSGAME_API UColdSteelForgingWidget : public UUserWidget
{
    GENERATED_BODY()
public:
    void Configure(UColdSteelHUDWidget* Owner);
    void SetStation(AVoxelBuildWorld* InWorld,FIntVector InCell);
    void SetInputReady(bool bReady);
    void ShowEntryError(const FString& Reason);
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
    UFUNCTION() void HandleSmelting();
    UFUNCTION() void HandleRecipeSelected(const FString& RecipeId);
    UFUNCTION() void HandleMetalSelected(FString Option,ESelectInfo::Type SelectionType);
    UFUNCTION() UWidget* GenerateRecipeOption(FString Option);
    void HandleMetalChipClicked(int32 Index);
    friend class UColdSteelForgeChipProxy;
    void RebuildMetalChips(const TArray<FColdSteelForgeMetal>& Choices, bool bQuantities);
    void UpdateMetalChipStates(const TArray<FColdSteelForgeMetal>& Choices, bool bQuantities, bool bEnabled);
    UTextBlock* Text(const FString& Caption,float Pixels,bool bNumeric=false,bool bMedium=false);
    UButton* Button(const FString& Caption,UTextBlock*& Label);
    UVerticalBox* Card(UVerticalBox* Parent);
    void Space(UVerticalBoxSlot* Slot,FMargin Padding);
    void Refresh();
    void UpdateScale();
    void LoadMold();
    void RefreshProductPreview();
    void AddMaterialCell(UWidget* Widget,int32 Row,int32 Column);
    void EnsureMaterialRows(int32 Count);
    FName SelectedRecipe;
    FName SelectedMetal=TEXT("ironIngot");
    FName LastOrdinaryMetal=TEXT("ironIngot");
    FName LastQuantityChoice=NAME_None;
    bool bShowingQuantities=false;
    UPROPERTY(Transient) TObjectPtr<UTextBlock> MetalCaption;
    FString SelectedMetalName;
    TWeakObjectPtr<AVoxelBuildWorld> World;
    FIntVector Cell=FIntVector::ZeroValue;
    FDelegateHandle ChangedHandle;
    float Scale=0,RefreshClock=0,BoardHeight=0;
    bool bInputReady=false,bMaterialsDirty=true,bCanStart=false,bCanDiscard=false;
    FString Notice,LoadedMold,StartReason;
    bool bEntryError=false;
    struct FLabel {TWeakObjectPtr<UTextBlock> Widget;float Pixels;bool Numeric,Medium;};
    TArray<FLabel> Labels;
    // Slate owns the option's SObjectWidget; this cache only updates visible rows for DPI changes.
    TArray<TWeakObjectPtr<UColdSteelGunRecipeOptionWidget>> RecipeOptionWidgets;
    TArray<TWeakObjectPtr<UButton>> Buttons;
    TArray<TWeakObjectPtr<USizeBox>> ButtonSizes;
    TArray<TWeakObjectPtr<UBorder>> Cards;
    struct FRowSpacing {TWeakObjectPtr<UVerticalBoxSlot> Slot;FMargin Padding;};
    TArray<FRowSpacing> RowSpacings;
    UPROPERTY(Transient) TObjectPtr<UColdSteelHUDWidget> HUD;
    UPROPERTY(Transient) TObjectPtr<UColdSteelStatusModel> Model;
    UPROPERTY(Transient) TObjectPtr<UColdSteelForgingSystem> System;
    UPROPERTY(Transient) TObjectPtr<UColdSteelForgeBoard> Board;
    UPROPERTY(Transient) TObjectPtr<UTexture2D> MoldTexture;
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
    UPROPERTY(Transient) TObjectPtr<UHorizontalBoxSlot> SecondaryActionSlot;
    UPROPERTY(Transient) TObjectPtr<UHorizontalBoxSlot> DiscardActionSlot;
    UPROPERTY(Transient) TObjectPtr<UTextBlock> RecipeTitle;
    UPROPERTY(Transient) TObjectPtr<UTextBlock> Materials;
    UPROPERTY(Transient) TObjectPtr<UTextBlock> Stage;
    UPROPERTY(Transient) TObjectPtr<UTextBlock> Stats;
    UPROPERTY(Transient) TObjectPtr<UWrapBox> ResultMetrics;
    UPROPERTY(Transient) TObjectPtr<UTextBlock> ScoreValue;
    UPROPERTY(Transient) TObjectPtr<UTextBlock> StatLegend;
    UPROPERTY(Transient) TObjectPtr<UTextBlock> BonusBreakdown;
    UPROPERTY(Transient) TObjectPtr<UWrapBox> BonusBreakdownRow;
    UPROPERTY(Transient) TObjectPtr<UTextBlock> DamageBonusValue;
    UPROPERTY(Transient) TObjectPtr<UTextBlock> MaterialBonusValue;
    UPROPERTY(Transient) TObjectPtr<UTextBlock> HitBonusValue;
    UPROPERTY(Transient) TObjectPtr<UTextBlock> RefundPreview;
    UPROPERTY(Transient) TObjectPtr<UTextBlock> Status;
    TWeakObjectPtr<UTextBlock> SmithLessonHint;
    UPROPERTY(Transient) TObjectPtr<UTextBlock> ActionLabel;
    UPROPERTY(Transient) TObjectPtr<UButton> ActionButton;
    UPROPERTY(Transient) TObjectPtr<UButton> DiscardButton;
    UPROPERTY(Transient) TObjectPtr<UButton> SmeltingButton;
    UPROPERTY(Transient) TObjectPtr<UProgressBar> Timer;
    TArray<FName> VisiblePlans;
    int32 SeenPlanRevision=INDEX_NONE;
    UPROPERTY(Transient) TObjectPtr<UDevelopmentItemPicker> RecipeChoice;
    UPROPERTY(Transient) TObjectPtr<UComboBoxString> MetalChoice;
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
    UPROPERTY(Transient) TObjectPtr<UGridPanel> MetalChipsBox;
    UPROPERTY(Transient) TObjectPtr<UColdSteelWorkbenchStatBar> MasteryBar;
    UPROPERTY(Transient) TObjectPtr<USizeBox> MasteryBarSize;
    UPROPERTY(Transient) TArray<TObjectPtr<UColdSteelForgeChipProxy>> MetalChipProxies;
    struct FMetalChip
    {
        TWeakObjectPtr<UButton> Button;
        TWeakObjectPtr<USizeBox> BoxSize;
        TWeakObjectPtr<UBorder> IconFrame;
        TWeakObjectPtr<USizeBox> IconSize;
        TWeakObjectPtr<UImage> Icon;
        TWeakObjectPtr<UTextBlock> Name, Bonus, Stock;
    };
    TArray<FMetalChip> MetalChips;
    TArray<ColdSteelWorkbenchTheme::FSectionDivider> Dividers;
    TArray<ColdSteelWorkbenchTheme::FInsetFrame> InsetFrames;
    bool bRulesExpanded = false;
    bool bLastInTownSupply = false;
    bool bSupplyInit = false;
};
