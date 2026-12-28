#pragma once

#include "CoreMinimal.h"
#include "Blueprint/UserWidget.h"
#include "ColdSteelPreviewScene.h"
#include "Engine/TimerHandle.h"
#include "Styling/SlateBrush.h"
#include "Styling/SlateTypes.h"
#include "../Building/CookingManualView.h"
#include "ColdSteelCookingBookWidget.generated.h"

class UTextBlock;
class UImage;
class UVerticalBox;
class UCookingManualComponent;
class UColdSteelCookingSystem;
class UColdSteelStatusModel;
class USceneCaptureComponent2D;
class UDirectionalLightComponent;
class UTextureRenderTarget2D;
class UMaterialInstanceDynamic;
class USoundBase;
class UTexture2D;
class SButton;
class STextBlock;
class SBorder;
class SImage;
struct FStreamableHandle;

/**
 * Offscreen 2048x1536 dynamic parchment spread renderer for the 3D Cooking Manual.
 * Uses SIL OFL 1.1 LXGW WenKai handwritten font + Spellbook-style sepia etchings over T_CookingManual_Paper.
 */
UCLASS()
class FPSGAME_API UColdSteelCookingBookWidget : public UUserWidget
{
    GENERATED_BODY()
public:
    void Configure(const FCookingManualView& View);

protected:
    virtual void NativeOnInitialized() override;

private:
    friend class UCookingManualFlowAuditCommandlet;
    void BuildContentsSpread(const FCookingManualView& View);
    void BuildRecipeSpread(const FCookingManualView& View);
    UTexture2D* LoadFallbackIcon(const FString& Def, UColdSteelStatusModel* Model);

    UPROPERTY(Transient) TObjectPtr<UImage> PaperBackground;
    UPROPERTY(Transient) TObjectPtr<UVerticalBox> LeftPage;
    UPROPERTY(Transient) TObjectPtr<UVerticalBox> RightPage;
    UPROPERTY(Transient) TMap<FString, TObjectPtr<UTexture2D>> FallbackIconCache;
};

/**
 * Fullscreen interactive 3D Cooking Manual flipbook reader overlay.
 * Features:
 * - Bespoke 2K caramel-chestnut leather cover, gold-leaf crest, hammered copper-bronze corner caps & clasps
 * - Interactive woven herringbone silk bookmarks (目录 Bordeaux / 末页 Olive) with smooth hover lift
 * - Clickable Table of Contents directory & physical mouse-drag/click 3D curling page turns
 * - Inline「照此菜谱起锅」action to select the current recipe and switch directly into tabletop cooking!
 */
UCLASS()
class FPSGAME_API UColdSteelCookingBookPreviewWidget : public UUserWidget
{
    GENERATED_BODY()
public:
    UColdSteelCookingBookPreviewWidget(const FObjectInitializer& Initializer);
    virtual ~UColdSteelCookingBookPreviewWidget() override;

    void Configure(UColdSteelCookingSystem* InCooking, UColdSteelStatusModel* InModel, FName InitialRecipeId = NAME_None, bool bInAllowStartCooking = true);
    void RefreshPantryState();
    void Flip(int32 Direction);
    void TurnToContents();
    void TurnToLast();
    void ReleasePreview(bool Final = true);
    void CancelInteraction();
    bool IsReaderOpen() const { return !bClosed; }
    bool HandleCloseShortcut(const FKey& Key, bool bRepeat);
    bool GetActiveHoverRect(const FVector2D& HostSize, FVector2D& OutMin, FVector2D& OutMax, bool& bOutIsBookmark) const;

    DECLARE_DELEGATE_OneParam(FOnCookRecipeRequested, FName);
    DECLARE_DELEGATE(FOnReaderClosed);
    FOnCookRecipeRequested OnCookRecipeRequested;
    FOnReaderClosed OnReaderClosed;

protected:
    void ConfigurePrintedBook(TSharedRef<const FPrintedManual> Book);
    void ConfigurePrintedBook(TSharedRef<const FPrintedManual> Book, int32 StartSpread);
    int32 PrintedSpreadIndex() const { return RequestedPage; }
    bool CanReplacePrint() const;
    void RedrawPrintedSpread(uint32 Revision);
    virtual void NativeOnInitialized() override;
    virtual TSharedRef<SWidget> RebuildWidget() override;
    virtual void NativeTick(const FGeometry& Geometry, float Delta) override;
    virtual void NativeDestruct() override;
    virtual void BeginDestroy() override;
    virtual FReply NativeOnPreviewKeyDown(const FGeometry& G, const FKeyEvent& E) override;
    virtual FReply NativeOnMouseButtonDown(const FGeometry& G, const FPointerEvent& E) override;
    virtual FReply NativeOnMouseMove(const FGeometry& G, const FPointerEvent& E) override;
    virtual FReply NativeOnMouseButtonUp(const FGeometry& G, const FPointerEvent& E) override;
    virtual FReply NativeOnMouseWheel(const FGeometry& G, const FPointerEvent& E) override;
    virtual void NativeOnMouseCaptureLost(const FCaptureLostEvent& E) override;
    virtual void NativeOnMouseLeave(const FPointerEvent& E) override;

private:
    friend class UCookingManualFlowAuditCommandlet;
    void StartPreview();
    FString ReaderTitle() const;
    void Loaded();
    void ReleaseCachedPreview();
    void FrameBook();
    void ResizeCapture(const FGeometry& Geometry);
    FVector BookPoint(const FGeometry& G, const FVector2D& Screen, float PlaneZ) const;
    FVector2D ProjectBookPoint(const FVector& WorldPt, const FVector2D& HostSize) const;
    int32 BookmarkAt(const FVector& Point) const;
    int32 ContentsRowAt(const FVector& Point, int32* OutTargetSpread = nullptr) const;
    int32 ContentsAt(const FVector& Point) const;
    FCookingManualView ReaderView(int32 Page) const;
    void RebuildIndexEntries();
    void OnModelChanged();
    void UpdatePointerHover(const FGeometry& Geometry, const FVector2D& ScreenPosition);
    void BeginReaderDrag();
    void UpdateBookmarks();
    void UpdateActionStrip();
    void PageSound(bool Commit);
    void TurnTo(int32 Page);
    FGeometry BookImageGeometry(const FGeometry& WidgetGeo) const;

    FReply OnCookThisRecipeClicked();
    FReply OnCloseClicked();

    TWeakObjectPtr<UColdSteelCookingSystem> Cooking;
    TWeakObjectPtr<UColdSteelStatusModel> Model;
    FDelegateHandle ModelChangedHandle;

    UPROPERTY(Transient) TObjectPtr<UCookingManualComponent> Manual;
    UPROPERTY(Transient) TObjectPtr<UDirectionalLightComponent> StudioFill;
    UPROPERTY(Transient) TObjectPtr<USceneCaptureComponent2D> Capture;
    UPROPERTY(Transient) TObjectPtr<USceneCaptureComponent2D> Coverage;
    UPROPERTY(Transient) TObjectPtr<UTextureRenderTarget2D> Target;
    UPROPERTY(Transient) TObjectPtr<UTextureRenderTarget2D> Mask;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> Composite;
    UPROPERTY(Transient) TObjectPtr<USoundBase> PaperSound;
    TUniquePtr<FColdSteelPreviewScene> Studio;
    TSharedPtr<FStreamableHandle> Loading;
    FTimerHandle PreviewExpiry;

    // Slate UI overlays (full-height centered 3D book + stove-only floating bottom-right Cook button)
    float UiScale = 1.f;
    FSlateBrush BookBrush;
    FSlateBrush BackdropBrush;
    FButtonStyle GoldBtnStyle;
    TSharedPtr<SWidget> BookHostWidget;
    TSharedPtr<SImage> BookSlateImage;
    TSharedPtr<STextBlock> LoadingSlateText;
    TSharedPtr<SButton> CookNowBtn;
    TSharedPtr<STextBlock> CookNowBtnText;
    TSharedPtr<SWidget> CookActionWrap;

    struct FReaderPage { int32 Chapter = INDEX_NONE; int32 Spread = 0; };
    TSharedPtr<const FPrintedManual> PrintedBook;
    TArray<FCookingRecipe> Chapters;
    TArray<FReaderPage> Contents;
    TArray<FCookingManualContentsEntry> IndexEntries;
    int32 RequestedPage = 0;
    float CaptureClock = 0.f, SettleRemaining = 0.f, LoadAge = 0.f;
    FVector ViewEye = FVector(0.0, 8.0, 85.0);
    float ViewWidth = 40.f;
    FIntPoint CaptureSize = FIntPoint(2220, 1650);
    bool bPrepared = false, bClosed = true, bReleased = false, bAllowStartCooking = true, bIncludeWarehouse = true;
    bool bPointerHeld = false, bDraggingPage = false;
    FVector2D PressPosition = FVector2D::ZeroVector;
    FVector2D PointerPosition = FVector2D::ZeroVector;
    double PressTime = 0.0, MotionTime = 0.0;
    float DragProgress = 0.f, DragVelocity = 0.f;
    int32 DragDirection = 0, PressedBookmark = INDEX_NONE, HoveredBookmark = INDEX_NONE, PressedEntry = INDEX_NONE, HoveredContentsRow = INDEX_NONE;
};
