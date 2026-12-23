#include "DevelopmentPanelWidget.h"
#include "../Monsters/ChestSerpentElite.h"
#include "../Monsters/LoadbearerLord.h"
#include "Engine/AssetManager.h"
#include "Engine/StreamableManager.h"
#include "../Skills/ColdSteelSkillTree.h"
#include "DevelopmentListOptionWidget.h"
#include "DevelopmentItemPicker.h"
#include "ColdSteelUIStyle.h"
#include "ColdSteelHUDWidget.h"
#include "../FPSGAMEPlayerController.h"
#include "../FPSGAMECharacter.h"
#include "../FPSWeatherManager.h"
#include "../WorldGeneration/TemperateHillsWorld.h"
#include "../Development/DevelopmentSpawnComponent.h"
#include "../Development/DevelopmentEnvironmentObject.h"
#include "Engine/GameInstance.h"
#include "EngineUtils.h"
#include "Blueprint/WidgetTree.h"
#include "Blueprint/WidgetLayoutLibrary.h"
#include "Components/BackgroundBlur.h"
#include "Components/Border.h"
#include "Components/Button.h"
#include "Components/CanvasPanel.h"
#include "Components/CanvasPanelSlot.h"
#include "Components/EditableTextBox.h"
#include "Components/HorizontalBox.h"
#include "Components/HorizontalBoxSlot.h"
#include "Components/Overlay.h"
#include "Components/OverlaySlot.h"
#include "Components/ScrollBox.h"
#include "ColdSteelScrollBar.h"
#include "Components/SizeBox.h"
#include "Components/SpinBox.h"
#include "Components/TextBlock.h"
#include "Components/VerticalBox.h"
#include "Components/VerticalBoxSlot.h"
#include "Components/WidgetSwitcher.h"
#include "Framework/Application/SlateApplication.h"
#include "InputCoreTypes.h"

namespace
{
    /**
     * 怪物页的选项条与数值框对齐到同页满宽内容与共享标准操作高度。
     * 宽度取满宽文本的实测内容宽度，滚动条显隐都不会挤压；实测尺寸已经一致时不写入，
     * 避免每帧让布局失效。DPI 变化时目标高度改变，下一帧自动重算。
     */
    void ApplyOptionRowSize(const UWidget* Control, float Width, float Height)
    {
        if (!Control) return;
        auto* Box = Cast<USizeBox>(Control->GetParent());
        if (!Box) return;
        const FVector2D Actual = Control->GetCachedGeometry().GetLocalSize();
        if (FMath::IsNearlyEqual(Actual.X, Width, .5f) && FMath::IsNearlyEqual(Actual.Y, Height, .5f)) return;
        Box->SetWidthOverride(Width);
        Box->SetHeightOverride(Height);
    }
}

void UDevelopmentPanelWidget::NativeOnInitialized()
{
    // The shared base contributes weather content/input, while this owns its shell.
    UUserWidget::NativeOnInitialized();
    SetIsFocusable(true);
    auto* Root = WidgetTree->ConstructWidget<UCanvasPanel>();
    Root->SetVisibility(ESlateVisibility::SelfHitTestInvisible);
    WidgetTree->RootWidget = Root;
    // 与背包装备同一抽屉：全屏压暗底在面板之下，随送出／收回进度淡入淡出。
    DrawerBackdrop = WidgetTree->ConstructWidget<UBorder>();
    DrawerBackdrop->SetBrush(ColdSteelUI::RoundedBrush(FLinearColor(0.f, 0.f, 0.f, .40f), 0.f, FLinearColor::Transparent, 0.f));
    DrawerBackdrop->SetVisibility(ESlateVisibility::Collapsed);
    auto* BackdropSlot = Root->AddChildToCanvas(DrawerBackdrop);
    BackdropSlot->SetAnchors(FAnchors(0.f, 0.f, 1.f, 1.f));
    BackdropSlot->SetOffsets(FMargin(0.f));
    BackdropSlot->SetZOrder(0);
    // F6 remains a keyboard entry; the permanent bottom-left shortcut is retired.

    auto* Shell = WidgetTree->ConstructWidget<UOverlay>();
    Panel = Shell;
    PanelSlot = Root->AddChildToCanvas(Shell);
    // 与背包同源：贴右边缘、上下各 12px 的右侧抽屉。
    PanelSlot->SetAnchors(FAnchors(1, 0, 1, 1));
    PanelSlot->SetAlignment(FVector2D(1, 0));
    PanelSlot->SetZOrder(1);
    Blur = WidgetTree->ConstructWidget<UBackgroundBlur>();
    Blur->SetBlurStrength(ColdSteelUI::GlassBlurStrength);
    Blur->SetBlurRadius(ColdSteelUI::GlassBlurRadius);
    Blur->SetOverrideAutoRadiusCalculation(true);
    Blur->SetApplyAlphaToBlur(false);
    auto* BlurSlot = Shell->AddChildToOverlay(Blur);
    BlurSlot->SetHorizontalAlignment(HAlign_Fill); BlurSlot->SetVerticalAlignment(VAlign_Fill);
    Surface = WidgetTree->ConstructWidget<UBorder>();
    auto* SurfaceSlot = Shell->AddChildToOverlay(Surface);
    SurfaceSlot->SetHorizontalAlignment(HAlign_Fill); SurfaceSlot->SetVerticalAlignment(VAlign_Fill);
    auto* Stack = WidgetTree->ConstructWidget<UVerticalBox>(); Surface->SetContent(Stack);
    Stack->AddChildToVerticalBox(CreatePanelText(TEXT("交互开发面板"), 20, ColdSteelUI::TextPrimary))->SetPadding(FMargin(0,0,0,10));
    auto* Tabs = WidgetTree->ConstructWidget<UHorizontalBox>();
    Stack->AddChildToVerticalBox(Tabs)->SetPadding(FMargin(0,0,0,14));
    WeatherTab = CreatePanelButton(TEXT("天气环境"), TEXT("DevelopmentWeatherTab"));
    MonsterTab = CreatePanelButton(TEXT("怪物生成"), TEXT("DevelopmentMonsterTab"));
    EnvironmentTab = CreatePanelButton(TEXT("环境生成"), TEXT("DevelopmentEnvironmentTab"));
    TuningTab = CreatePanelButton(TEXT("基本调参"), TEXT("DevelopmentTuningTab"));
    PerformanceTab = CreatePanelButton(TEXT("性能监测"), TEXT("DevelopmentPerformanceTab"));
    for (auto* Button : {TuningTab.Get(), WeatherTab.Get(), MonsterTab.Get(), EnvironmentTab.Get(), PerformanceTab.Get()})
    {
        if (auto* Label = Cast<UTextBlock>(Button->GetContent())) Label->SetAutoWrapText(false);
        auto* TabSlot = Tabs->AddChildToHorizontalBox(Button); TabSlot->SetSize(FSlateChildSize(ESlateSizeRule::Fill)); TabSlot->SetPadding(FMargin(2,0));
    }
    WeatherTab->OnClicked.AddDynamic(this, &ThisClass::WeatherClicked);
    MonsterTab->OnClicked.AddDynamic(this, &ThisClass::MonstersClicked);
    EnvironmentTab->OnClicked.AddDynamic(this, &ThisClass::EnvironmentClicked);
    TuningTab->OnClicked.AddDynamic(this, &ThisClass::TuningClicked);
    PerformanceTab->OnClicked.AddDynamic(this, &ThisClass::PerformanceClicked);
    auto* Scroll = WidgetTree->ConstructWidget<UColdSteelScrollBox>();
    ColdSteelUI::ConfigureGoldScrollBox(Scroll, 6.f);
    Stack->AddChildToVerticalBox(Scroll)->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
    Pages = WidgetTree->ConstructWidget<UWidgetSwitcher>(); Scroll->AddChild(Pages);
    auto* WeatherPage = WidgetTree->ConstructWidget<UVerticalBox>(); Pages->AddChild(WeatherPage);
    BuildWeatherContent(WeatherPage);

    auto* SpawnPage = WidgetTree->ConstructWidget<UVerticalBox>(); Pages->AddChild(SpawnPage);
    auto Label = [this, SpawnPage](const TCHAR* Caption)
    {
        auto* Text = CreatePanelText(Caption, 16, ColdSteelUI::TextPrimary);
        SpawnPage->AddChildToVerticalBox(Text)->SetPadding(FMargin(0,12,0,6));
        return Text;
    };
    // 三组选项条与「基本调参」页同级：统一 36px 操作高度，宽度在 NativeTick 按实测内容宽度对齐。
    const auto AddOptionRow = [this, SpawnPage](UWidget* Control)
    {
        auto* Box = WidgetTree->ConstructWidget<USizeBox>();
        Box->SetContent(Control);
        SpawnPage->AddChildToVerticalBox(Box);
    };
    SpawnCategory = Label(TEXT("怪物类型"));
    SpawnChoice = WidgetTree->ConstructWidget<UComboBoxString>();
    SpawnChoice->OnGenerateWidgetEvent.BindDynamic(this, &ThisClass::GenerateSpawnOption);
    SpawnChoice->OnSelectionChanged.AddDynamic(this, &ThisClass::SpawnChoiceSelected);
    AddOptionRow(SpawnChoice);
    UnknownLevelLabel=Label(TEXT("未知等级"));
    UnknownLevelChoice=WidgetTree->ConstructWidget<UComboBoxString>();
    UnknownLevelChoice->OnGenerateWidgetEvent.BindDynamic(this,&ThisClass::GenerateSpawnOption);
    for(const int32 Level : {10,20,30}) UnknownLevelChoice->AddOption(FString::Printf(TEXT("%d级"),Level));
    UnknownLevelChoice->SetSelectedIndex(0);
    UnknownLevelChoice->OnSelectionChanged.AddDynamic(this,&ThisClass::UnknownLevelSelected);
    AddOptionRow(UnknownLevelChoice);
    Label(TEXT("生成数量"));
    CountBox = WidgetTree->ConstructWidget<USpinBox>();
    CountBox->SetMinValue(1); CountBox->SetMaxValue(10); CountBox->SetMinSliderValue(1); CountBox->SetMaxSliderValue(10);
    CountBox->SetDelta(1); CountBox->SetMinFractionalDigits(0); CountBox->SetMaxFractionalDigits(0); CountBox->SetValue(1);
    AddOptionRow(CountBox);
    Label(TEXT("前方距离 · 米"));
    DistanceBox = WidgetTree->ConstructWidget<USpinBox>();
    DistanceBox->SetMinValue(3); DistanceBox->SetMaxValue(15); DistanceBox->SetMinSliderValue(3); DistanceBox->SetMaxSliderValue(15);
    DistanceBox->SetDelta(.5f); DistanceBox->SetMinFractionalDigits(1); DistanceBox->SetMaxFractionalDigits(1); DistanceBox->SetValue(5);
    AddOptionRow(DistanceBox);
    SpawnCount = CreatePanelText(TEXT("本面板生成的怪物：0"), 14, ColdSteelUI::TextSecondary);
    SpawnPage->AddChildToVerticalBox(SpawnCount)->SetPadding(FMargin(0,16,0,10));
    SpawnStatus = CreatePanelText(TEXT("选择怪物后点击生成。怪物出现在玩家朝向的前方，并面向玩家。"), 14, ColdSteelUI::TextPrimary);
    SpawnPage->AddChildToVerticalBox(SpawnStatus)->SetPadding(FMargin(0,0,0,14));
    SpawnHelp = CreatePanelText(TEXT("清除范围仅限本面板生成的怪物。"), 12, ColdSteelUI::TextSecondary);
    SpawnPage->AddChildToVerticalBox(SpawnHelp);

    auto* TuningPage = WidgetTree->ConstructWidget<UVerticalBox>(); Pages->AddChild(TuningPage);
    BuildTuningPage(TuningPage);

    auto* PerformancePage = WidgetTree->ConstructWidget<UVerticalBox>(); Pages->AddChild(PerformancePage);
    BuildPerformancePage(PerformancePage);
    auto* TuningFooter = WidgetTree->ConstructWidget<UVerticalBox>(); TuningActions = TuningFooter;
    Stack->AddChildToVerticalBox(TuningFooter)->SetPadding(FMargin(0,12,0,0));
    DisableTuningButton = AddButton(TuningFooter, TEXT("全部关闭"), TEXT("DevelopmentDisableTuning"));
    DisableTuningButton->OnClicked.AddDynamic(this, &ThisClass::DisableTuningClicked);

    auto* Actions = WidgetTree->ConstructWidget<UVerticalBox>(); SpawnActions = Actions;
    Stack->AddChildToVerticalBox(Actions)->SetPadding(FMargin(0,12,0,0));
    SpawnButton = AddButton(Actions, TEXT("在玩家前方生成"), TEXT("DevelopmentSpawn"));
    ClearButton = AddButton(Actions, TEXT("清除本面板生成的怪物"), TEXT("DevelopmentClear"));
    SpawnButton->OnClicked.AddDynamic(this, &ThisClass::SpawnClicked);
    ClearButton->OnClicked.AddDynamic(this, &ThisClass::ClearSpawnedClicked);
    CloseButton = AddButton(Stack, TEXT("返回游戏  ·  F6 / Esc"), TEXT("DevelopmentClose"));
    CloseButton->OnClicked.AddDynamic(this, &ThisClass::CloseDeveloper);
    PopulateSpawnChoices(); PopulateItems(); PopulateSkills();
    SetPage(2); UpdateLayout(); RefreshFeatures();
    Panel->SetVisibility(ESlateVisibility::Collapsed);
}

UWidget* UDevelopmentPanelWidget::GenerateSpawnOption(FString Item)
{
    // 怪物与技能下拉共用正文档选项；物品目录使用带类别标题的专用下拉。
    return GenerateListOption(Item);
}

UWidget* UDevelopmentPanelWidget::GenerateListOption(FString Item)
{
    // UComboBoxString only retains TakeWidget(); SObjectWidget keeps this UMG
    // tree (including the text's StrikeBrush) alive until Slate releases it.
    auto* Option = CreateWidget<UDevelopmentListOptionWidget>(this);
    if (!Option) return nullptr;
    auto* Text = Option->GetLabel();
    Text->SetText(FText::FromString(Item));
    Text->SetFont(ColdSteelUI::TextFont(14.f * .75f / ColdSteelUI::PixelScale(this)));
    Text->SetColorAndOpacity(ColdSteelUI::TextPrimary);
    TextSizes.Emplace(Text, 14.f);
    return Option;
}

UDevelopmentSpawnComponent* UDevelopmentPanelWidget::ResolveSpawner() const
{
    const auto* Player = GetOwningPlayer<AFPSGAMEPlayerController>();
    return Player ? Player->GetDevelopmentSpawner() : nullptr;
}

UColdSteelStatusModel* UDevelopmentPanelWidget::ResolveModel() const
{
    if (const auto* Player = GetOwningPlayer()) if (auto* Instance = Player->GetGameInstance())
        return Instance->GetSubsystem<UColdSteelStatusModel>();
    return nullptr;
}

UColdSteelHUDWidget* UDevelopmentPanelWidget::ResolveHUD() const
{
    const auto* Player = GetOwningPlayer<AFPSGAMEPlayerController>();
    return Player ? Player->GetColdSteelHUD() : nullptr;
}

const FColdSteelCatalogEntry* UDevelopmentPanelWidget::SelectedItem() const
{
    return ItemOptions.FindByPredicate([this](const FColdSteelCatalogEntry& Entry)
        { return Entry.Definition == SelectedItemDefinition; });
}

void UDevelopmentPanelWidget::PopulateItems()
{
    if (!ItemChoice) return;
    const FString Previous = SelectedItemDefinition;
    ItemOptions.Reset();
    if (const auto* Model = ResolveModel())
    {
        for (const auto& Entry : Model->ItemCatalog())
        {
            ItemOptions.Add(Entry);
        }
        // Numeric arrow types live in AmmoCatalog rather than inventory item
        // definitions. Expose them through the existing developer grant control.
        for(const auto& Ammo:Model->AmmoCatalog())
        {
            if(!Ammo.Enabled||Ammo.Group!=TEXT("arrow")||ItemOptions.ContainsByPredicate(
                [&](const auto& Entry){return Entry.Definition==Ammo.Id;}))continue;
            FColdSteelCatalogEntry Entry;Entry.Definition=Ammo.Id;Entry.Name=Ammo.Name;Entry.Group=TEXT("弹药");Entry.GroupOrder=1;
            Entry.Subgroup=TEXT("箭矢（弹药袋）");Entry.SubgroupOrder=1;
            ItemOptions.Add(Entry);
        }
    }
    // 箭矢补充后重新归入弹药大类，避免在列表尾部单独混排。
    ItemOptions.Sort([](const FColdSteelCatalogEntry& A, const FColdSteelCatalogEntry& B)
    {
        if(A.GroupOrder!=B.GroupOrder)return A.GroupOrder<B.GroupOrder;
        if(A.Group!=B.Group)return A.Group<B.Group;
        if(A.SubgroupOrder!=B.SubgroupOrder)return A.SubgroupOrder<B.SubgroupOrder;
        if(A.Subgroup!=B.Subgroup)return A.Subgroup<B.Subgroup;
        if(A.Name!=B.Name)return A.Name<B.Name;
        return A.Definition<B.Definition;
    });
    SelectedItemDefinition = Previous;
    ApplyItemFilter(false);
}

void UDevelopmentPanelWidget::ApplyItemFilter(bool bAutoSelectBest)
{
    if (!ItemChoice) return;
    const FString Trimmed = ItemSearchQuery.TrimStartAndEnd();
    TArray<FString> Tokens;
    Trimmed.ParseIntoArrayWS(Tokens);

    FilteredItemOptions.Reset();
    int32 BestIndex = INDEX_NONE;
    int32 BestRank = TNumericLimits<int32>::Max();

    if (Tokens.IsEmpty())
    {
        FilteredItemOptions = ItemOptions;
        ItemChoice->SetEmptyPlaceholder(TEXT("暂无可选物品"));
        ItemChoice->SetFilterHint(FString());
        if (ItemSearchCount)
        {
            ItemSearchCount->SetText(FText::FromString(FString::Printf(TEXT("共 %d 项"), ItemOptions.Num())));
            ItemSearchCount->SetColorAndOpacity(ColdSteelUI::TextSecondary);
        }
        if (ItemSearchClearBox) ItemSearchClearBox->SetVisibility(ESlateVisibility::Collapsed);
    }
    else
    {
        for (const FColdSteelCatalogEntry& Entry : ItemOptions)
        {
            bool bMatchesAll = true;
            for (const FString& Tok : Tokens)
            {
                if (!Entry.Name.Contains(Tok, ESearchCase::IgnoreCase)
                    && !Entry.Group.Contains(Tok, ESearchCase::IgnoreCase)
                    && !Entry.Subgroup.Contains(Tok, ESearchCase::IgnoreCase)
                    && !Entry.Definition.Contains(Tok, ESearchCase::IgnoreCase))
                {
                    bMatchesAll = false;
                    break;
                }
            }
            if (!bMatchesAll) continue;

            const int32 OutIdx = FilteredItemOptions.Add(Entry);
            int32 Rank = 4;
            if (Entry.Name.Equals(Trimmed, ESearchCase::IgnoreCase)) Rank = 0;
            else if (Entry.Name.StartsWith(Trimmed, ESearchCase::IgnoreCase)) Rank = 1;
            else if (Entry.Name.Contains(Trimmed, ESearchCase::IgnoreCase)) Rank = 2;
            else if (Entry.Group.Contains(Trimmed, ESearchCase::IgnoreCase) || Entry.Subgroup.Contains(Trimmed, ESearchCase::IgnoreCase)) Rank = 3;
            if (Rank < BestRank)
            {
                BestRank = Rank;
                BestIndex = OutIdx;
            }
        }
        ItemChoice->SetEmptyPlaceholder(FString::Printf(TEXT("未找到「%s」"), *Trimmed));
        ItemChoice->SetFilterHint(FString::Printf(TEXT("筛选「%s」· 匹配 %d / %d 项"), *Trimmed, FilteredItemOptions.Num(), ItemOptions.Num()));
        if (ItemSearchCount)
        {
            ItemSearchCount->SetText(FText::FromString(FString::Printf(TEXT("%d / %d"), FilteredItemOptions.Num(), ItemOptions.Num())));
            ItemSearchCount->SetColorAndOpacity(FilteredItemOptions.IsEmpty() ? ColdSteelUI::Warning : ColdSteelUI::Success);
        }
        if (ItemSearchClearBox) ItemSearchClearBox->SetVisibility(ESlateVisibility::Visible);
    }

    int32 KeptIndex = INDEX_NONE;
    if (!SelectedItemDefinition.IsEmpty())
    {
        for (int32 N = 0; N < FilteredItemOptions.Num(); ++N)
        {
            if (FilteredItemOptions[N].Definition == SelectedItemDefinition)
            {
                KeptIndex = N;
                break;
            }
        }
    }

    if (FilteredItemOptions.IsEmpty())
    {
        SelectedItemDefinition.Reset();
    }
    else if (bAutoSelectBest && !Tokens.IsEmpty() && FilteredItemOptions.IsValidIndex(BestIndex))
    {
        SelectedItemDefinition = FilteredItemOptions[BestIndex].Definition;
    }
    else if (FilteredItemOptions.IsValidIndex(KeptIndex))
    {
        SelectedItemDefinition = FilteredItemOptions[KeptIndex].Definition;
    }
    else
    {
        SelectedItemDefinition = FilteredItemOptions[0].Definition;
    }

    ItemChoice->SetIsEnabled(!FilteredItemOptions.IsEmpty());
    ItemChoice->SetOptions(FilteredItemOptions, SelectedItemDefinition);
    if (GenerateItemButton) RefreshFeatures();
}

void UDevelopmentPanelWidget::PopulateSkills()
{
    if (!SkillChoice) return;
    const FName Previous = SelectedSkill;
    SkillIds.Reset(); SkillChoice->ClearOptions();
    if (const auto* Model = ResolveModel())
    {
        SkillIds = Model->SkillCatalog();
        for (const FName Id : SkillIds) SkillChoice->AddOption(Model->DevelopmentSkillDefinition(Id).Name);
    }
    const int32 Index = SkillIds.IndexOfByKey(Previous);
    SkillChoice->SetIsEnabled(!SkillIds.IsEmpty());
    if (SkillIds.IsEmpty()) { SelectedSkill = NAME_None; return; }
    const int32 Pick = Index == INDEX_NONE ? 0 : Index;
    SkillChoice->SetSelectedIndex(Pick);
    SelectedSkill = SkillIds[Pick];
}

void UDevelopmentPanelWidget::PopulateSpawnChoices()
{
    FName& Selected = bEnvironmentForm ? SelectedEnvironment : SelectedMonster;
    const FName Previous = Selected;
    FName PreviousChoice=Previous;
    if(!bEnvironmentForm) if(const auto* Spawner=ResolveSpawner())
        for(const auto& Entry : Spawner->GetMonsters()) if(Entry.Id==Previous && Entry.SpawnLevel>0)
        { PreviousChoice=FName(*(TEXT("Unknown")+Entry.WeaponGroup.ToString())); break; }
    SpawnChoiceIds.Reset(); SpawnChoice->ClearOptions();
    if (bEnvironmentForm)
    {
        for (const auto& Entry : ADevelopmentEnvironmentObject::Catalogue())
        { SpawnChoiceIds.Add(Entry.Id); SpawnChoice->AddOption(Entry.Name); }
    }
    else if (const auto* Spawner = ResolveSpawner())
        for (const auto& Entry : Spawner->GetMonsters())
        {
            if (!Spawner->IsAvailableInWorld(Entry)) continue;
            if(Entry.SpawnLevel>0)
            {
                if(Entry.SpawnLevel!=10)continue;
                SpawnChoiceIds.Add(FName(*(TEXT("Unknown")+Entry.WeaponGroup.ToString())));
                SpawnChoice->AddOption(Entry.Name.ToString().LeftChop(FString(TEXT(" · 10级")).Len()));
            }
            else { SpawnChoiceIds.Add(Entry.Id); SpawnChoice->AddOption(Entry.Name.ToString()); }
        }
    const int32 Index = SpawnChoiceIds.IndexOfByKey(PreviousChoice);
    if (!SpawnChoiceIds.IsEmpty()) SpawnChoice->SetSelectedIndex(Index == INDEX_NONE ? 0 : Index);
    else Selected = NAME_None;
    SpawnChoice->SetIsEnabled(!SpawnChoiceIds.IsEmpty());
    RefreshSpawnSelection();
}

namespace
{
void GatherLordPreview(FName Id,TArray<FSoftObjectPath>& Out)
{
    if(Id==TEXT("Loadbearer"))
    {
        ALoadbearerLord::GatherAssetPaths(Out,true);
        return;
    }
    if(Id==TEXT("ChestSerpent"))
    {
        AChestSerpentElite::GatherAssetPaths(Out,true);
        return;
    }
    auto AddWidowPath=[&](const FString& Path){Out.AddUnique(FSoftObjectPath(Path));};
    AddWidowPath(TEXT("/Game/Monsters/MineZombies/ShadowWidow/Meshes/SK_ShadowWidow.SK_ShadowWidow"));
    for(const TCHAR* Clip:{TEXT("Idle"),TEXT("Hover"),TEXT("Dial01"),TEXT("Suture02"),TEXT("Veil03"),TEXT("Cinder04"),
        TEXT("Stagger"),TEXT("Dizzy"),TEXT("Death"),TEXT("Knockdown"),TEXT("GetUp"),TEXT("ProneGetUp")})
        AddWidowPath(FString::Printf(TEXT("/Game/Monsters/MineZombies/ShadowWidow/Animations/A_SW_%s.A_SW_%s"),Clip,Clip));
    for(const TCHAR* Cue:{TEXT("Thread"),TEXT("Taut"),TEXT("Plumb"),TEXT("Sweep"),TEXT("Lock"),TEXT("Needle"),
        TEXT("Pin"),TEXT("Knot"),TEXT("Sever"),TEXT("Reel"),TEXT("Kindle"),TEXT("Burst"),TEXT("Wall"),TEXT("Embers"),TEXT("Spark"),TEXT("Cast")})
        AddWidowPath(FString::Printf(TEXT("/Game/Monsters/MineZombies/ShadowWidow/Audio/S_SW_%s.S_SW_%s"),Cue,Cue));
    for(const TCHAR* VFX:{TEXT("M_SW_Filament02"),TEXT("M_SW_Penumbra02"),TEXT("M_SW_TwinFire03")})
        AddWidowPath(FString::Printf(TEXT("/Game/Monsters/MineZombies/ShadowWidow/Dial/%s.%s"),VFX,VFX));
    for(const TCHAR* Path:{TEXT("/Game/Skills/Fireball/NS_FireballSlowBurnCore.NS_FireballSlowBurnCore"),
        TEXT("/Game/Skills/Fireball/NS_FireballVelocityTrail.NS_FireballVelocityTrail"),
        TEXT("/Game/Skills/Fireball/ImpactRealistic20260914/NS_FireballImpactRealistic.NS_FireballImpactRealistic"),
        TEXT("/Game/Skills/Fireball/ImpactRealistic20260914/M_FireballHeatShockwave.M_FireballHeatShockwave"),
        TEXT("/Game/Skills/Fireball/ImpactRealistic20260914/S_FireballImpactLayered.S_FireballImpactLayered")})
        AddWidowPath(Path);
}
}
void UDevelopmentPanelWidget::SetPanelOpen(bool bOpen)
{
    if(!bOpen){LordPreviewLoad.Reset();LordPreviewId=NAME_None;}
    if (!bOpen && ItemChoice) ItemChoice->CloseMenu();
    if (!bOpen && QuestChoice) QuestChoice->CloseMenu();
    if (!bOpen && ItemSearchBox && (ItemSearchBox->HasKeyboardFocus() || ItemSearchBox->HasFocusedDescendants()) && FSlateApplication::IsInitialized())
    {
        FSlateApplication::Get().ClearKeyboardFocus(EFocusCause::SetDirectly);
    }
    Super::SetPanelOpen(bOpen);
    // 基础实现直接折叠面板；抽屉收回顾动画由 TickDrawer 驱动，动画期间保持可见。
    if (bOpen || DrawerProgress > KINDA_SMALL_NUMBER)
    {
        if (Panel) Panel->SetVisibility(ESlateVisibility::Visible);
        if (DrawerBackdrop) DrawerBackdrop->SetVisibility(ESlateVisibility::Visible);
    }
    if (bOpen)
    {
        // 让位在收回动画播完后由 TickDrawer 复位，与背包装备的恢复时机一致。
        if (auto* HUD = ResolveHUD()) { HUD->SetExternalDrawerOpen(true); bHudYielded = true; }
        PopulateSpawnChoices(); PopulateItems(); PopulateSkills();
        UpdateLayout(); RefreshStatus(); RefreshTuning(); RefreshFeatures();
    }
}

void UDevelopmentPanelWidget::SetPage(int32 Index)
{
    if (ActivePage != Index && ItemChoice) ItemChoice->CloseMenu();
    if (ActivePage != Index && QuestChoice) QuestChoice->CloseMenu();
    if (ActivePage != Index && Index == 3) PerformanceNextUpdate = 0.0;
    ActivePage = Index;
    // The two spawn tabs share the quantity/distance form and keep separate selections.
    const bool bSpawnTab = Index == 1 || Index == 4;
    if (bSpawnTab && bEnvironmentForm != (Index == 4))
    {
        bEnvironmentForm = Index == 4;
        SpawnCategory->SetText(FText::FromString(bEnvironmentForm ? TEXT("环境物体类型") : TEXT("怪物类型")));
        SpawnStatus->SetColorAndOpacity(ColdSteelUI::TextPrimary);
        SpawnStatus->SetText(FText::FromString(bEnvironmentForm ? TEXT("用矿镐开采矿脉，用伐木斧砍树。")
            : TEXT("选择怪物后点击生成。怪物出现在玩家朝向的前方，并面向玩家。")));
        SpawnHelp->SetText(FText::FromString(bEnvironmentForm ? TEXT("单机或主机可生成。清除范围仅限本面板生成的环境物体。")
            : TEXT("清除范围仅限本面板生成的怪物。")));
        if (auto* Text = Cast<UTextBlock>(ClearButton->GetContent()))
            Text->SetText(FText::FromString(bEnvironmentForm ? TEXT("清除本面板生成的环境物体") : TEXT("清除本面板生成的怪物")));
        PopulateSpawnChoices();
    }
    Pages->SetActiveWidgetIndex(Index == 4 ? 1 : Index);
    SpawnActions->SetVisibility(bSpawnTab ? ESlateVisibility::Visible : ESlateVisibility::Collapsed);
    TuningActions->SetVisibility(Index == 2 ? ESlateVisibility::Visible : ESlateVisibility::Collapsed);
    const float Scale = ColdSteelUI::PixelScale(this);
    auto Selected = ColdSteelUI::ButtonStyle(1.f / Scale);
    Selected.SetNormal(ColdSteelUI::RoundedBrush(ColdSteelUI::ButtonHover, ColdSteelUI::ButtonRadius / Scale, ColdSteelUI::Accent));
    WeatherTab->SetStyle(Index == 0 ? Selected : ColdSteelUI::ButtonStyle(1.f / Scale));
    MonsterTab->SetStyle(Index == 1 ? Selected : ColdSteelUI::ButtonStyle(1.f / Scale));
    EnvironmentTab->SetStyle(Index == 4 ? Selected : ColdSteelUI::ButtonStyle(1.f / Scale));
    TuningTab->SetStyle(Index == 2 ? Selected : ColdSteelUI::ButtonStyle(1.f / Scale));
    if (PerformanceTab) PerformanceTab->SetStyle(Index == 3 ? Selected : ColdSteelUI::ButtonStyle(1.f / Scale));
    RefreshStatus();
    RefreshTuning();
    RefreshFeatures();
}

void UDevelopmentPanelWidget::RefreshStatus()
{
    Super::RefreshStatus();
    // 面板打开期间每 0.2 s 走一次：快进后的世界时间要立刻反映在卡片说明里。
    RefreshTimeHelp();
    RefreshBodyTypeButton();
    const auto* Tuning = UDevelopmentTuningSubsystem::Find(this);
    if (bTuningAvailable != (Tuning && Tuning->CanEdit(GetOwningPlayer()))) RefreshTuning();
    if (!SpawnCount) return;
    const auto* Spawner = ResolveSpawner();
    const int32 Live = Spawner ? (bEnvironmentForm ? Spawner->GetEnvironmentCount() : Spawner->GetSpawnedCount()) : 0;
    SpawnCount->SetText(FText::FromString(FString::Printf(TEXT("本面板生成的%s：%d"), bEnvironmentForm ? TEXT("环境物体") : TEXT("怪物"), Live)));
    const auto* Player = GetOwningPlayer();
    SpawnButton->SetIsEnabled(Spawner && Player && Player->GetPawn() && Player->HasAuthority()
        && !(bEnvironmentForm ? SelectedEnvironment : SelectedMonster).IsNone());
    ClearButton->SetIsEnabled(Live > 0);
}

void UDevelopmentPanelWidget::SpawnClicked()
{
    if (auto* Spawner = ResolveSpawner())
    {
        FText Result;
        const int32 Count = FMath::RoundToInt(CountBox->GetValue());
        const float Distance = DistanceBox->GetValue();
        const int32 Created = bEnvironmentForm ? Spawner->SpawnEnvironment(SelectedEnvironment, Count, Distance, Result)
            : Spawner->SpawnInFront(SelectedMonster, Count, Distance, Result);
        SpawnStatus->SetText(Result);
        SpawnStatus->SetColorAndOpacity(Created > 0 ? ColdSteelUI::Success : ColdSteelUI::Warning);
    }
    RefreshStatus();
}

void UDevelopmentPanelWidget::ClearSpawnedClicked()
{
    if (auto* Spawner = ResolveSpawner())
    {
        const int32 Count = bEnvironmentForm ? Spawner->ClearEnvironment() : Spawner->ClearSpawned();
        SpawnStatus->SetText(FText::FromString(FString::Printf(TEXT("已清除本面板生成的 %d %s"), Count,
            bEnvironmentForm ? TEXT("个环境物体") : TEXT("只怪物"))));
        SpawnStatus->SetColorAndOpacity(ColdSteelUI::TextSecondary);
    }
    RefreshStatus();
}

void UDevelopmentPanelWidget::SpawnChoiceSelected(FString Name, ESelectInfo::Type Type)
{
    RefreshSpawnSelection();
}
void UDevelopmentPanelWidget::UnknownLevelSelected(FString Name,ESelectInfo::Type Type)
{
    RefreshSpawnSelection();
}
void UDevelopmentPanelWidget::RefreshSpawnSelection()
{
    const int32 Index = SpawnChoice->GetSelectedIndex();
    FName& Selected = bEnvironmentForm ? SelectedEnvironment : SelectedMonster;
    Selected = SpawnChoiceIds.IsValidIndex(Index) ? SpawnChoiceIds[Index] : NAME_None;
    const bool bUnknown=!bEnvironmentForm && Selected.ToString().StartsWith(TEXT("Unknown"));
    if(UnknownLevelChoice)
    {
        const auto LevelChoiceVisibility=bUnknown?ESlateVisibility::Visible:ESlateVisibility::Collapsed;
        UnknownLevelLabel->SetVisibility(LevelChoiceVisibility);
        UnknownLevelChoice->GetParent()->SetVisibility(LevelChoiceVisibility);
        if(bUnknown) Selected=FName(*FString::Printf(TEXT("%s%d"),*Selected.ToString(),10*(1+UnknownLevelChoice->GetSelectedIndex())));
    }
    const FName WarmId=IsPanelOpen()&&!bEnvironmentForm&&(Selected==TEXT("ChestSerpent")||Selected==TEXT("ShadowWidow")||Selected==TEXT("Loadbearer"))
        ?Selected:NAME_None;
    if(WarmId!=LordPreviewId)
    {
        LordPreviewLoad.Reset();
        LordPreviewId=WarmId;
        if(!WarmId.IsNone())
            if(const auto* Spawner=ResolveSpawner())
                for(const auto& Entry:Spawner->GetMonsters())
                    if(Entry.Id==WarmId)
                    {
                        TArray<FSoftObjectPath> Paths;
                        GatherLordPreview(WarmId,Paths);
                        if(!Paths.IsEmpty())LordPreviewLoad=UAssetManager::GetStreamableManager().RequestAsyncLoad(Paths);
                        break;
                    }
    }
    if (SpawnButton) RefreshStatus();
}

void UDevelopmentPanelWidget::ItemSelected(const FString& Definition)
{
    SelectedItemDefinition = Definition;
    if (GenerateItemButton) RefreshFeatures();
}

void UDevelopmentPanelWidget::ItemSearchChanged(const FText& Text)
{
    ItemSearchQuery = Text.ToString();
    ApplyItemFilter(true);
}

void UDevelopmentPanelWidget::ItemSearchCommitted(const FText& Text, ETextCommit::Type CommitMethod)
{
    if (CommitMethod == ETextCommit::OnEnter && ItemChoice && FilteredItemOptions.Num() > 1)
    {
        ItemChoice->OpenMenu();
    }
}

void UDevelopmentPanelWidget::ClearItemSearchClicked()
{
    ItemSearchQuery.Reset();
    if (ItemSearchBox)
    {
        ItemSearchBox->SetText(FText::GetEmpty());
        ItemSearchBox->SetKeyboardFocus();
    }
    ApplyItemFilter(false);
}

void UDevelopmentPanelWidget::SkillSelected(FString Name, ESelectInfo::Type Type)
{
    const int32 Index = SkillChoice->GetSelectedIndex();
    SelectedSkill = SkillIds.IsValidIndex(Index) ? SkillIds[Index] : NAME_None;
    RefreshFeatures();
}

void UDevelopmentPanelWidget::SetFeatureMessage(const FString& Text, const FLinearColor& Color)
{
    if (!FeatureStatus) return;
    FeatureStatus->SetText(FText::FromString(Text));
    FeatureStatus->SetColorAndOpacity(Color);
}

void UDevelopmentPanelWidget::RefreshFeatures()
{
    const auto* Model = ResolveModel();
    const auto* Player = GetOwningPlayer();
    const bool bUsable = Model && Player && Player->HasAuthority() && Player->IsLocalController() &&
        Cast<AFPSGAMECharacter>(Player->GetPawn()) != nullptr;
    if (LevelHelp)
    {
        LevelHelp->SetText(FText::FromString(Model
            ? FString::Printf(TEXT("当前 Lv.%d · 属性点 %d · 经验 %lld / %lld · 每级 +3 点"),
                Model->Level, Model->AttributePoints, Model->Experience(), Model->MaxExperience())
            : TEXT("未读取到玩家档案")));
        LevelHelp->SetColorAndOpacity(Model ? ColdSteelUI::TextSecondary : ColdSteelUI::Warning);
    }
    if (SkillHelp)
    {
        FString Text = TEXT("未读取到技能进度");
        if (Model && !SelectedSkill.IsNone())
        {
            const auto& Definition = Model->DevelopmentSkillDefinition(SelectedSkill);
            const auto Progress = Model->MasteryProgress(SelectedSkill);
            Text = FString::Printf(TEXT("当前：%s Lv.%d / %d · 修炼值 %d"),
                *Definition.Name, Progress.Level, Definition.MaxLevel, Progress.Experience);
        }
        SkillHelp->SetText(FText::FromString(Text));
        SkillHelp->SetColorAndOpacity(Model ? ColdSteelUI::TextSecondary : ColdSteelUI::Warning);
    }
    if (GenerateItemButton) GenerateItemButton->SetIsEnabled(bUsable && !SelectedItemDefinition.IsEmpty() && !ItemOptions.IsEmpty());
    if (ResetQuestButton) ResetQuestButton->SetIsEnabled(bUsable && Model->RuntimePawn() == Player->GetPawn() && !Model->IsStagingNetworkContainer());
    if (GrantLevelButton) GrantLevelButton->SetIsEnabled(bUsable);
    const bool bSkillReady = bUsable && !SelectedSkill.IsNone() && Model &&
        Model->MasteryProgress(SelectedSkill).Level < Model->DevelopmentSkillDefinition(SelectedSkill).MaxLevel;
    if (RaiseSkillButton) RaiseSkillButton->SetIsEnabled(bSkillReady);
    if (MaxSkillButton) MaxSkillButton->SetIsEnabled(bSkillReady);
    if (ResetSpecButton) ResetSpecButton->SetIsEnabled(bUsable && !SelectedSkill.IsNone() && ColdSteelSkillTree::SpecPointsSpent(Model->ProfileView(), SelectedSkill) > 0);
    if (ResetAllSpecsButton) ResetAllSpecsButton->SetIsEnabled(bUsable && Model && !Model->ProfileView().SkillSpecs.IsEmpty());
    if (ResetVillageButton) ResetVillageButton->SetIsEnabled(Player && Player->IsLocalController() && Player->HasAuthority());
    RefreshTimeHelp();
}

void UDevelopmentPanelWidget::ResetVillageUpgradesClicked()
{
    const auto* Player = GetOwningPlayer();
    FText Message;
    bool bReset = false;
    if (!Player || !Player->IsLocalController() || !Player->HasAuthority())
        Message = FText::FromString(TEXT("联机村庄升级由房主重置。"));
    else
    {
        TActorIterator<ATemperateHillsWorld> Hills(Player->GetWorld());
        if (!Hills)
            Message = FText::FromString(TEXT("请进入丘陵世界后重置村庄升级。"));
        else
        {
            bReset = Hills->ResetVillageUpgrades(Message);
            if (bReset)
            {
                if (UGameInstance* GI = Player->GetGameInstance())
                    if (UColdSteelStatusModel* Model = GI->GetSubsystem<UColdSteelStatusModel>())
                        Model->SetHeardNunWorldIntro(false);
                Message = FText::FromString(TEXT("村庄升级已重置。围墙、建筑及修女初次世界观对话均已恢复为初始状态。"));
            }
        }
    }
    VillageResetHelp->SetText(Message);
    VillageResetHelp->SetColorAndOpacity(bReset ? ColdSteelUI::Success : ColdSteelUI::Warning);
}

AFPSWeatherManager* UDevelopmentPanelWidget::ResolveWeatherClock() const
{
    if (UWorld* World = GetWorld())
        for (TActorIterator<AFPSWeatherManager> It(World); It; ++It) return *It;
    return nullptr;
}

void UDevelopmentPanelWidget::RefreshTimeHelp()
{
    if (!TimeHelp) return;
    const auto* Manager = ResolveWeatherClock();
    if (!Manager)
    {
        TimeHelp->SetText(FText::FromString(TEXT("当前场景未找到天气系统")));
        TimeHelp->SetColorAndOpacity(ColdSteelUI::Warning);
        if (AdvanceHourButton) AdvanceHourButton->SetIsEnabled(false);
        return;
    }
    const int32 Minutes = FMath::FloorToInt(Manager->NormalizedDayTime * 1440.0f) % 1440;
    TimeHelp->SetText(FText::FromString(FString::Printf(TEXT("现在 %02d:%02d · %s%s"),
        Minutes / 60, Minutes % 60,
        Manager->IsSkyClockConnected() ? TEXT("UDS 天空时钟") : TEXT("本地时钟"),
        Manager->HasAuthority()?TEXT(""):TEXT(" · 由房主控制"))));
    TimeHelp->SetColorAndOpacity(ColdSteelUI::TextSecondary);
    if (AdvanceHourButton) AdvanceHourButton->SetIsEnabled(Manager->HasAuthority());
}

void UDevelopmentPanelWidget::AdvanceHourClicked()
{
    auto* Manager = ResolveWeatherClock();
    if (!Manager) { SetFeatureMessage(TEXT("当前场景未找到天气系统"), ColdSteelUI::Warning); return; }
    if (!Manager->HasAuthority()) { SetFeatureMessage(TEXT("联机时间由房主控制"), ColdSteelUI::Warning); return; }
    // 一小时 = 1/24 天；管理器推自己的时钟（0..2400），UDS 表现层经桥跟随。
    Manager->AdvanceGameTime(1.0f);
    RefreshFeatures();
    const int32 Minutes = FMath::FloorToInt(Manager->NormalizedDayTime * 1440.0f) % 1440;
    SetFeatureMessage(FString::Printf(TEXT("世界时间前推 1 小时 → %02d:%02d"), Minutes / 60, Minutes % 60), ColdSteelUI::Success);
}

void UDevelopmentPanelWidget::GenerateItemClicked()
{
    auto* Model = ResolveModel();
    const int32 Count = ItemCountBox ? FMath::Clamp(FMath::RoundToInt(ItemCountBox->GetValue()), 1, 9999) : 1;
    const FColdSteelCatalogEntry* Entry = SelectedItem();
    if (!Model || !Entry) { SetFeatureMessage(TEXT("请选择要生成的物品"), ColdSteelUI::Warning); return; }
    const FString Name = Entry->Name;
    if (Model->AddItem(SelectedItemDefinition, Count))
        SetFeatureMessage(FString::Printf(TEXT("已生成 %s ×%d → %s"), *Name, Count,
            Model->AmmoType(SelectedItemDefinition)?TEXT("弹药袋"):TEXT("背包")), ColdSteelUI::Success);
    else
        SetFeatureMessage(FString::Printf(TEXT("生成失败：%s"), *Model->ResultMessage()), ColdSteelUI::Warning);
    RefreshFeatures();
}

void UDevelopmentPanelWidget::GrantLevelClicked()
{
    auto* Model = ResolveModel();
    if (!Model) { SetFeatureMessage(TEXT("未读取到玩家档案"), ColdSteelUI::Warning); return; }
    if (Model->GrantLevel(1))
        SetFeatureMessage(FString::Printf(TEXT("角色等级提升 → Lv.%d · 属性点 %d"), Model->Level, Model->AttributePoints), ColdSteelUI::Success);
    else
        SetFeatureMessage(FString::Printf(TEXT("等级提升失败：%s"), *Model->ResultMessage()), ColdSteelUI::Warning);
    RefreshFeatures();
}

void UDevelopmentPanelWidget::RaiseSkillClicked()
{
    auto* Model = ResolveModel();
    if (!Model || SelectedSkill.IsNone()) { SetFeatureMessage(TEXT("请选择要提升的技能"), ColdSteelUI::Warning); return; }
    const FString Name = Model->DevelopmentSkillDefinition(SelectedSkill).Name;
    if (Model->RaiseSkillLevel(SelectedSkill, 1))
        SetFeatureMessage(FString::Printf(TEXT("%s → Lv.%d"), *Name, Model->MasteryProgress(SelectedSkill).Level), ColdSteelUI::Success);
    else
        SetFeatureMessage(FString::Printf(TEXT("%s 已是满级或无法提升"), *Name), ColdSteelUI::Warning);
    RefreshFeatures();
}

void UDevelopmentPanelWidget::ResetSkillSpecClicked()
{
    auto* Model = ResolveModel();
    if (!Model || SelectedSkill.IsNone()) { SetFeatureMessage(TEXT("请选择要重置专精的技能"), ColdSteelUI::Warning); return; }
    const FString Name = Model->DevelopmentSkillDefinition(SelectedSkill).Name;
    const int32 Refunded = Model->ResetSpecs(SelectedSkill);
    if (Refunded > 0) SetFeatureMessage(FString::Printf(TEXT("已重置%s专精 · 返还 %d 点"), *Name, Refunded), ColdSteelUI::Success);
    else SetFeatureMessage(Refunded == 0 ? FString::Printf(TEXT("%s 没有已投入的专精"), *Name) : FString::Printf(TEXT("重置失败：%s"), *Model->ResultMessage()), ColdSteelUI::Warning);
    RefreshFeatures();
}

void UDevelopmentPanelWidget::ResetAllSpecsClicked()
{
    auto* Model = ResolveModel();
    if (!Model) return;
    const int32 Refunded = Model->ResetSpecs(NAME_None);
    if (Refunded > 0) SetFeatureMessage(FString::Printf(TEXT("已重置全部技能专精 · 返还 %d 点"), Refunded), ColdSteelUI::Success);
    else SetFeatureMessage(Refunded == 0 ? FString(TEXT("没有已投入的专精")) : FString::Printf(TEXT("重置失败：%s"), *Model->ResultMessage()), ColdSteelUI::Warning);
    RefreshFeatures();
}

void UDevelopmentPanelWidget::MaxSkillClicked()
{
    auto* Model = ResolveModel();
    if (!Model || SelectedSkill.IsNone()) { SetFeatureMessage(TEXT("请选择要提升的技能"), ColdSteelUI::Warning); return; }
    const FString Name = Model->DevelopmentSkillDefinition(SelectedSkill).Name;
    const int32 Max = Model->DevelopmentSkillDefinition(SelectedSkill).MaxLevel;
    if (Model->MaxSkillLevel(SelectedSkill))
        SetFeatureMessage(FString::Printf(TEXT("%s 已提升至满级 Lv.%d"), *Name, Max), ColdSteelUI::Success);
    else
        SetFeatureMessage(FString::Printf(TEXT("%s 已是满级"), *Name), ColdSteelUI::Warning);
    RefreshFeatures();
}

void UDevelopmentPanelWidget::UpdateLayout()
{
    const FVector2D View = UWidgetLayoutLibrary::GetViewportSize(this);
    const float Scale = ColdSteelUI::PixelScale(this);
    if (View.X < 1 || View.Y < 1 || (LastViewport.Equals(View) && FMath::IsNearlyEqual(LastPixelScale, Scale))) return;
    LastViewport = View; LastPixelScale = Scale;
    // 与背包装备同一抽屉规格：贴右边缘、上下各 12px，宽度 = min(视口-12, clamp(48%, 720, 1040))。
    const float RightInset = ColdSteelUI::NavigationDrawerInset;
    const float Width = FMath::Min(View.X - RightInset - 12.f, FMath::Clamp(View.X * .48f, 720.f, 1040.f));
    DrawerSlide = FMath::Max(1.f, Width);
    PanelSlot->SetOffsets(FMargin(-RightInset / Scale, 12.f / Scale, DrawerSlide / Scale, 12.f / Scale));
    if (ShortcutSlot) ShortcutSlot->SetPosition(FVector2D(16.f,-90.f) / Scale);
    Surface->SetPadding(FMargin(18.f / Scale));
    Surface->SetBrush(ColdSteelUI::RoundedBrush(ColdSteelUI::GlassTint, ColdSteelUI::PanelRadius / Scale));
    Blur->SetCornerRadius(FVector4(ColdSteelUI::PanelRadius / Scale));
    Blur->SetLowQualityFallbackBrush(ColdSteelUI::RoundedBrush(ColdSteelUI::GlassFallback, ColdSteelUI::PanelRadius / Scale));
    RefreshPanelTypography();
    UpdateTuningLayout(FMath::Max(1.f, Width - 36.f), Scale);
    UpdateFeatureLayout(FMath::Max(1.f, Width - 36.f), Scale);
    StyleChoice(SpawnChoice, Scale);
    StyleChoice(UnknownLevelChoice, Scale);
    if (ItemChoice) ItemChoice->SetPixelScale(Scale);
    if (QuestChoice) QuestChoice->SetPixelScale(Scale);
    StyleSearchBox(ItemSearchBox, Scale);
    if (ItemSearchClearButton) ItemSearchClearButton->SetStyle(ColdSteelUI::ButtonStyle(1.f / Scale));
    StyleChoice(SkillChoice, Scale);
    UpdatePerformanceLayout(Scale);
    for (auto* Spin : {CountBox.Get(), DistanceBox.Get(), ItemCountBox.Get()}) StyleCount(Spin, Scale);
    SetPage(ActivePage);
}

void UDevelopmentPanelWidget::StyleChoice(UComboBoxString* Combo, float Scale)
{
    if (!Combo) return;
    // 选项条文字为 14px 正文档，内容与圆角边框之间留出同页卡片级内缩。
    Combo->SetContentPadding(FMargin(10.f / Scale, 4.f / Scale));
    auto ComboStyle = Combo->GetWidgetStyle();
    ComboStyle.ComboButtonStyle.ButtonStyle = ColdSteelUI::ButtonStyle(1.f / Scale);
    ComboStyle.ComboButtonStyle.DownArrowImage.TintColor = ColdSteelUI::TextSecondary;
    ComboStyle.ComboButtonStyle.MenuBorderBrush = ColdSteelUI::RoundedBrush(ColdSteelUI::GlassFallback, ColdSteelUI::ButtonRadius / Scale);
    Combo->SetWidgetStyle(ComboStyle);
}

void UDevelopmentPanelWidget::StyleCount(USpinBox* Spin, float Scale)
{
    if (!Spin) return;
    // Match the adjacent 14 px option labels; Slate expects points.
    Spin->SetFont(ColdSteelUI::NumberFont(14.f * .75f / Scale));
    Spin->SetForegroundColor(ColdSteelUI::TextPrimary);
    auto Style = Spin->GetWidgetStyle();
    Style.SetBackgroundBrush(ColdSteelUI::RoundedBrush(ColdSteelUI::Content, ColdSteelUI::ButtonRadius / Scale));
    Style.SetHoveredBackgroundBrush(ColdSteelUI::RoundedBrush(ColdSteelUI::ButtonHover, ColdSteelUI::ButtonRadius / Scale));
    Style.SetActiveBackgroundBrush(ColdSteelUI::RoundedBrush(ColdSteelUI::Content, ColdSteelUI::ButtonRadius / Scale, ColdSteelUI::Accent));
    Style.SetActiveFillBrush(ColdSteelUI::RoundedBrush(ColdSteelUI::ButtonHover, ColdSteelUI::ButtonRadius / Scale));
    Style.SetInactiveFillBrush(ColdSteelUI::RoundedBrush(ColdSteelUI::Content, ColdSteelUI::ButtonRadius / Scale));
    Spin->SetWidgetStyle(Style);
}

void UDevelopmentPanelWidget::StyleSearchBox(UEditableTextBox* Input, float Scale)
{
    if (!Input) return;
    FEditableTextBoxStyle Next = Input->GetWidgetStyle();
    const FSlateFontInfo Font = ColdSteelUI::TextFont(14.f * .75f / Scale);
    Next.SetBackgroundImageNormal(ColdSteelUI::RoundedBrush(ColdSteelUI::Content, ColdSteelUI::ButtonRadius / Scale, ColdSteelUI::Border, 1.f / Scale));
    Next.SetBackgroundImageHovered(ColdSteelUI::RoundedBrush(ColdSteelUI::ButtonHover, ColdSteelUI::ButtonRadius / Scale, ColdSteelUI::Accent, 1.f / Scale));
    Next.SetBackgroundImageFocused(ColdSteelUI::RoundedBrush(ColdSteelUI::Content, ColdSteelUI::ButtonRadius / Scale, ColdSteelUI::HUDGold, 1.5f / Scale));
    Next.SetBackgroundImageReadOnly(ColdSteelUI::RoundedBrush(ColdSteelUI::ButtonDisabled, ColdSteelUI::ButtonRadius / Scale, ColdSteelUI::Border, 1.f / Scale));
    Next.SetBackgroundColor(FLinearColor::White);
    Next.SetPadding(FMargin(10.f / Scale, 5.f / Scale));
    Next.SetFont(Font);
    Next.TextStyle.SetColorAndOpacity(ColdSteelUI::TextPrimary);
    Next.SetForegroundColor(ColdSteelUI::TextPrimary);
    Next.SetFocusedForegroundColor(ColdSteelUI::TextPrimary);
    Next.SetReadOnlyForegroundColor(ColdSteelUI::TextTertiary);
    // 持久化到成员后再传入 SetWidgetStyle，绕过 UE 5.8 引擎把栈参 &InStyle 传给 SEditableTextBox::SetStyle 的悬空指针缺陷。
    ItemSearchStyle = Next;
    Input->SetWidgetStyle(ItemSearchStyle);
}

void UDevelopmentPanelWidget::TickDrawer(float Delta)
{
    const bool bOpen = IsPanelOpen();
    DrawerProgress = FMath::FInterpConstantTo(DrawerProgress, bOpen ? 1.f : 0.f, Delta, 4.f);
    const float Scale = ColdSteelUI::PixelScale(this);
    const bool bOut = bOpen || DrawerProgress > KINDA_SMALL_NUMBER;
    if (Panel)
    {
        Panel->SetRenderTranslation(FVector2D((1.f - DrawerProgress) * DrawerSlide / Scale, 0.f));
        Panel->SetVisibility(bOut ? ESlateVisibility::Visible : ESlateVisibility::Collapsed);
    }
    if (DrawerBackdrop)
    {
        DrawerBackdrop->SetRenderOpacity(DrawerProgress);
        DrawerBackdrop->SetVisibility(bOut ? ESlateVisibility::Visible : ESlateVisibility::Collapsed);
    }
    if (Blur) Blur->SetRenderOpacity(DrawerProgress);
    // 入口按钮与 HUD 的右侧栏目一样，在抽屉出现期间（含收回动画）让位。
    if (Shortcut) Shortcut->SetVisibility(bOut ? ESlateVisibility::Collapsed : ESlateVisibility::Visible);
    if (!bOpen && !bOut && bHudYielded)
    {
        bHudYielded = false;
        if (auto* HUD = ResolveHUD()) HUD->SetExternalDrawerOpen(false);
    }
}

void UDevelopmentPanelWidget::NativeTick(const FGeometry& Geometry, float DeltaSeconds)
{
    Super::NativeTick(Geometry, DeltaSeconds);
    UpdateLayout();
    TickDrawer(DeltaSeconds);
    // 怪物页的选项条与数值框：满宽说明行提供滚动区实际内容宽度，高度用共享标准操作高度。
    // 页面未显示时实测宽度为 0，跳过；切到该页后下一帧自动对齐。
    const float RowWidth = SpawnStatus ? SpawnStatus->GetCachedGeometry().GetLocalSize().X : 0.f;
    if (RowWidth > 1.f)
    {
        const float RowHeight = ColdSteelUI::ActionHeight / ColdSteelUI::PixelScale(this);
        const UWidget* const Controls[] = {SpawnChoice.Get(), UnknownLevelChoice.Get(), CountBox.Get(), DistanceBox.Get()};
        for (const UWidget* Control : Controls) ApplyOptionRowSize(Control, RowWidth, RowHeight);
    }
    // 性能页只在它自己可见时刷新：扫描要遍历世界，没必要在别的页面上白跑。
    if (ActivePage == 3 && IsPanelOpen()) RefreshPerformance(DeltaSeconds);
}

void UDevelopmentPanelWidget::OpenDeveloper() { if (auto* Player = GetOwningPlayer<AFPSGAMEPlayerController>()) Player->ToggleDevelopmentPanel(); }
void UDevelopmentPanelWidget::CloseDeveloper() { SetPanelOpen(false); }
void UDevelopmentPanelWidget::WeatherClicked() { SetPage(0); }
void UDevelopmentPanelWidget::MonstersClicked() { SetPage(1); }
void UDevelopmentPanelWidget::EnvironmentClicked() { SetPage(4); }
void UDevelopmentPanelWidget::TuningClicked() { SetPage(2); }
FReply UDevelopmentPanelWidget::NativeOnKeyDown(const FGeometry& Geometry, const FKeyEvent& Event)
{
    const bool bEditingSearch = ItemSearchBox && (ItemSearchBox->HasKeyboardFocus() || ItemSearchBox->HasFocusedDescendants());
    if (IsPanelOpen() && bEditingSearch && Event.GetKey() == EKeys::Escape && !ItemSearchQuery.IsEmpty())
    {
        ClearItemSearchClicked();
        return FReply::Handled();
    }
    if (IsPanelOpen() && (Event.GetKey() == EKeys::F6 || Event.GetKey() == EKeys::Escape))
    { SetPanelOpen(false); return FReply::Handled(); }
    // 玩家击倒测试键 Y（2026-11-15）：面板开着时（例如刚在这里切到第三人称）也能直接触发；
    // 搜索框聚焦输入英文/ID 时不误触发击倒。
#if !UE_BUILD_SHIPPING
    if (IsPanelOpen() && !bEditingSearch && Event.GetKey() == EKeys::Y && !Event.IsRepeat())
        if (APawn* Pawn = GetOwningPlayerPawn())
            if (UFunction* Test = Pawn->FindFunction(TEXT("ServerTestKnockdown")))
            { Pawn->ProcessEvent(Test, nullptr); return FReply::Handled(); }
#endif
    return UUserWidget::NativeOnKeyDown(Geometry, Event);
}
