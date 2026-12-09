#include "ColdSteelCookingBookWidget.h"
#include "CookingManualLayout.h"
#include "ColdSteelStatusModel.h"
#include "../Building/CookingManualArtwork.h"
#include "../Building/CookingSystem.h"
#include "Blueprint/WidgetTree.h"
#include "Components/Border.h"
#include "Components/HorizontalBox.h"
#include "Components/HorizontalBoxSlot.h"
#include "Components/Image.h"
#include "Components/Overlay.h"
#include "Components/OverlaySlot.h"
#include "Components/ScaleBox.h"
#include "Components/SizeBox.h"
#include "Components/Spacer.h"
#include "Components/TextBlock.h"
#include "Components/VerticalBox.h"
#include "Components/VerticalBoxSlot.h"
#include "Engine/GameInstance.h"
#include "Engine/Texture2D.h"
#include "ImageUtils.h"
#include "Misc/Paths.h"

namespace
{
using namespace CookingManualLayout;

UTextBlock* MakeInkText(UWidgetTree* Tree, const FString& Value, float Pixels, bool bMedium = false,
    bool bWrap = false, FLinearColor Color = Ink, float LineHeight = HeadingLineHeight,
    ETextJustify::Type Justify = ETextJustify::Left, float WrapAt = ContentWidth)
{
    auto* T = Tree->ConstructWidget<UTextBlock>();
    T->SetText(FText::FromString(Value));
    T->SetFont(CookingManualLayout::Font(Pixels, bMedium));
    T->SetColorAndOpacity(Color);
    T->SetAutoWrapText(false);
    if (bWrap) T->SetWrapTextAt(WrapAt);
    T->SetLineHeightPercentage(LineHeight);
    T->SetJustification(Justify);
    return T;
}

void AddInkLine(UWidgetTree* Tree, UVerticalBox* Stack, const FString& Value, float Pixels,
    bool bMedium = false, bool bWrap = false, FLinearColor Color = Ink, float After = 8.f,
    float LineHeight = HeadingLineHeight, ETextJustify::Type Justify = ETextJustify::Left)
{
    Stack->AddChildToVerticalBox(MakeInkText(Tree, Value, Pixels, bMedium, bWrap, Color, LineHeight, Justify))
        ->SetPadding(FMargin(0.f, 0.f, 0.f, After));
}

void AddRule(UWidgetTree* Tree, UVerticalBox* Stack, float After = 14.f,
    FLinearColor Color = Rule, float HalfThickness = 0.85f)
{
    auto* R = Tree->ConstructWidget<UBorder>();
    R->SetBrushColor(Color);
    R->SetPadding(FMargin(0.f, HalfThickness));
    Stack->AddChildToVerticalBox(R)->SetPadding(FMargin(0.f, 0.f, 0.f, After));
}

void AddDoubleRule(UWidgetTree* Tree, UVerticalBox* Stack, float After = 14.f)
{
    AddRule(Tree, Stack, 3.f, Rule, 1.0f);
    AddRule(Tree, Stack, After, SoftRule, 0.55f);
}

void AddSectionHeader(UWidgetTree* Tree, UVerticalBox* Stack, const FString& TitleText, float After = 10.f)
{
    auto* Row = Tree->ConstructWidget<UHorizontalBox>();
    Stack->AddChildToVerticalBox(Row)->SetPadding(FMargin(0.f, 2.f, 0.f, After));

    auto* Diamond = MakeInkText(Tree, TEXT("◆"), 21.f, false, false, Ochre);
    Row->AddChildToHorizontalBox(Diamond)->SetVerticalAlignment(VAlign_Center);

    auto* Gap = Tree->ConstructWidget<USpacer>();
    Gap->SetSize(FVector2D(9.f, 1.f));
    Row->AddChildToHorizontalBox(Gap);

    auto* Label = MakeInkText(Tree, TitleText, 29.f, true, false, Title);
    Row->AddChildToHorizontalBox(Label)->SetVerticalAlignment(VAlign_Center);

    auto* TailGap = Tree->ConstructWidget<USpacer>();
    TailGap->SetSize(FVector2D(12.f, 1.f));
    Row->AddChildToHorizontalBox(TailGap);

    auto* Line = Tree->ConstructWidget<UBorder>();
    Line->SetBrushColor(SoftRule);
    Line->SetPadding(FMargin(0.f, 0.75f));
    auto* LineSlot = Row->AddChildToHorizontalBox(Line);
    LineSlot->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
    LineSlot->SetVerticalAlignment(VAlign_Center);
}

UBorder* AddAccentNote(UWidgetTree* Tree, UVerticalBox* Parent, FLinearColor RailColor,
    UVerticalBox*& OutInner, FMargin InnerPad = FMargin(14.f, 10.f, 14.f, 10.f), float After = 10.f)
{
    auto* Card = Tree->ConstructWidget<UBorder>();
    Card->SetBrushColor(TintSurface);
    Card->SetPadding(FMargin(0.f));
    Parent->AddChildToVerticalBox(Card)->SetPadding(FMargin(0.f, 0.f, 0.f, After));

    auto* Row = Tree->ConstructWidget<UHorizontalBox>();
    Card->SetContent(Row);

    auto* Rail = Tree->ConstructWidget<UBorder>();
    Rail->SetBrushColor(RailColor);
    auto* RailBox = Tree->ConstructWidget<USizeBox>();
    RailBox->SetWidthOverride(4.f);
    RailBox->SetContent(Rail);
    Row->AddChildToHorizontalBox(RailBox)->SetVerticalAlignment(VAlign_Fill);

    OutInner = Tree->ConstructWidget<UVerticalBox>();
    auto* InnerSlot = Row->AddChildToHorizontalBox(OutInner);
    InnerSlot->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
    InnerSlot->SetPadding(InnerPad);
    return Card;
}

void AddFolioFooter(UWidgetTree* Tree, UVerticalBox* Stack, int32 FolioNum, int32 TotalFolios, const FString& RunningLabel)
{
    auto* Spring = Tree->ConstructWidget<USpacer>();
    Stack->AddChildToVerticalBox(Spring)->SetSize(FSlateChildSize(ESlateSizeRule::Fill));

    AddRule(Tree, Stack, 8.f, SoftRule, 0.65f);
    auto* Row = Tree->ConstructWidget<UHorizontalBox>();
    Stack->AddChildToVerticalBox(Row);

    auto* LeftTxt = Row->AddChildToHorizontalBox(MakeInkText(Tree, RunningLabel, 23.f, false, false, Muted));
    LeftTxt->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
    LeftTxt->SetVerticalAlignment(VAlign_Center);

    const FString NumStr = TotalFolios > 0
        ? FString::Printf(TEXT("第 %02d / %02d 页"), FolioNum, TotalFolios)
        : FString::Printf(TEXT("第 %02d 页"), FolioNum);
    Row->AddChildToHorizontalBox(MakeInkText(Tree, NumStr, 23.5f, true, false, Ochre))
        ->SetVerticalAlignment(VAlign_Center);
}

FString ResolveItemDisplayName(UColdSteelStatusModel* Model, const FString& Def)
{
    if (!Model || Def.IsEmpty()) return Def;
    const FString Name = ColdSteelInventory::Text(Model->CreateItem(Def, 1), TEXT("name"));
    return Name.IsEmpty() ? Def : Name;
}

FString ResolveDishManualSummary(const FCookingRecipe& R, UColdSteelStatusModel* Model)
{
    if (!R.ManualSummary.IsEmpty()) return R.ManualSummary;
    if (Model && !R.Output.IsEmpty())
    {
        const FString DishDesc = ColdSteelInventory::Text(Model->CreateItem(R.Output, 1), TEXT("desc"));
        if (!DishDesc.IsEmpty()) return DishDesc;
    }
    return R.Description;
}

FString ChefTipForRecipe(const FCookingRecipe& R)
{
    if (R.Id == TEXT("cook_tomato_scrambled_eggs"))
    {
        return TEXT("「热锅冷油先滑嫩蛋，待番茄炒出琥珀红汁再合拢颠匀，火候莫逾 210°C，方得金黄滑嫩。」— 巴纳比主厨");
    }
    if (R.Id == TEXT("cook_tomato_stir_fry_pork"))
    {
        return TEXT("「肉块切满四刀断筋易熟；先淋清油润锅防粘，中旺火快颠六勺锁住肉汁锅气，切忌焦底。」— 巴纳比主厨");
    }
    if (R.Id == TEXT("cook_vegetable_meat_soup") || R.Id == TEXT("cook_hunter_pot_stew"))
    {
        return TEXT("「肉排、土豆与番茄同盐全数先入砂锅，开文/中火合盖翻转沙漏，12–16 秒黄金窗盛汤最鲜。」— 巴纳比主厨");
    }
    if (R.Id == TEXT("cook_crystal_dumplings"))
    {
        return TEXT("「生肉细剁五刀成馅，磨坊细面免切直接入砂锅；合盖守稳中火旺汽（92–104°C），20–25 秒黄金窗揭盖方得皮薄晶莹、弹嫩多汁。」— 巴纳比主厨");
    }
    if (R.Method != ECookingMethod::StirFry && R.MethodLabel.Contains(TEXT("蒸")))
    {
        return TEXT("「蒸煮贵在盖严汽足、火候稳匀，守住沙漏黄金窗准点揭盖，方能锁住鲜嫩本味。」— 巴纳比主厨");
    }
    return R.Method == ECookingMethod::StirFry
        ? TEXT("「爆炒贵在油润锅热、起落利落，守住目标温区与颠勺节奏即可锁住鲜香锅气。」— 巴纳比主厨")
        : TEXT("「慢炖贵在火候温润、汤面微沸，耐心收浓鲜汁而不焦底，滋味自然醇厚。」— 巴纳比主厨");
}

FString UtensilKeyForStep(const FCookingRecipe& R, const FCookingRecipeStep& Step)
{
    if (Step.Action == TEXT("chop"))   return TEXT("cleaver");
    if (Step.Action == TEXT("heat"))   return TEXT("hearth");
    if (Step.Action == TEXT("add"))    return Step.Item;
    if (Step.Action == TEXT("toss"))   return TEXT("wok");
    if (Step.Action == TEXT("simmer")) return TEXT("method_simmer_stew");
    if (Step.Action == TEXT("plate"))  return TEXT("platter");
    return R.Method == ECookingMethod::StirFry ? TEXT("wok") : TEXT("method_simmer_stew");
}

FString StepCategoryLabel(const FCookingRecipe& R, const FCookingRecipeStep& Step)
{
    if (Step.Action == TEXT("chop"))   return TEXT("备菜切配");
    if (Step.Action == TEXT("heat"))   return TEXT("开火控温");
    if (Step.Action == TEXT("add"))    return TEXT("依序下料");
    if (Step.Action == TEXT("toss"))   return TEXT("颠勺出锅气");
    if (Step.Action == TEXT("simmer")) return R.MethodLabel.Contains(TEXT("蒸")) ? TEXT("旺汽蒸煮") : TEXT("慢炖入味");
    if (Step.Action == TEXT("plate"))  return TEXT("起锅装盘");
    return TEXT("烹制工序");
}

FLinearColor StepCategoryColor(const FCookingRecipeStep& Step)
{
    if (Step.Action == TEXT("heat"))   return Rust;
    if (Step.Action == TEXT("add"))    return Herb;
    if (Step.Action == TEXT("chop"))   return Title;
    if (Step.Action == TEXT("plate"))  return Ochre;
    return Rust;
}
} // namespace

void UColdSteelCookingBookWidget::NativeOnInitialized()
{
    Super::NativeOnInitialized();
    SetVisibility(ESlateVisibility::HitTestInvisible);

    auto* Root = WidgetTree->ConstructWidget<UOverlay>();
    WidgetTree->RootWidget = Root;

    // Layer 0: Full-bleed 3K Antique European Botanical Parchment (fills 2048x1536 logical canvas cleanly at 1.5x DPI -> 3072x2304!)
    PaperBackground = WidgetTree->ConstructWidget<UImage>();
    if (auto* PaperTex = Cast<UTexture2D>(CookingManualArtwork::Paper().TryLoad()))
    {
        PaperBackground->SetBrushFromTexture(PaperTex, false);
        PaperBackground->SetDesiredSizeOverride(FVector2D(PageWidth * 2.f, PageHeight));
    }
    auto* BgSlot = Root->AddChildToOverlay(PaperBackground);
    BgSlot->SetHorizontalAlignment(HAlign_Fill);
    BgSlot->SetVerticalAlignment(VAlign_Fill);

    // Layer 1: Twin 1024x1536 Folio Columns padded squarely INSIDE the Baroque inner double-hairline frame!
    auto* Spread = WidgetTree->ConstructWidget<UHorizontalBox>();
    auto* SpreadSlot = Root->AddChildToOverlay(Spread);
    SpreadSlot->SetHorizontalAlignment(HAlign_Fill);
    SpreadSlot->SetVerticalAlignment(VAlign_Fill);

    LeftPage  = WidgetTree->ConstructWidget<UVerticalBox>();
    RightPage = WidgetTree->ConstructWidget<UVerticalBox>();
    auto* L = Spread->AddChildToHorizontalBox(LeftPage);
    L->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
    L->SetPadding(FMargin(LeftOuterPad, TopPad, LeftInnerPad, BottomPad));
    auto* R = Spread->AddChildToHorizontalBox(RightPage);
    R->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
    R->SetPadding(FMargin(RightInnerPad, TopPad, RightOuterPad, BottomPad));
}

UTexture2D* UColdSteelCookingBookWidget::LoadFallbackIcon(const FString& Def, UColdSteelStatusModel* Model)
{
    if (Def.IsEmpty() || !Model) return nullptr;
    if (auto* Cached = FallbackIconCache.Find(Def); Cached && *Cached)
    {
        return *Cached;
    }
    const FString Rel = ColdSteelInventory::Text(Model->CreateItem(Def, 1), TEXT("ue_icon"));
    if (Rel.IsEmpty()) return nullptr;
    const FString FullPath = FPaths::ProjectContentDir() / TEXT("ColdSteelData") / Rel;
    if (UTexture2D* Tex = FImageUtils::ImportFileAsTexture2D(FullPath))
    {
        FallbackIconCache.Add(Def, Tex);
        return Tex;
    }
    return nullptr;
}

void UColdSteelCookingBookWidget::Configure(const FCookingManualView& View)
{
    if (!LeftPage || !RightPage) return;
    // Refresh parchment if async-loaded after initial construct
    if (PaperBackground)
    {
        if (auto* PaperTex = Cast<UTexture2D>(CookingManualArtwork::Paper().ResolveObject()))
        {
            PaperBackground->SetBrushFromTexture(PaperTex, false);
            PaperBackground->SetDesiredSizeOverride(FVector2D(PageWidth * 2.f, PageHeight));
        }
    }
    LeftPage->ClearChildren();
    RightPage->ClearChildren();

    if (View.bContents)
    {
        BuildContentsSpread(View);
    }
    else
    {
        BuildRecipeSpread(View);
    }
}

void UColdSteelCookingBookWidget::BuildContentsSpread(const FCookingManualView& View)
{
    auto* Tree = WidgetTree.Get();
    auto* GI = GetGameInstance();
    auto* Model = GI ? GI->GetSubsystem<UColdSteelStatusModel>() : nullptr;

    auto MakeEtchingBox = [this, Tree, Model](const FString& Key, float W, float H) -> USizeBox*
    {
        auto* Img = Tree->ConstructWidget<UImage>();
        UTexture2D* Tex = Cast<UTexture2D>(CookingManualArtwork::ForItemOrKey(Key).TryLoad());
        if (!Tex) Tex = LoadFallbackIcon(Key, Model);
        if (Tex) Img->SetBrushFromTexture(Tex, true);
        else Img->SetVisibility(ESlateVisibility::Hidden);
        auto* Fit = Tree->ConstructWidget<UScaleBox>();
        Fit->SetStretch(EStretch::ScaleToFit);
        Fit->SetContent(Img);
        auto* Box = Tree->ConstructWidget<USizeBox>();
        Box->SetWidthOverride(W);
        Box->SetHeightOverride(H);
        Box->SetContent(Fit);
        return Box;
    };

    // --- LEFT PAGE: Heirloom Title Page + Master-Chef Guild Crest + Reading Guide (V2 Enlarged +1 Typography!) ---
    AddInkLine(Tree, LeftPage, TEXT("林溪镇灶房珍藏 · 巴纳比主厨辑录"), 27.f, false, false, Ochre, 8.f, MetaLineHeight, ETextJustify::Center);
    AddInkLine(Tree, LeftPage, TEXT("主 厨 手 记"), 64.f, true, false, Title, 8.f, HeadingLineHeight, ETextJustify::Center);
    AddInkLine(Tree, LeftPage, TEXT("炉 火 与 百 味 录"), 34.f, false, false, Muted, 14.f, MetaLineHeight, ETextJustify::Center);
    AddDoubleRule(Tree, LeftPage, 20.f);

    // Centered Master-Chef Guild Crest (1024x1024 lossless RGBA etching!)
    auto* CrestWrap = Tree->ConstructWidget<UHorizontalBox>();
    LeftPage->AddChildToVerticalBox(CrestWrap)->SetPadding(FMargin(0.f, 4.f, 0.f, 18.f));
    CrestWrap->AddChildToHorizontalBox(Tree->ConstructWidget<USpacer>())->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
    CrestWrap->AddChildToHorizontalBox(MakeEtchingBox(TEXT("crest"), 290.f, 290.f));
    CrestWrap->AddChildToHorizontalBox(Tree->ConstructWidget<USpacer>())->SetSize(FSlateChildSize(ESlateSizeRule::Fill));

    AddInkLine(Tree, LeftPage,
        TEXT("「刀工见心性，火候见功底。凡入林溪灶房者，谨记刀数、下料次第与锅温缓急，方能烹出暖胃佳肴。」"),
        27.f, false, true, Ink, 22.f, BodyLineHeight, ETextJustify::Center);

    UVerticalBox* GuideInner = nullptr;
    AddAccentNote(Tree, LeftPage, Ochre, GuideInner, FMargin(18.f, 14.f, 18.f, 14.f), 0.f);
    AddInkLine(Tree, GuideInner, TEXT("翻阅指引"), 29.f, true, false, Title, 8.f);
    AddInkLine(Tree, GuideInner, TEXT("· 点击右侧目录条目直达对应菜谱"), 26.f, false, false, Ink, 5.f, MetaLineHeight);
    AddInkLine(Tree, GuideInner, TEXT("· 拖动或点击纸页左右翻页，滚轮 / 方向键亦可"), 26.f, false, false, Ink, 5.f, MetaLineHeight);
    AddInkLine(Tree, GuideInner, TEXT("· 左上「目录」丝带回卷首 · 右上「末页」丝带跳终篇"), 26.f, false, false, Ink, 5.f, MetaLineHeight);
    AddInkLine(Tree, GuideInner, TEXT("· 右键 / Esc / 点击空白处合上手册"), 26.f, false, false, Herb, 0.f, MetaLineHeight);

    AddFolioFooter(Tree, LeftPage, View.FirstFolio, View.TotalFolios, TEXT("主厨手记 · 卷首"));

    // --- RIGHT PAGE: Interactive Clickable Recipe Directory (Exact ContentsHeading & ContentsRow!) ---
    auto* HeadBox = Tree->ConstructWidget<USizeBox>();
    HeadBox->SetHeightOverride(ContentsHeading);
    RightPage->AddChildToVerticalBox(HeadBox);
    auto* HeadStack = Tree->ConstructWidget<UVerticalBox>();
    HeadBox->SetContent(HeadStack);
    AddInkLine(Tree, HeadStack, TEXT("卷首索引 · 点击菜名直达该页"), 27.f, false, false, Ochre, 6.f);
    AddInkLine(Tree, HeadStack, TEXT("菜谱总目"), 54.f, true, false, Title, 12.f);
    AddDoubleRule(Tree, HeadStack, 0.f);

    for (int32 Row = 0; Row < ContentsRows; ++Row)
    {
        const int32 Idx = View.Spread * ContentsRows + Row;
        auto* RowBox = Tree->ConstructWidget<USizeBox>();
        RowBox->SetHeightOverride(ContentsRow);
        RightPage->AddChildToVerticalBox(RowBox);
        if (!View.Chapters.IsValidIndex(Idx)) continue;

        const FCookingManualContentsEntry& Entry = View.Chapters[Idx];
        auto* RowVert = Tree->ConstructWidget<UVerticalBox>();
        RowBox->SetContent(RowVert);

        auto* HRow = Tree->ConstructWidget<UHorizontalBox>();
        auto* HSlot = RowVert->AddChildToVerticalBox(HRow);
        HSlot->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
        HSlot->SetPadding(FMargin(0.f, 8.f, 0.f, 8.f));

        // Enlarged 112px sepia dish etching!
        auto* ThumbSlot = HRow->AddChildToHorizontalBox(MakeEtchingBox(Entry.DishOutput, 112.f, 112.f));
        ThumbSlot->SetVerticalAlignment(VAlign_Center);
        ThumbSlot->SetPadding(FMargin(0.f, 0.f, 16.f, 0.f));

        // Center text stack: index + name + right-aligned folio pointer on Title row (prevents meta collision!)
        auto* TextCol = Tree->ConstructWidget<UVerticalBox>();
        auto* TextSlot = HRow->AddChildToHorizontalBox(TextCol);
        TextSlot->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
        TextSlot->SetVerticalAlignment(VAlign_Center);

        auto* TitleLine = Tree->ConstructWidget<UHorizontalBox>();
        TextCol->AddChildToVerticalBox(TitleLine)->SetPadding(FMargin(0.f, 0.f, 0.f, 6.f));
        TitleLine->AddChildToHorizontalBox(MakeInkText(Tree, FString::Printf(TEXT("%02d  "), Idx + 1), 29.f, true, false, Ochre))
            ->SetVerticalAlignment(VAlign_Center);
        auto* NameSlot = TitleLine->AddChildToHorizontalBox(MakeInkText(Tree, Entry.Title, 36.f, true, false, Entry.bUnlocked ? Title : Muted));
        NameSlot->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
        NameSlot->SetVerticalAlignment(VAlign_Center);
        TitleLine->AddChildToHorizontalBox(MakeInkText(Tree, FString::Printf(TEXT("第 %02d 页 ▸"), Entry.FirstFolio), 26.f, true, false, Ochre))
            ->SetVerticalAlignment(VAlign_Center);

        AddInkLine(Tree, TextCol, Entry.Meta, 25.f, false, false, Muted, 5.f, MetaLineHeight);

        const FLinearColor StatusCol = !Entry.bUnlocked ? Rust : (Entry.bCanCook ? Herb : Ochre);
        AddInkLine(Tree, TextCol, Entry.StatusTag, 25.f, true, false, StatusCol, 0.f, MetaLineHeight);

        AddRule(Tree, RowVert, 0.f, SoftRule, 0.65f);
    }

    AddFolioFooter(Tree, RightPage, View.FirstFolio + 1, View.TotalFolios, TEXT("主厨手记 · 目录"));
}

void UColdSteelCookingBookWidget::BuildRecipeSpread(const FCookingManualView& View)
{
    auto* Tree = WidgetTree.Get();
    auto* GI = GetGameInstance();
    auto* Cooking = GI ? GI->GetSubsystem<UColdSteelCookingSystem>() : nullptr;
    auto* Model   = GI ? GI->GetSubsystem<UColdSteelStatusModel>()   : nullptr;
    const FCookingRecipe& R = View.Recipe;
    const bool bStir = (R.Method == ECookingMethod::StirFry);

    auto MakeEtchingBox = [this, Tree, Model](const FString& Key, float W, float H) -> USizeBox*
    {
        auto* Img = Tree->ConstructWidget<UImage>();
        UTexture2D* Tex = Cast<UTexture2D>(CookingManualArtwork::ForItemOrKey(Key).TryLoad());
        if (!Tex) Tex = LoadFallbackIcon(Key, Model);
        if (Tex) Img->SetBrushFromTexture(Tex, true);
        else Img->SetVisibility(ESlateVisibility::Hidden);
        auto* Fit = Tree->ConstructWidget<UScaleBox>();
        Fit->SetStretch(EStretch::ScaleToFit);
        Fit->SetContent(Img);
        auto* Box = Tree->ConstructWidget<USizeBox>();
        Box->SetWidthOverride(W);
        Box->SetHeightOverride(H);
        Box->SetContent(Fit);
        return Box;
    };

    // =========================================================================
    // LEFT PAGE: Enlarged Title + 304px Hero Dish + Concise 2-Line Food Intro + Enlarged Pantry + Buffs
    // =========================================================================
    const FString Eyebrow = FString::Printf(TEXT("%s菜谱  ·  厨艺 Lv.%d  ·  %s"),
        *R.MethodLabel, R.RequiredChefLevel, R.Difficulty.IsEmpty() ? TEXT("家常") : *R.Difficulty);
    AddInkLine(Tree, LeftPage, Eyebrow, 26.f, false, false, Ochre, 4.f, MetaLineHeight, ETextJustify::Center);
    AddInkLine(Tree, LeftPage, R.Name, 56.f, true, false, Title, 6.f, HeadingLineHeight, ETextJustify::Center);

    const bool bSteam = !bStir && R.MethodLabel.Contains(TEXT("蒸"));
    const FString SubMeta = bStir
        ? FString::Printf(TEXT("熟铁炒锅 · 颠勺成菜 · %s"), *View.StatusTag)
        : (bSteam
            ? FString::Printf(TEXT("粗陶砂锅 · 沙漏长蒸 · %s"), *View.StatusTag)
            : FString::Printf(TEXT("粗陶砂锅 · 沙漏慢炖 · %s"), *View.StatusTag));
    AddInkLine(Tree, LeftPage, SubMeta, 26.f, true, false, View.bUnlocked ? (View.bCanCook ? Herb : Ochre) : Rust, 10.f, MetaLineHeight, ETextJustify::Center);
    AddDoubleRule(Tree, LeftPage, 12.f);

    // Centered Hero Dish Pen-and-Watercolor Etching (enlarged 304px from 1024x1024 lossless!)
    auto* DishRow = Tree->ConstructWidget<UHorizontalBox>();
    LeftPage->AddChildToVerticalBox(DishRow)->SetPadding(FMargin(0.f, 0.f, 0.f, 10.f));
    DishRow->AddChildToHorizontalBox(Tree->ConstructWidget<USpacer>())->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
    DishRow->AddChildToHorizontalBox(MakeEtchingBox(R.Output, 304.f, 304.f));
    DishRow->AddChildToHorizontalBox(Tree->ConstructWidget<USpacer>())->SetSize(FSlateChildSize(ESlateSizeRule::Fill));

    // Concise culinary food summary (replaces old mechanical tutorial text!)
    const FString FoodSummary = ResolveDishManualSummary(R, Model);
    if (!FoodSummary.IsEmpty())
    {
        AddInkLine(Tree, LeftPage, FoodSummary, 26.f, false, true, Muted, 14.f, 1.32f, ETextJustify::Center);
    }

    // Fresh Pantry & Seasonings Checklist (town global warehouse+bag vs out-of-town backpack-only!)
    const FString PantryHeading = View.bIncludeWarehouse
        ? TEXT("备料与调料（城镇全局 · 背包 + 仓库）")
        : TEXT("备料与调料（城外 · 仅检测背包）");
    AddSectionHeader(Tree, LeftPage, PantryHeading, 8.f);
    for (int32 I = 0; I < R.Inputs.Num(); ++I)
    {
        const auto& In = R.Inputs[I];
        const int64 Have = Cooking ? Cooking->FreshInputCount(Model, In, View.bIncludeWarehouse) : 0;
        const int64 WhHave = (Cooking && View.bIncludeWarehouse) ? Cooking->FreshWarehouseInputCount(Model, In) : 0;
        const bool bOk = (Have >= In.Count);
        const FString VisualDef = Cooking ? Cooking->ResolveVisualItemForInput(Model, In, View.bIncludeWarehouse) : In.Item;
        FString LabelStr = Cooking ? Cooking->InputDisplayName(Model, In) : ResolveItemDisplayName(Model, In.Item);
        if (WhHave > 0)
        {
            LabelStr += FString::Printf(TEXT("  （含仓 %lld）"), WhHave);
        }

        auto* Row = Tree->ConstructWidget<UHorizontalBox>();
        LeftPage->AddChildToVerticalBox(Row)->SetPadding(FMargin(0.f, 3.f, 0.f, 6.f));

        Row->AddChildToHorizontalBox(MakeEtchingBox(VisualDef, 56.f, 56.f))->SetPadding(FMargin(0.f, 0.f, 14.f, 0.f));

        auto* NameSlot = Row->AddChildToHorizontalBox(MakeInkText(Tree, LabelStr, 29.f, true, false, Ink));
        NameSlot->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
        NameSlot->SetVerticalAlignment(VAlign_Center);

        const FString CntStr = FString::Printf(TEXT("%lld / %lld  %s"), Have, In.Count, bOk ? TEXT("✓") : TEXT("缺"));
        Row->AddChildToHorizontalBox(MakeInkText(Tree, CntStr, 28.f, true, false, bOk ? Herb : Rust))
            ->SetVerticalAlignment(VAlign_Center);

        if (I + 1 < R.Inputs.Num())
        {
            AddRule(Tree, LeftPage, 5.f, SoftRule, 0.5f);
        }
    }

    // Coexisting Dish Buffs Card (dynamically formatted from StatKey + Magnitude, zero invented aliases!)
    if (!R.Buffs.IsEmpty())
    {
        auto* BuffGap = Tree->ConstructWidget<USpacer>();
        BuffGap->SetSize(FVector2D(1.f, 10.f));
        LeftPage->AddChildToVerticalBox(BuffGap);

        UVerticalBox* BuffInner = nullptr;
        AddAccentNote(Tree, LeftPage, Herb, BuffInner, FMargin(16.f, 10.f, 16.f, 10.f), 0.f);
        const int32 HeaderDurSec = FMath::Max(1, FMath::RoundToInt(R.Buffs[0].DurationSeconds));
        AddInkLine(Tree, BuffInner,
            FString::Printf(TEXT("成菜增益（%d 秒共存 · 精制×1.15 / 珍馐×1.30）"), HeaderDurSec),
            24.f, true, false, Herb, 5.f);
        for (const auto& B : R.Buffs)
        {
            const int32 ItemDurSec = FMath::Max(1, FMath::RoundToInt(B.DurationSeconds));
            const FString EffectStr = UColdSteelCookingSystem::FormatBuffEffectText(B.StatKey, B.Magnitude);
            const FString BLine = (ItemDurSec != HeaderDurSec)
                ? FString::Printf(TEXT("· %s（%d 秒）"), *EffectStr, ItemDurSec)
                : FString::Printf(TEXT("· %s"), *EffectStr);
            AddInkLine(Tree, BuffInner, BLine, 28.f, true, false, Ink, 3.f, MetaLineHeight);
        }
    }

    AddFolioFooter(Tree, LeftPage, View.FirstFolio, View.TotalFolios, FString::Printf(TEXT("主厨手记 · %s"), *R.Name));

    // =========================================================================
    // RIGHT PAGE: Enlarged Header + Utensil Etching + Roomy Enlarged Steps (3-Col Strip Removed!) + Chef Tip
    // =========================================================================
    auto* RightTop = Tree->ConstructWidget<UHorizontalBox>();
    RightPage->AddChildToVerticalBox(RightTop)->SetPadding(FMargin(0.f, 0.f, 0.f, 6.f));

    auto* RightTitleCol = Tree->ConstructWidget<UVerticalBox>();
    auto* RTCSlot = RightTop->AddChildToHorizontalBox(RightTitleCol);
    RTCSlot->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
    RTCSlot->SetVerticalAlignment(VAlign_Center);
    AddInkLine(Tree, RightTitleCol, TEXT("烹饪技艺 · 灶台实操要领"), 26.f, false, false, Ochre, 4.f);
    AddInkLine(Tree, RightTitleCol, TEXT("火候与工序"), 50.f, true, false, Title, 0.f);

    RightTop->AddChildToHorizontalBox(MakeEtchingBox(bStir ? TEXT("wok") : TEXT("method_simmer_stew"), 114.f, 114.f))
        ->SetVerticalAlignment(VAlign_Center);

    AddDoubleRule(Tree, RightPage, 14.f);

    // Numbered Illustrated Steps (3-column telemetry strip removed -> +125px height + expanded frame -> enlarged +30% step readability!)
    AddSectionHeader(Tree, RightPage, TEXT("标准工序（依序操作免失误）"), 8.f);

    const int32 StepCount = R.Steps.Num();
    const bool bDense   = (StepCount >= 8);
    const bool bCompact = (StepCount >= 6);
    const float IconSz  = bDense ? 48.f : (bCompact ? 54.f : 60.f);
    const float StepPx  = bDense ? 26.5f : (bCompact ? 28.f : 30.f);
    const float CatPx   = bDense ? 21.f : 22.5f;
    const float GapPx   = bDense ? 3.5f : (bCompact ? 6.0f : 8.5f);
    const float NumPx   = bDense ? 26.f : 28.f;

    for (int32 I = 0; I < StepCount; ++I)
    {
        const FCookingRecipeStep& St = R.Steps[I];
        auto* StepRow = Tree->ConstructWidget<UHorizontalBox>();
        RightPage->AddChildToVerticalBox(StepRow)->SetPadding(FMargin(0.f, 1.f, 0.f, GapPx));

        // Step index badge ("01")
        auto* NumBox = Tree->ConstructWidget<USizeBox>();
        NumBox->SetWidthOverride(bDense ? 42.f : 46.f);
        NumBox->SetContent(MakeInkText(Tree, FString::Printf(TEXT("%02d"), I + 1), NumPx, true, false, Ochre));
        StepRow->AddChildToHorizontalBox(NumBox)->SetVerticalAlignment(VAlign_Center);

        // Contextual sepia etching icon (cleaver / hearth / ingredient / wok / platter)
        auto* ArtSlot = StepRow->AddChildToHorizontalBox(MakeEtchingBox(UtensilKeyForStep(R, St), IconSz, IconSz));
        ArtSlot->SetVerticalAlignment(VAlign_Center);
        ArtSlot->SetPadding(FMargin(2.f, 0.f, 12.f, 0.f));

        // Step category + readable instruction text
        auto* BodyCol = Tree->ConstructWidget<UVerticalBox>();
        auto* BodySlot = StepRow->AddChildToHorizontalBox(BodyCol);
        BodySlot->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
        BodySlot->SetVerticalAlignment(VAlign_Center);

        FString Detail = St.Label;
        if (St.Action == TEXT("chop") && St.TargetCuts > 0 && !Detail.Contains(TEXT("刀")))
        {
            Detail += FString::Printf(TEXT("（%d 刀）"), St.TargetCuts);
        }
        auto* CatTxt = MakeInkText(Tree, StepCategoryLabel(R, St), CatPx, true, false, StepCategoryColor(St));
        BodyCol->AddChildToVerticalBox(CatTxt)->SetPadding(FMargin(0.f, 0.f, 0.f, 1.f));

        auto* DescTxt = MakeInkText(Tree, Detail, StepPx, false, true, Ink, bDense ? 1.16f : 1.24f, ETextJustify::Left, ContentWidth - IconSz - 60.f);
        BodyCol->AddChildToVerticalBox(DescTxt);

        if (I + 1 < StepCount)
        {
            AddRule(Tree, RightPage, GapPx, SoftRule, 0.5f);
        }
    }

    // Chef Barnaby's Archival Tip Card (enlarged 23.5px!)
    auto* TipGap = Tree->ConstructWidget<USpacer>();
    TipGap->SetSize(FVector2D(1.f, bDense ? 8.f : 12.f));
    RightPage->AddChildToVerticalBox(TipGap);

    UVerticalBox* TipInner = nullptr;
    AddAccentNote(Tree, RightPage, Rust, TipInner, FMargin(16.f, bDense ? 8.f : 10.f, 16.f, bDense ? 8.f : 10.f), 0.f);
    auto* TipTxt = MakeInkText(Tree, ChefTipForRecipe(R), bDense ? 23.5f : 25.f, false, true, Muted, 1.26f, ETextJustify::Left, ContentWidth - 40.f);
    TipInner->AddChildToVerticalBox(TipTxt);

    AddFolioFooter(Tree, RightPage, View.FirstFolio + 1, View.TotalFolios, FString::Printf(TEXT("主厨手记 · %s"), *R.Name));
}
