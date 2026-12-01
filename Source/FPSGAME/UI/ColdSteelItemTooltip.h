#pragma once
#include "CoreMinimal.h"
#include "Blueprint/UserWidget.h"
#include "ColdSteelItemTooltipData.h"
#include "ColdSteelItemTooltip.generated.h"
class USizeBox;
class UScrollBox;
class UHorizontalBox;
class UButton;
class UTextBlock;
class UTexture2D;
class UVerticalBox;
class UColdSteelStatusModel;
/** One read-only inspector shared by inventory, equipment and warehouse. */
UCLASS()
class FPSGAME_API UColdSteelItemTooltip : public UUserWidget
{
    GENERATED_BODY()
public:
    explicit UColdSteelItemTooltip(const FObjectInitializer& ObjectInitializer);
    void ShowItem(const FString& Id,FVector2D Anchor,bool Pin,UWidget* Source,const FColdSteelItemTooltipPreview* Preview=nullptr);
    void Hide(bool Force=false);
    bool IsPinned()const{return bPinned&&IsVisible();}
    const FString& ItemId()const{return InstanceId;}
    const FColdSteelTooltipContent& Content()const{return Presentation;}
    FVector2D Extent()const{return Size;}
    bool HasHorizontalOverflow()const{return bHorizontalOverflow;}
    bool HasVerticalOverflow()const{return bVerticalOverflow;}
    void ScrollToSideCards();
    UFUNCTION() void OpenCombatParameters();
protected:
    virtual void NativeOnInitialized()override;
    virtual void NativeConstruct()override;
    virtual void NativeDestruct()override;
    virtual void NativeTick(const FGeometry&,float)override;
    virtual FReply NativeOnPreviewKeyDown(const FGeometry&,const FKeyEvent&)override;
    virtual FReply NativeOnKeyDown(const FGeometry&,const FKeyEvent&)override;
private:
    friend class UColdSteelHUDWidget;
    UPROPERTY() TObjectPtr<UColdSteelStatusModel> Model;
    UPROPERTY() TObjectPtr<USizeBox> Frame;
    UPROPERTY() TObjectPtr<class UBorder> Surface;
    UPROPERTY() TObjectPtr<class UBorder> Shadow;
    UPROPERTY() TObjectPtr<UVerticalBox> RootColumn;
    UPROPERTY() TObjectPtr<UVerticalBox> Header;
    UPROPERTY() TObjectPtr<USizeBox> BodyHeight;
    UPROPERTY() TObjectPtr<UScrollBox> Vertical;
    UPROPERTY() TObjectPtr<UHorizontalBox> Cards;
    UPROPERTY() TObjectPtr<UButton> Close;
    UPROPERTY() TObjectPtr<UTextBlock> TitleText;
    UPROPERTY() TObjectPtr<UTextBlock> MetaText;
    UPROPERTY() TObjectPtr<UTextBlock> EnhancementText;
    UPROPERTY() TObjectPtr<UWidget> EnhancementTarget;
    UPROPERTY() TObjectPtr<UTexture2D> EffectArrowAtlas;
    UPROPERTY() TObjectPtr<UTextBlock> LocationText;
    UPROPERTY() TObjectPtr<UTextBlock> ScopeText;
    UPROPERTY() TObjectPtr<UTextBlock> FooterText;
    UPROPERTY() TObjectPtr<class UBorder> FooterFrame;
    UPROPERTY() TObjectPtr<UTextBlock> ComparisonText;
    UPROPERTY() TObjectPtr<UTextBlock> MissingIcon;
    UPROPERTY() TObjectPtr<class UImage> Icon;
    UPROPERTY() TObjectPtr<class UProgressBar> FoodProgressBar;
    UPROPERTY() TObjectPtr<class UColdSteelWeaponIcons> WeaponIcons;
    UPROPERTY() TMap<FString,TObjectPtr<class UTexture2D>> TextureCache;
    UPROPERTY() TMap<FString,TObjectPtr<class UExpandableArea>> Sections;
    UPROPERTY() TMap<FString,TObjectPtr<class UColdSteelDisclosureIndicator>> Disclosures;
    enum class EDetailPage : uint8 { Overview, Parameters, Lore };
    float PageScrollPixels[3]={};
    FString ReadingItemId, ReadingDrawerKey;
    enum class EValueFormat : uint8 { Plain, Parameter, CompactParameter, Formula };
    // Temporary lookup while constructing a page. Persistent bindings use indices, never model pointers.
    TMap<const FColdSteelTooltipRow*,FIntPoint> BuildingRows;
    TWeakObjectPtr<UTextBlock> DetailSetProgress;
    EDetailPage DetailPage=EDetailPage::Overview;
    UPROPERTY() TObjectPtr<UVerticalBox> DetailBody;
    UPROPERTY() TArray<TObjectPtr<UButton>> DetailTabs;
    UPROPERTY() TArray<TObjectPtr<UTextBlock>> TabTitles;
    UPROPERTY() TArray<TObjectPtr<class UBorder>> TabUnderlines;
    TWeakObjectPtr<UWidget> ReturnFocus;
    FDelegateHandle ChangedHandle,IconHandle;
    FColdSteelTooltipContent Presentation;
    TOptional<FColdSteelItemTooltipPreview> PreviewInstance;
    FString InstanceId,Signature,IconKey;
    FVector2D At,Size,LastViewport,PlacedAt;
    float Scale=1;
    float WidthPixels=520,SettleSeconds=0;
    float FoodRefreshSeconds=0;
    TMap<FString,bool> Expanded;
    struct FRowView
    {
        int32 Card=0,Row=0,Tone=0;
        TWeakObjectPtr<UTextBlock> Label,Value;
        float Pixels=14.f;
        bool bCompact=false,bMetric=false,bSummaryTone=false;
        EValueFormat Format=EValueFormat::Plain;
    };
    TArray<FRowView> RowViews;
    bool bPinned=false,bHorizontalOverflow=false,bVerticalOverflow=false;
    bool bPlacementLocked=false,bStartDisclosureIntro=false;
    void Refresh();
    void ProfileChanged();
    const FColdSteelItem* DisplayedItem() const;
    void BuildCards();
    void BuildStandardBody(UVerticalBox* Body);
    void AddLifetimeBar(UVerticalBox* Body);
    void BuildDetailTabs();
    void SelectDetailPage(EDetailPage Page);
    void BuildDetailPage();
    void BindDetailValue(const FColdSteelTooltipRow& Row,UTextBlock* Text,EValueFormat Format=EValueFormat::Plain);
    bool CanPatchDetailValues(const FColdSteelTooltipContent& Next) const;
    static FString DetailDisplay(const FColdSteelTooltipRow& Row,EValueFormat Format);
    void BuildDetailOverview();
    TArray<const FColdSteelTooltipRow*> OverviewMetrics() const;
    static TArray<const FColdSteelTooltipRow*> OverviewEffects(const FColdSteelTooltipCard& Card);
    static int32 HiddenEffectCount(const FColdSteelTooltipCard& Card,const TArray<const FColdSteelTooltipRow*>& Visible);
    FReply OpenEffectDetails(FString SectionKey);
    void BuildDetailParameters();
    UVerticalBox* DetailGroup(UVerticalBox* Parent,const FString& Title,bool Drawer,const FString& Key,UWidget* EndAction=nullptr);
    void DetailValue(UVerticalBox* Column,const FColdSteelTooltipRow& Row,float Width,const FString* LabelOverride=nullptr,bool Compact=false,bool Active=true);
    void RefreshTabStyle();
    UFUNCTION() void OpenEquipmentOverview();
    UFUNCTION() void OpenEquipmentLore();
    void FitAndPlace(bool RevealMain);
    UTextBlock* Text(const FString&,float,const FLinearColor&,bool bHeading=false);
    UWidget* AddRow(UVerticalBox*,const FColdSteelTooltipRow&,int32 Card,int32 Row,bool Compact=false);
    UWidget* WithEffectArrow(UTextBlock* Value,const FColdSteelTooltipRow& Row,float AvailableWidth);
    void AddRule(UVerticalBox*,float Top=10.f,float Bottom=10.f,bool Dashed=false,bool Dark=false);
    void AddCoreGrid(UVerticalBox*);
    /** 套装进度与凑齐后属性：接在核心数值下面，非套装件不渲染。 */
    void AddSetBlock(UVerticalBox*);
    void AddDetails(UVerticalBox*);
    class UExpandableArea* AddSection(UVerticalBox*,const FString& Key,const FString& Title,bool Open,const FString& Note=FString());
    void UpdateRows(const FColdSteelTooltipContent* Previous=nullptr);
    void RefreshIcon();
    void OnWeaponIconReady(const FString& Recipe);
    FString StructureSignature()const;
    float InnerWidth()const;
    static const FColdSteelTooltipRow& RowData(const FRowView&,const FColdSteelTooltipContent&);
    UFUNCTION() void ExpansionChanged(class UExpandableArea* Area,bool Open);
    UFUNCTION() void CloseClicked();
    UFUNCTION() void ShowEnhancementDetails();
};
