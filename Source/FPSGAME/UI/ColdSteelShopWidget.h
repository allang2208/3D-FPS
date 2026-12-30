#pragma once
#include "CoreMinimal.h"
#include "Blueprint/UserWidget.h"
#include "Components/Button.h"
#include "Styling/SlateBrush.h"
#include "Styling/SlateTypes.h"
#include "ColdSteelShopCatalog.h"
#include "ColdSteelShopModel.h"
#include "ColdSteelShopWidget.generated.h"
class UColdSteelHUDWidget;
class UColdSteelShopWidget;
class UColdSteelWeaponIcons;
class UTextBlock;
class UEditableTextBox;
class UButton;
class UBorder;
class USizeBox;
class UHorizontalBox;

/** A view of shop stock / the sale selection using the backpack's spatial grid. */
UCLASS()
class UColdSteelShopGrid : public UUserWidget
{
    GENERATED_BODY()
public:
    void Configure(UColdSteelShopWidget* Owner, bool Sale);
    void SetItems(const TArray<FColdSteelShopSaleLine>& Items);
    void ResetPage();
    void TurnPage(int32 Direction, bool Wrap = false);
    void SelectKey(const FString& Key, bool Reveal);
    const FColdSteelShopSaleLine* SelectedLine(FString* Description = nullptr) const;
    int32 PageNumber() const { return Page + 1; }
    int32 PageCount() const { return PageRows.Num(); }
    int32 ItemCount() const { return Entries.Num(); }
protected:
    virtual void NativeOnInitialized() override;
    virtual void NativeConstruct() override;
    virtual void NativeDestruct() override;
    virtual void NativeTick(const FGeometry&, float) override;
    virtual int32 NativePaint(const FPaintArgs&, const FGeometry&, const FSlateRect&, FSlateWindowElementList&, int32, const FWidgetStyle&, bool) const override;
    virtual FReply NativeOnMouseButtonDown(const FGeometry&, const FPointerEvent&) override;
    virtual FReply NativeOnMouseButtonDoubleClick(const FGeometry&, const FPointerEvent&) override;
    virtual FReply NativeOnKeyDown(const FGeometry&, const FKeyEvent&) override;
    virtual FReply NativeOnMouseMove(const FGeometry&, const FPointerEvent&) override;
    virtual void NativeOnMouseLeave(const FPointerEvent&) override;
    virtual FReply NativeOnMouseWheel(const FGeometry&, const FPointerEvent&) override;
private:
    struct FEntry
    {
        FColdSteelShopSaleLine Line;
        FString Key, Name, Quality, Description;
        FString IconRecipe, CatalogIcon;
        int32 Page = 0, Cell = 0;
        bool bLearned = false;
    };
    void Pack();
    bool CanShowHover() const;
    void UpdateHover(const FGeometry& Geometry, FVector2D ScreenPosition, bool RefreshItem = false);
    void ClearHover();
    void ShowHoveredItem();
    void ShowItemDetails(const FColdSteelShopSaleLine& Line, FVector2D Anchor, bool Pinned);
    void PreparePageIcons();
    void OnIconReady(const FString& Recipe);
    void InvalidateGridPaint();
    int32 Hit(const FGeometry&, FVector2D Screen) const;
    void GridGeometry(FVector2D& Origin, float& Cell) const;
    UPROPERTY(Transient) TObjectPtr<UColdSteelShopWidget> Shop;
    UPROPERTY(Transient) TObjectPtr<UColdSteelWeaponIcons> WeaponIcons;
    UPROPERTY(Transient) TMap<FString,FSlateBrush> CatalogBrushes;
    FDelegateHandle IconHandle;
    TArray<FEntry> Entries;
    TArray<int32> PageRows {1};
    FVector2D Size = FVector2D::ZeroVector;
    FVector2D TooltipAnchor = FVector2D::ZeroVector;
    FString HoveredKey;
    float HoverSeconds = 0.f;
    bool bTooltipShown = false;
    FString Selected;
    int32 Page = 0, Rows = 1, Hovered = INDEX_NONE;
    bool bSale = false;
    bool bForceRefresh = true;
};

UCLASS()
class FPSGAME_API UColdSteelShopWidget : public UUserWidget
{
    GENERATED_BODY()
public:
    void Configure(UColdSteelHUDWidget* Owner);
    UColdSteelHUDWidget* TooltipHUD() const { return HUD; }
    void Refresh();
    void ResetSession();
    bool AddToSale(const FString& Id);
    bool HandleItemDrop(class UColdSteelItemDrag* Drag, FVector2D Position);
    bool IsConfirming() const;
    bool ConfirmationContains(FVector2D Position) const;
    void CancelConfirmation();
    UColdSteelShopModel* ShopModel() const { return Model; }
    FString BuyEmptyHint() const;
    void GridChanged(bool Sale, bool ResetQuantity = false);
    void ActivateGridItem(bool Sale);
protected:
    virtual void NativeOnInitialized() override;
    virtual void NativeConstruct() override;
    virtual void NativeDestruct() override;
    virtual TSharedRef<SWidget> RebuildWidget() override;
    virtual FReply NativeOnMouseWheel(const FGeometry&, const FPointerEvent&) override;
    virtual bool NativeOnDragOver(const FGeometry&, const FDragDropEvent&, UDragDropOperation*) override;
    virtual bool NativeOnDrop(const FGeometry&, const FDragDropEvent&, UDragDropOperation*) override;
private:
    UFUNCTION() void Close();
    UFUNCTION() void Clear();
    UFUNCTION() void RequestSell();
    UFUNCTION() void ConfirmSell();
    UFUNCTION() void CancelSell();
    UFUNCTION() void BuySelected();
    void BuildHorseMarket(class UVerticalBox* Body);
    void RefreshHorseMarket(const UColdSteelStatusModel& Status);
    UPROPERTY(Transient) TObjectPtr<class UNativeWidgetHost> HorseMarket;
    UFUNCTION() void RemoveSelected();
    UFUNCTION() void SaleQuantityCommitted(const FText& Text, ETextCommit::Type CommitMethod);
    UFUNCTION() void PreviousBuyPage();
    UFUNCTION() void NextBuyPage();
    UFUNCTION() void PreviousSalePage();
    UFUNCTION() void NextSalePage();
    UFUNCTION() void SelectCategoryEquipment();
    UFUNCTION() void SelectCategoryBlueprint();
    UFUNCTION() void SelectCategoryMaterial();
    UFUNCTION() void SelectCategoryConsumable();
    UFUNCTION() void SelectCategoryOther();
    void SelectBuyCategory(EColdSteelShopCategory Category, bool bUserAction);
    void RefreshCategoryTabs();
    UPROPERTY(Transient) TObjectPtr<UColdSteelHUDWidget> HUD;
    UPROPERTY(Transient) TObjectPtr<UColdSteelShopModel> Model;
    UPROPERTY(Transient) TObjectPtr<UTextBlock> ShopTitle;
    UPROPERTY(Transient) TObjectPtr<UTextBlock> SaleSectionTitle;
    UPROPERTY(Transient) TObjectPtr<UTextBlock> Balance;
    UPROPERTY(Transient) TObjectPtr<UTextBlock> Total;
    UPROPERTY(Transient) TObjectPtr<UTextBlock> Message;
    UPROPERTY(Transient) TObjectPtr<UButton> SellButton;
    UPROPERTY(Transient) TObjectPtr<UColdSteelShopGrid> BuyGrid;
    UPROPERTY(Transient) TObjectPtr<UColdSteelShopGrid> SaleGrid;
    UPROPERTY(Transient) TObjectPtr<UTextBlock> BuyInfo;
    UPROPERTY(Transient) TObjectPtr<UTextBlock> SaleInfo;
    UPROPERTY(Transient) TObjectPtr<UTextBlock> BuyPage;
    UPROPERTY(Transient) TObjectPtr<UTextBlock> SalePage;
    UPROPERTY(Transient) TObjectPtr<UEditableTextBox> BuyQuantity;
    UPROPERTY(Transient) TObjectPtr<UEditableTextBox> SaleQuantity;
    /** UE 5.8 UEditableTextBox::SetWidgetStyle 会直接传递 &InStyle 给 SEditableTextBox，需持久成员保活。 */
    UPROPERTY(Transient) FEditableTextBoxStyle QuantityStyle;
    UPROPERTY(Transient) TObjectPtr<UButton> BuyAction;
    UPROPERTY(Transient) TObjectPtr<UButton> SaleAction;
    UPROPERTY(Transient) TObjectPtr<UButton> BuyPrevious;
    UPROPERTY(Transient) TObjectPtr<UButton> BuyNext;
    UPROPERTY(Transient) TObjectPtr<UButton> SalePrevious;
    UPROPERTY(Transient) TObjectPtr<UButton> SaleNext;
    UPROPERTY(Transient) TObjectPtr<UBorder> BuyArea;
    UPROPERTY(Transient) TArray<TObjectPtr<UButton>> BuyCategoryButtons;
    UPROPERTY(Transient) TArray<TObjectPtr<UTextBlock>> BuyCategoryLabels;
    UPROPERTY(Transient) TObjectPtr<UBorder> SaleArea;
    UPROPERTY(Transient) TObjectPtr<USizeBox> SaleDivider;
    UPROPERTY(Transient) TObjectPtr<UHorizontalBox> SaleFooter;
    UPROPERTY(Transient) TObjectPtr<UBorder> Confirmation;
    UPROPERTY(Transient) TObjectPtr<USizeBox> ConfirmationCard;
    UPROPERTY(Transient) TObjectPtr<UTextBlock> ConfirmationSummary;
    UPROPERTY(Transient) TObjectPtr<UTextBlock> ConfirmationTotal;
    UPROPERTY(Transient) TObjectPtr<UButton> CancelButton;
    FDelegateHandle Changed;
    FColdSteelShopQuote PendingQuote;
    EColdSteelShopCategory ActiveBuyCategory = EColdSteelShopCategory::Equipment;
    bool bUserPickedBuyCategory = false;
    int32 BuyCategoryCounts[ColdSteelShopCatalog::CategoryCount] = {0, 0, 0, 0, 0};
};
