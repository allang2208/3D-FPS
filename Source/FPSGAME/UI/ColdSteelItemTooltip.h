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
class SColdSteelShowcaseIcon;
class SColdSteelStatBar;
/** One read-only inspector shared by inventory, equipment and warehouse (Scheme B V2 Tactical Dossier). */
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
    UPROPERTY() TObjectPtr<UWidget> FormulaAnchor;
    UPROPERTY() TObjectPtr<UWidget> ParamsAnchor;
    UPROPERTY() TObjectPtr<UTexture2D> EffectArrowAtlas;
    UPROPERTY() TObjectPtr<UTextBlock> LocationText;
    UPROPERTY() TObjectPtr<UTextBlock> ScopeText;
    UPROPERTY() TObjectPtr<UTextBlock> FooterText;
    UPROPERTY() TObjectPtr<UTextBlock> FooterRightText;
    UPROPERTY() TObjectPtr<class UBorder> FooterFrame;
    UPROPERTY() TObjectPtr<UTextBlock> ComparisonText;
    UPROPERTY() TObjectPtr<UTextBlock> MissingIcon;
    UPROPERTY() TObjectPtr<class UImage> Icon;
    UPROPERTY() TObjectPtr<class UProgressBar> FoodProgressBar;
    UPROPERTY() TObjectPtr<class UColdSteelWeaponIcons> WeaponIcons;
    UPROPERTY() TMap<FString,TObjectPtr<class UTexture2D>> TextureCache;
    UPROPERTY() TMap<FString,TObjectPtr<class UExpandableArea>> Sections;
    UPROPERTY() TMap<FString,TObjectPtr<class UColdSteelDisclosureIndicator>> Disclosures;
    TSharedPtr<SColdSteelShowcaseIcon> ShowcaseIcon;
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
    float WidthPixels=408,SettleSeconds=0;
    float FoodRefreshSeconds=0;
    TMap<FString,bool> Expanded;
    struct FRowView
    {
        int32 Card=0,Row=0,Tone=0;
        TWeakObjectPtr<UTextBlock> Label,Value,DeltaText;
        TWeakPtr<SColdSteelStatBar> StatBar;
        float Pixels=14.f;
        bool bCompact=false,bMetric=false,bSummaryTone=false;
        EValueFormat Format=EValueFormat::Plain;
    };
    TArray<FRowView> RowViews;
    bool bPinned=false,bHorizontalOverflow=false,bVerticalOverflow=false;
    bool bPlacementLocked=false,bStartDisclosureIntro=false;
    bool bEnchantDetailsExpanded=false;
    void Refresh();
    void ProfileChanged();
    const FColdSteelItem* DisplayedItem() const;
    float DesiredTooltipWidth(float ViewportPixelsX) const;
    bool UsesSplitWingLayout() const;
    FLinearColor SpineColor() const;
    void BuildCards();
    void BuildStandardBody(UVerticalBox* Body);
    void BuildPinnedDossier(UVerticalBox* Body);
    void BuildDossierLeftWing(UVerticalBox* Left,float LeftWidth);
    void BuildDossierRightWing(UVerticalBox* Right,float RightWidth);
    void BuildDossierDetailedAndFormula(UVerticalBox* Left,float LeftWidth);
    UWidget* MakePill(const FString& Label,const FLinearColor& Bg,const FLinearColor& Outline,const FLinearColor& TextCol,float FontPx=11.f);
    UWidget* MakeSectionBadge(int32 Number,const FString& Title,const FString& RightNote=FString());
    UWidget* AddStatBarRow(UVerticalBox* Parent,const FColdSteelTooltipRow& Row,int32 CardIdx,int32 RowIdx,float AvailWidth,bool bNarrow);
    void AddHighlightStrip(UVerticalBox* Parent,const FColdSteelTooltipHighlight& Highlight,float AvailWidth);
    void AddModificationSummaryCard(UVerticalBox* Parent,float AvailWidth);
    void AddShieldPreviewCard(UVerticalBox* Parent,float AvailWidth);
    void AddLifetimeBar(UVerticalBox* Body);
    void BindDetailValue(const FColdSteelTooltipRow& Row,UTextBlock* Text,EValueFormat Format=EValueFormat::Plain);
    bool CanPatchDetailValues(const FColdSteelTooltipContent& Next) const;
    static FString DetailDisplay(const FColdSteelTooltipRow& Row,EValueFormat Format);
    static FString TypesetFormulaText(const FString& Source);
    void FitAndPlace(bool RevealMain);
    UTextBlock* Text(const FString&,float,const FLinearColor&,bool bHeading=false);
    UTextBlock* MonoText(const FString&,float,const FLinearColor&,bool bBold=false);
    UWidget* AddRow(UVerticalBox*,const FColdSteelTooltipRow&,int32 Card,int32 Row,bool Compact=false,float CustomWidth=-1.f);
    UWidget* WithEffectArrow(UTextBlock* Value,const FColdSteelTooltipRow& Row,float AvailableWidth);
    void AddRule(UVerticalBox*,float Top=10.f,float Bottom=10.f,bool Dashed=false,bool Dark=false);
    void AddCoreGrid(UVerticalBox*,float CustomWidth=-1.f,bool bShowHeader=true);
    /** 套装进度与凑齐后属性：接在核心数值下面，非套装件不渲染。 */
    void AddSetBlock(UVerticalBox*,float CustomWidth=-1.f);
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
    UFUNCTION() void ToggleEnchantDetails();
};
