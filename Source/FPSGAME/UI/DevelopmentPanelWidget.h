#pragma once
#include "WeatherControlWidget.h"
#include "ColdSteelStatusModel.h"
#include "FPSPerformanceMetrics.h"
#include "Components/ComboBoxString.h"
#include "../Development/DevelopmentTuningSubsystem.h"
#include "DevelopmentPanelWidget.generated.h"

class UDevelopmentSpawnComponent;
class UDevelopmentItemPicker;
class UColdSteelHUDWidget;
class AFPSWeatherManager;
class UWidgetSwitcher;
class USpinBox;
class UEditableTextBox;
class UCanvasPanelSlot;
class USizeBox;
class UBorder;
class UBackgroundBlur;
class UGridPanel;
class UHorizontalBox;
class UButton;
class UTextBlock;
class UUserWidget;
class UProgressBar;

/** Unified developer shell for session tuning, weather and monster spawning. */
UCLASS()
class FPSGAME_API UDevelopmentPanelWidget : public UWeatherControlWidget
{
    GENERATED_BODY()
public:
    virtual void SetPanelOpen(bool bOpen) override;
protected:
    virtual void NativeOnInitialized() override;
    virtual void NativeConstruct() override;
    virtual void NativeDestruct() override;
    virtual void NativeTick(const FGeometry& Geometry, float DeltaSeconds) override;
    virtual FReply NativeOnKeyDown(const FGeometry& Geometry, const FKeyEvent& Event) override;
    virtual void RefreshStatus() override;
private:
    TSharedPtr<struct FStreamableHandle> LordPreviewLoad;
    FName LordPreviewId;
    UDevelopmentSpawnComponent* ResolveSpawner() const;
    UColdSteelStatusModel* ResolveModel() const;
    UColdSteelHUDWidget* ResolveHUD() const;
    void PopulateSpawnChoices();
    void PopulateItems();
    void ApplyItemFilter(bool bAutoSelectBest);
    void PopulateSkills();
    void SetPage(int32 Index);
    void UpdateLayout();
    void TickDrawer(float Delta);
    void StyleChoice(UComboBoxString* Combo, float Scale);
    void StyleCount(USpinBox* Spin, float Scale);
    void StyleSearchBox(UEditableTextBox* Input, float Scale);
    void BuildTuningPage(UVerticalBox* Page);
    void UpdateTuningLayout(float ContentWidth, float Scale);
    void BuildFeatureRows(UVerticalBox* Page);
    void UpdateFeatureLayout(float ContentWidth, float Scale);
    /** 性能监测页：帧预算 + 组件开销排行。 */
    void BuildPerformancePage(UVerticalBox* Page);
    void RefreshPerformance(float Delta);
    void RefreshPerformanceDiagnostics();
    void RefreshPerformanceLighting();
    void SetPerformancePaused(bool bPaused);
    void UpdatePerformanceLayout(float Scale);
    /** 排行列表里的一行。控件弱引用，页面重建时自然失效。 */
    struct FPerformanceRow
    {
        /** 整行的容器，用于隐藏多余的预留行。 */
        TWeakObjectPtr<UBorder> Card;
        /** Relative complexity, not measured time. */
        TWeakObjectPtr<UProgressBar> Bar;
        TWeakObjectPtr<UTextBlock> Rank;
        TWeakObjectPtr<UTextBlock> Label;
        TWeakObjectPtr<UTextBlock> Numbers;
        TWeakObjectPtr<UTextBlock> Detail;
        TWeakObjectPtr<UTextBlock> Share;
    };
    void RefreshTuning();
    void RefreshBodyTypeButton();
    void RefreshFeatures();
    void RefreshTimeHelp();
    void SetFeatureMessage(const FString& Text, const FLinearColor& Color);
    void ToggleTuning(EDevelopmentTuningOption Option);
    AFPSWeatherManager* ResolveWeatherClock() const;
    const FColdSteelCatalogEntry* SelectedItem() const;
    UFUNCTION() void OpenDeveloper();
    UFUNCTION() void CloseDeveloper();
    UFUNCTION() void WeatherClicked();
    UFUNCTION() void MonstersClicked();
    UFUNCTION() void EnvironmentClicked();
    UFUNCTION() void TuningClicked();
    UFUNCTION() void PerformanceClicked();
    UFUNCTION() void PerformancePauseClicked();
    UFUNCTION() void PerformanceRecordingClicked();
    UFUNCTION() void PerformanceResetClicked();
    UFUNCTION() void PerformanceExportClicked();
    UFUNCTION() void PerformanceGpuInventoryClicked();
    UFUNCTION() void PerformanceGpuTraceClicked();
    UFUNCTION() void PerformanceIntervalChanged(FString Selected, ESelectInfo::Type Type);
    UFUNCTION() void PerformanceRowsChanged(FString Selected, ESelectInfo::Type Type);
    UFUNCTION() void InvincibleClicked();
    UFUNCTION() void OneHitKillClicked();
    UFUNCTION() void InfiniteAmmoClicked();
    UFUNCTION() void InfiniteManaClicked();
    UFUNCTION() void NoCooldownClicked();
    UFUNCTION() void FreeBuildingClicked();
    UFUNCTION() void FreeCraftingClicked();
    UFUNCTION() void FreePlantingClicked();
    UFUNCTION() void ThirdPersonViewClicked();
    UFUNCTION() void FixedThirdPersonViewClicked();
    UFUNCTION() void BodyTypeClicked();
    UFUNCTION() void FaceCustomizerClicked();
    UFUNCTION() void DisableTuningClicked();
    UFUNCTION() void QuestSelected(const FString& Definition);
    UFUNCTION() void ResetQuestClicked();
    UFUNCTION() void GenerateItemClicked();
    UFUNCTION() void GrantLevelClicked();
    UFUNCTION() void RaiseSkillClicked();
    UFUNCTION() void MaxSkillClicked();
    UFUNCTION() void ResetSkillSpecClicked();
    UFUNCTION() void ResetAllSpecsClicked();
    UFUNCTION() void ResetVillageUpgradesClicked();
    UFUNCTION() void AdvanceHourClicked();
    UFUNCTION() void SpawnClicked();
    UFUNCTION() void ClearSpawnedClicked();
    UFUNCTION() UWidget* GenerateSpawnOption(FString Item);
    UFUNCTION() UWidget* GenerateListOption(FString Item);
    UFUNCTION() void SpawnChoiceSelected(FString Name, ESelectInfo::Type Type);
    UFUNCTION() void ItemSelected(const FString& Definition);
    UFUNCTION() void ItemSearchChanged(const FText& Text);
    UFUNCTION() void ItemSearchCommitted(const FText& Text, ETextCommit::Type CommitMethod);
    UFUNCTION() void ClearItemSearchClicked();
    UFUNCTION() void SkillSelected(FString Name, ESelectInfo::Type Type);
    UPROPERTY(Transient) TObjectPtr<UWidgetSwitcher> Pages;
    UPROPERTY(Transient) TObjectPtr<UComboBoxString> SpawnChoice;
    UPROPERTY(Transient) TObjectPtr<UComboBoxString> UnknownLevelChoice;
    UPROPERTY(Transient) TObjectPtr<UTextBlock> UnknownLevelLabel;
    UFUNCTION() void UnknownLevelSelected(FString Name, ESelectInfo::Type Type);
    void RefreshSpawnSelection();
    UPROPERTY(Transient) TObjectPtr<UDevelopmentItemPicker> ItemChoice;
    UPROPERTY(Transient) TObjectPtr<UEditableTextBox> ItemSearchBox;
    UPROPERTY(Transient) TObjectPtr<UTextBlock> ItemSearchCount;
    UPROPERTY(Transient) TObjectPtr<UButton> ItemSearchClearButton;
    UPROPERTY(Transient) TObjectPtr<USizeBox> ItemSearchClearBox;
    UPROPERTY(Transient) TObjectPtr<USizeBox> ItemSearchBarBox;
    /** UE 5.8 UEditableTextBox::SetWidgetStyle 会将入参地址 &InStyle 直接传给 SEditableTextBox::SetStyle，
     *  必须使用与控件同寿命的持久成员保存样式，避免 Slate Prepass 读取悬空栈内存崩溃。 */
    UPROPERTY(Transient) FEditableTextBoxStyle ItemSearchStyle;
    UPROPERTY(Transient) TObjectPtr<UComboBoxString> SkillChoice;
    UPROPERTY(Transient) TObjectPtr<USpinBox> CountBox;
    UPROPERTY(Transient) TObjectPtr<USpinBox> DistanceBox;
    UPROPERTY(Transient) TObjectPtr<USpinBox> ItemCountBox;
    UPROPERTY(Transient) TObjectPtr<UTextBlock> SpawnStatus;
    UPROPERTY(Transient) TObjectPtr<UTextBlock> SpawnCategory;
    UPROPERTY(Transient) TObjectPtr<UTextBlock> SpawnHelp;
    UPROPERTY(Transient) TObjectPtr<UTextBlock> SpawnCount;
    UPROPERTY(Transient) TObjectPtr<UTextBlock> FeatureStatus;
    UPROPERTY(Transient) TObjectPtr<UTextBlock> LevelHelp;
    UPROPERTY(Transient) TObjectPtr<UTextBlock> SkillHelp;
    UPROPERTY(Transient) TObjectPtr<UTextBlock> TimeHelp;
    UPROPERTY(Transient) TObjectPtr<UTextBlock> VillageResetHelp;
    UPROPERTY(Transient) TObjectPtr<UButton> WeatherTab;
    UPROPERTY(Transient) TObjectPtr<UButton> MonsterTab;
    UPROPERTY(Transient) TObjectPtr<UButton> EnvironmentTab;
    UPROPERTY(Transient) TObjectPtr<UButton> TuningTab;
    UPROPERTY(Transient) TObjectPtr<UButton> PerformanceTab;
    // ---- 性能监测页 ----
    UPROPERTY(Transient) TObjectPtr<UTextBlock> PerformanceBudget;
    UPROPERTY(Transient) TObjectPtr<UTextBlock> PerformanceStats;
    UPROPERTY(Transient) TObjectPtr<UTextBlock> PerformanceHitches;
    UPROPERTY(Transient) TObjectPtr<UTextBlock> PerformanceIconTasks;
    /** Project event counts, separate from skeletal configuration and measured timings. */
    UPROPERTY(Transient) TObjectPtr<UTextBlock> PerformanceCounters;
    UPROPERTY(Transient) TObjectPtr<UTextBlock> PerformanceStatus;
    UPROPERTY(Transient) TObjectPtr<UTextBlock> PerformanceLiveState;
    UPROPERTY(Transient) TObjectPtr<UTextBlock> PerformanceCoverage;
    UPROPERTY(Transient) TObjectPtr<UTextBlock> PerformanceLights;
    UPROPERTY(Transient) TObjectPtr<UTextBlock> PerformanceEnvironment;
    UPROPERTY(Transient) TObjectPtr<UTextBlock> PerformanceMessage;
    UPROPERTY(Transient) TObjectPtr<UButton> PerformancePauseButton;
    UPROPERTY(Transient) TObjectPtr<UButton> PerformanceRecordingButton;
    UPROPERTY(Transient) TObjectPtr<UButton> PerformanceResetButton;
    UPROPERTY(Transient) TObjectPtr<UButton> PerformanceExportButton;
    UPROPERTY(Transient) TObjectPtr<UButton> PerformanceGpuInventoryButton;
    UPROPERTY(Transient) TObjectPtr<UButton> PerformanceGpuTraceButton;
    UPROPERTY(Transient) TObjectPtr<UTextBlock> PerformanceGpuTraceStatus;
    UPROPERTY(Transient) TObjectPtr<UComboBoxString> PerformanceInterval;
    UPROPERTY(Transient) TObjectPtr<UComboBoxString> PerformanceRowCount;
    UPROPERTY(Transient) TObjectPtr<UVerticalBox> PerformanceList;
    TArray<FPerformanceRow> PerformanceEntries;
    FFPSPerformanceSnapshot PerformanceCache;
    TArray<TPair<TWeakObjectPtr<USizeBox>, float>> PerformanceControlBoxes;
    double PerformanceNextUpdate = 0.0;
    double PerformanceNextStatus = 0.0;
    double PerformanceLastRefresh = 0.0;
    float PerformanceIntervalMs = 500.f;
    int32 PerformanceRowLimit = 20;
    bool bPerformancePaused = false;
    bool bPerformanceExporting = false;
    uint64 PerformanceExportGeneration = 0;
    UPROPERTY(Transient) TObjectPtr<UButton> Shortcut;
    UPROPERTY(Transient) TObjectPtr<UButton> GenerateItemButton;
    UPROPERTY(Transient) TObjectPtr<UButton> GrantLevelButton;
    UPROPERTY(Transient) TObjectPtr<UButton> RaiseSkillButton;
    UPROPERTY(Transient) TObjectPtr<UButton> MaxSkillButton;
    UPROPERTY(Transient) TObjectPtr<UButton> ResetSpecButton;
    UPROPERTY(Transient) TObjectPtr<UButton> ResetAllSpecsButton;
    UPROPERTY(Transient) TObjectPtr<UButton> ResetVillageButton;
    UPROPERTY(Transient) TObjectPtr<UButton> AdvanceHourButton;
    UPROPERTY(Transient) TObjectPtr<UButton> DisableTuningButton;
    UPROPERTY(Transient) TObjectPtr<UWidget> TuningActions;
    UPROPERTY(Transient) TObjectPtr<UTextBlock> TuningStatus;
    UPROPERTY(Transient) TObjectPtr<UButton> BodyTypeButton;
    UPROPERTY(Transient) TObjectPtr<UButton> FaceCustomizerButton;
    UPROPERTY(Transient) TObjectPtr<UTextBlock> BodyTypeStatus;
    UPROPERTY(Transient) TObjectPtr<UButton> SpawnButton;
    UPROPERTY(Transient) TObjectPtr<UButton> ClearButton;
    UPROPERTY(Transient) TObjectPtr<UWidget> SpawnActions;
    UPROPERTY(Transient) TObjectPtr<UCanvasPanelSlot> PanelSlot;
    UPROPERTY(Transient) TObjectPtr<UCanvasPanelSlot> ShortcutSlot;
    UPROPERTY(Transient) TObjectPtr<UBorder> Surface;
    UPROPERTY(Transient) TObjectPtr<UBorder> DrawerBackdrop;
    UPROPERTY(Transient) TObjectPtr<UBackgroundBlur> Blur;
    TArray<FName> SpawnChoiceIds;
    FName SelectedMonster = TEXT("FatZombie");
    FName SelectedEnvironment = TEXT("gold_ore");
    bool bEnvironmentForm = false;
    TArray<FColdSteelCatalogEntry> ItemOptions;
    TArray<FColdSteelCatalogEntry> FilteredItemOptions;
    FString ItemSearchQuery;
    FString SelectedItemDefinition;
    FString SelectedQuestId;
    UPROPERTY(Transient) TObjectPtr<UDevelopmentItemPicker> QuestChoice;
    UPROPERTY(Transient) TObjectPtr<UButton> ResetQuestButton;
    TArray<FName> SkillIds;
    FName SelectedSkill = NAME_None;
    /** 与背包装备同一抽屉动画：进度 0 收起、1 展开，速度 4.0/s。 */
    float DrawerProgress = 0.f;
    float DrawerSlide = 0.f;
    bool bHudYielded = false;
    FVector2D LastViewport = FVector2D::ZeroVector;
    float LastPixelScale = 0.f;
    int32 ActivePage = 2;
    struct FTuningRow
    {
        EDevelopmentTuningOption Option;
        TWeakObjectPtr<UBorder> Card;
        TWeakObjectPtr<UGridPanel> Grid;
        TWeakObjectPtr<UVerticalBox> Copy;
        TWeakObjectPtr<USizeBox> SwitchBox;
        TWeakObjectPtr<UButton> Button;
    };
    TArray<FTuningRow> TuningRows;
    struct FFeatureRow
    {
        TWeakObjectPtr<UBorder> Card;
        TWeakObjectPtr<UGridPanel> Grid;
        TWeakObjectPtr<UVerticalBox> Copy;
        TWeakObjectPtr<UWidget> Control;
        /** 实际承载下拉、数值框与按钮的横排（默认即 Control；带上方搜索框时位于搜索框下方）。 */
        TWeakObjectPtr<UHorizontalBox> ActionRow;
        /** 可选的上方横排容器（如生成物品的搜索框），宽度自动与 ActionRow 对齐。 */
        TWeakObjectPtr<USizeBox> TopBarBox;
        /** 宽布局下右对齐的下拉容器；窄布局占满整行剩余宽度。 */
        TWeakObjectPtr<USizeBox> FlexBox;
        float FlexPixels = 0.f;
        /** 按钮与数值框：固定像素宽度，两种布局共用。 */
        TArray<TPair<TWeakObjectPtr<USizeBox>, float>> FixedBoxes;
    };
    TArray<FFeatureRow> FeatureRows;
    TWeakObjectPtr<UDevelopmentTuningSubsystem> BoundTuning;
    FDelegateHandle TuningChangedHandle;
    bool bTuningAvailable = false;
};
