#pragma once

#include "CoreMinimal.h"
#include "Blueprint/UserWidget.h"
#include "Styling/SlateBrush.h"
#include "Styling/SlateTypes.h"
#include "../Building/CookingTabletopTypes.h"
#include "ColdSteelCookingWidget.generated.h"

class ACookingWorldView;
class UCookingWorkbenchVisualComponent;
class UColdSteelCookingSystem;
class UColdSteelCookingBookPreviewWidget;
class UColdSteelStatusModel;
class UTexture2D;
class SVerticalBox;
class STextBlock;
class SBorder;
class SBox;
class SButton;
class SImage;
class SOverlay;
class SCookingTempMeter;

/**
 * Cold-Steel Standard Physical 3D Tabletop Cooking UI (Right-Docked Blacksmith/Woodworking Drawer + Alchemy 3D Tabletop):
 * - Preview Drawer docked on the right edge (responsive 440–540px Blacksmith/Woodworking proportions, keeping the left
 *   stone stove & wok 100% unobstructed) with smooth Right->Left slide-in and Left->Right slide-out (`EaseSmooth`)!
 * - Frosted glass (`SBackgroundBlur` HitTestInvisible sibling + `ColdSteelUI::HUDGlassTint` + silver `Border` +
 *   restrained HitTestInvisible gold corner chrome `SColdSteelCookChrome`).
 * - Real 512px dish & seasoning/ingredient thumbnails + 3-column Blacksmith/Woodworking material status table.
 * - Full `Practice` (试火练习) zero-cost trial mode + real cook mode + cursor-following hover tooltip + Alt-Tab shutoff.
 */
UCLASS()
class FPSGAME_API UColdSteelCookingWidget : public UUserWidget
{
    GENERATED_BODY()
public:
    bool Configure(AActor* Station);
    void HandleSpaceLock();
    bool HandleCookKey(const FKey& Key);
    bool IsInTabletopMinigame() const;
    bool BeginAnimatedClose();
    bool ContainsManagement(FVector2D ScreenPosition) const;
    void RequestClose();
    void EndSession();
    void OpenCookingManual(FName InitialRecipeId = NAME_None);
    void CloseCookingManual();
    bool IsManualReaderOpen() const;

protected:
    virtual void NativeOnInitialized() override;
    virtual void NativeTick(const FGeometry& MyGeometry, float InDeltaTime) override;
    virtual TSharedRef<SWidget> RebuildWidget() override;
    virtual void ReleaseSlateResources(bool bReleaseChildren) override;
    virtual FReply NativeOnPreviewKeyDown(const FGeometry& InGeometry, const FKeyEvent& InKeyEvent) override;
    virtual FReply NativeOnMouseMove(const FGeometry& InGeometry, const FPointerEvent& InMouseEvent) override;
    virtual FReply NativeOnMouseButtonDown(const FGeometry& InGeometry, const FPointerEvent& InMouseEvent) override;
    virtual FReply NativeOnMouseWheel(const FGeometry& InGeometry, const FPointerEvent& InMouseEvent) override;

private:
    void OnModelChanged();
    void OnApplicationActivationChanged(bool bIsActive);
    const FSlateBrush* LoadItemIconBrush(const FString& Def);

    void UpdateDrawerAnimation(const FGeometry& MyGeometry, float DeltaTime);
    void ShowManagementInventory(bool bOpen);
    float GetBagDrawerProgress() const;
    void FinishCloseImmediately();
    bool IsDrawerInputReady() const;

    void RebuildRecipeList();
    void RebuildIngredientRows();
    void RebuildStepChecklist();
    void UpdateStepChecklistInPlace();
    void RebuildCuttingRows();
    void UpdateCuttingRowsInPlace();
    void RefreshUI();
    void RefreshChefCoachBanner();
    void UpdateTabletopHover();
    bool IsCursorOverHudCard() const;
    bool PointerRay(FVector& OutOrigin, FVector& OutDirection) const;
    FCookingTableHit TraceCurrentPointer() const;

    FReply OnFilterMethod(int32 FilterIdx);
    FReply OnSelectRecipe(FName RecipeId);
    FReply OnStartClicked(bool bPractice);
    FReply OnHeatClicked(int32 Level);
    FReply OnEnterCuttingBoardClicked();
    FReply OnExitCuttingBoardClicked();
    FReply OnTossOrStirClicked();
    FReply OnPlateClicked();
    FReply OnBackToPreviewClicked();
    FReply OnOpenManualClicked();
    FReply OnCloseClicked();
    void OnManualCookRecipeRequested(FName RecipeId);
    FString ItemDisplayName(const FString& Def) const;

    TWeakObjectPtr<AActor> Workbench;
    UPROPERTY(Transient) TObjectPtr<ACookingWorldView> WorldView;
    UPROPERTY(Transient) TObjectPtr<UCookingWorkbenchVisualComponent> TabletopVisual;
    UPROPERTY(Transient) TObjectPtr<UColdSteelCookingSystem> Cooking;
    UPROPERTY(Transient) TObjectPtr<UColdSteelStatusModel> Model;
    UPROPERTY(Transient) TObjectPtr<UColdSteelCookingBookPreviewWidget> ManualReader;
    UPROPERTY(Transient) TMap<FString, TObjectPtr<UTexture2D>> IconTextures;
    TMap<FString, TSharedPtr<FSlateBrush>> IconBrushes;

    FDelegateHandle ModelChangedHandle;
    FDelegateHandle AppActivationHandle;

    // Cached DPI-scaled Cold-Steel brushes & button styles
    float UiScale = 1.f;
    float DrawerWidthPx = 720.f;
    float DrawerMotion = 0.f; // 0 = tucked behind backpack left edge, 1 = emerged flush to left of backpack
    bool bClosingDrawer = false;
    bool bCloseAnimationDone = false;
    bool bStartingTabletop = false;
    bool bPendingPractice = false;

    FSlateBrush GlassPanelBrush;
    FSlateBrush TabletopHudBrush;
    FSlateBrush GlassFallbackBrush;
    FSlateBrush HeaderBarBrush;
    FSlateBrush FooterBarBrush;
    FSlateBrush CardBrush;
    FSlateBrush ChipBrush;
    FSlateBrush StepActiveBrush;
    FSlateBrush HoverCardBrush;
    FSlateBrush BadgeStirBrush;
    FSlateBrush BadgeStewBrush;
    FSlateBrush BadgeDangerBrush;
    FSlateBrush BadgeSuccessBrush;
    FSlateBrush DividerGoldBrush;
    FSlateBrush CraftBadgeBrush;
    FButtonStyle NormalBtnStyle;
    FButtonStyle SelectedBtnStyle;
    FButtonStyle PrimaryBtnStyle;
    FButtonStyle ReadyPlateBtnStyle;
    FButtonStyle CloseEscBtnStyle;

    // 1. Blacksmith/Woodworking-Style Backpack-Paired Preview Drawer (docked flush to Backpack left edge!)
    TSharedPtr<SBorder> PreviewDrawerHost;
    TSharedPtr<SBox> PreviewDrawerOuterBox;
    TSharedPtr<SBox> PreviewDrawerInnerBox;
    TSharedPtr<SButton> FilterBtns[3]; // 0=全部, 1=爆炒, 2=煮炖
    TSharedPtr<STextBlock> FilterBtnTexts[3];
    TSharedPtr<SVerticalBox> RecipeListBox;
    TSharedPtr<STextBlock> ChefHeaderText;
    TSharedPtr<SImage> DishHeroIcon;
    TSharedPtr<STextBlock> DishTitleText;
    TSharedPtr<SBorder> DishMethodBadgeBorder;
    TSharedPtr<STextBlock> DishMethodBadge;
    TSharedPtr<STextBlock> DishDescText;
    TSharedPtr<STextBlock> IngredientsHeaderText;
    TSharedPtr<SVerticalBox> IngredientsBox;
    TSharedPtr<STextBlock> BuffsText;
    TSharedPtr<SButton> StartCookBtn;
    TSharedPtr<STextBlock> StartCookBtnText;
    TSharedPtr<SButton> PracticeBtn;
    TSharedPtr<STextBlock> PreviewStatusText;

    // 2. Live 3D Tabletop HUD Overlay (Cold-Steel compliant frosted cards + cutting-board HUD + tooltip)
    TSharedPtr<SWidget> TabletopHudRoot;
    TSharedPtr<SWidget> StepCardBox;
    TSharedPtr<SWidget> TempCardBox;
    TSharedPtr<SWidget> BottomBarBox;
    TSharedPtr<SVerticalBox> StepListBox;
    TArray<TSharedPtr<SBorder>> StepRowBorders;
    TArray<TSharedPtr<SBorder>> StepRowRails;
    TArray<TSharedPtr<STextBlock>> StepRowTexts;
    TSharedPtr<STextBlock> LiveHeaderText;
    TSharedPtr<SBorder> LiveMethodPillBorder;
    TSharedPtr<STextBlock> LiveMethodPillText;
    TSharedPtr<STextBlock> RightCardTitleText;
    TSharedPtr<SBorder> RightCardBadgeBorder;
    TSharedPtr<STextBlock> RightCardBadgeText;
    TSharedPtr<SWidget> StoveTelemetryBox;
    TSharedPtr<SWidget> CuttingTelemetryBox;
    TSharedPtr<SVerticalBox> CuttingListBox;
    TArray<int32> CuttingRowInputIndices;
    TArray<TSharedPtr<STextBlock>> CuttingRowNameTexts;
    TArray<TSharedPtr<STextBlock>> CuttingRowCountTexts;
    TArray<TSharedPtr<STextBlock>> CuttingRowStateTexts;
    TSharedPtr<STextBlock> LiveTempValueText;
    TSharedPtr<STextBlock> LiveTempBandText;
    TSharedPtr<STextBlock> MetricDoneLabelText;
    TSharedPtr<STextBlock> MetricDoneValueText;
    TSharedPtr<STextBlock> MetricTechLabelText;
    TSharedPtr<STextBlock> MetricTechValueText;
    TSharedPtr<STextBlock> MetricScoreLabelText;
    TSharedPtr<STextBlock> MetricScoreValueText;
    TSharedPtr<SBorder> LiveScorchBox;
    TSharedPtr<STextBlock> LiveScorchText;
    TSharedPtr<SCookingTempMeter> TempMeter;
    TSharedPtr<SButton> HeatBtns[4];
    TSharedPtr<STextBlock> HeatBtnTexts[4];
    TSharedPtr<SBorder> BannerBadgeBorder;
    TSharedPtr<STextBlock> BannerBadgeText;
    TSharedPtr<STextBlock> LiveBannerText;
    TSharedPtr<SWidget> MainActionRow;
    TSharedPtr<SWidget> CuttingActionRow;
    TSharedPtr<SButton> ChopModeBtn;
    TSharedPtr<STextBlock> ChopModeBtnText;
    TSharedPtr<SButton> TossBtn;
    TSharedPtr<STextBlock> TossBtnText;
    TSharedPtr<SButton> PlateBtn;
    TSharedPtr<STextBlock> PlateBtnText;
    FName LastCuttingRecipeId;

    // 3. Completion Card (bottom centered over plated hero dish)
    TSharedPtr<SWidget> CompleteCardRoot;
    TSharedPtr<STextBlock> CompleteTitleText;
    TSharedPtr<STextBlock> CompleteDetailText;
    TSharedPtr<SButton> CookAgainBtn;
    TSharedPtr<STextBlock> CookAgainBtnText;

    // 4. Cursor-Following Golden Hover Tooltip
    TSharedPtr<SBorder> HoverPopupBox;
    TSharedPtr<STextBlock> HoverTitleText;
    TSharedPtr<STextBlock> HoverHintText;
    FVector2D HoverPopupOffset = FVector2D::ZeroVector;

    // 5. Chef Apprenticeship Live Tutorial Coaching Banner (styled identically to ColdSteelTutorialBanner)
    FSlateBrush ChefCoachCardBrush;
    FSlateBrush ChefCoachAccentBrush;
    TSharedPtr<SBox> ChefCoachPosBox;
    TSharedPtr<SBox> ChefCoachWidthBox;
    TSharedPtr<SBorder> ChefCoachCard;
    TSharedPtr<SBorder> ChefCoachAccent;
    TSharedPtr<STextBlock> ChefCoachBadgeText;
    TSharedPtr<STextBlock> ChefCoachHeadlineText;
    TSharedPtr<STextBlock> ChefCoachSublineText;
    TSharedPtr<STextBlock> ChefCoachKeysText;
    int32 LastChefCoachTone = -1;
    bool bLastChefCoachPreviewLayout = false;

    int32 MethodFilter = 0; // 0=All, 1=StirFry, 2=SimmerStew
    FVector2D PointerScreen = FVector2D::ZeroVector;
    bool bHasPointer = false;
    bool bRecipeListDirty = true;
    FName LastStepRecipeId;
    FName LastIngredientsRecipeId;
    int32 LastAppliedHeat = -1;
    float RefreshAccum = 0.f;
    bool bClosed = false;
};
