#include "ColdSteelCookingBookWidget.h"
#include "../FPSGAMEPlayerController.h"
#include "CookingManualLayout.h"
#include "ColdSteelPreviewScene.h"
#include "ColdSteelStatusModel.h"
#include "ColdSteelUIStyle.h"
#include "GunsmithUIStyle.h"
#include "../Building/AlchemyManualGeometry.h"
#include "../Building/BookLeafComponent.h"
#include "../Building/CookingManualComponent.h"
#include "../Building/CookingSystem.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/SceneCaptureComponent2D.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/AssetManager.h"
#include "Engine/StaticMesh.h"
#include "Engine/StreamableManager.h"
#include "Engine/TextureCube.h"
#include "Engine/TextureRenderTarget2D.h"
#include "Engine/World.h"
#include "Framework/Application/SlateApplication.h"
#include "HAL/PlatformTime.h"
#include "Input/Reply.h"
#include "InputCoreTypes.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Rendering/DrawElements.h"
#include "Sound/SoundBase.h"
#include "Styling/CoreStyle.h"
#include "TimerManager.h"
#include "Widgets/Images/SImage.h"
#include "Widgets/Input/SButton.h"
#include "Widgets/Layout/SBackgroundBlur.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/Layout/SScaleBox.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/SLeafWidget.h"
#include "Widgets/SOverlay.h"
#include "Widgets/Text/STextBlock.h"

namespace
{
const FSoftObjectPath CookManualComposite(TEXT("/Game/UI/GunsmithWorkbench/M_WeaponPreviewResolved.M_WeaponPreviewResolved"));
const FSoftObjectPath CookManualEnv(TEXT("/Game/UI/GunsmithWorkbench/T_StudioEnvironment.T_StudioEnvironment"));
const FSoftObjectPath CookPageAudio(TEXT("/Game/Building/PotionWorkbench20261015/RuntimeV2/Audio/SW_AlchemyPage.SW_AlchemyPage"));
const FVector CookBookEye(0.0, 8.0, 85.0);
const FVector CookBookAim(0.0, 0.0, 1.7);
// Exact 1:1 aspect match (74:55 = 1.3455) between BookHostWidget and SceneCapture Target -> ZERO horizontal stretching!
constexpr float CookBookHostW  = 1480.f;
constexpr float CookBookHostH  = 1100.f;
constexpr float CookBookAspect = CookBookHostW / CookBookHostH;

/**
 * Reuses the exact New Player Tutorial breathing golden highlight frame
 * (ColdSteelInventoryPresentation / ColdSteelCharacterSheetRefresh / ColdSteelHUDNavigation)
 * to frame hovered Table-of-Contents recipe cards AND the top-left「目录」/ top-right「末页」bookmarks!
 */
class SCookingManualHoverFrame : public SLeafWidget
{
public:
    SLATE_BEGIN_ARGS(SCookingManualHoverFrame) : _Owner(nullptr) {}
        SLATE_ARGUMENT(const UColdSteelCookingBookPreviewWidget*, Owner)
    SLATE_END_ARGS()

    void Construct(const FArguments& InArgs)
    {
        Owner = InArgs._Owner;
        SetVisibility(EVisibility::HitTestInvisible);
    }

    virtual FVector2D ComputeDesiredSize(float) const override { return FVector2D::ZeroVector; }

    virtual int32 OnPaint(const FPaintArgs& Args, const FGeometry& Geo, const FSlateRect& Clip,
        FSlateWindowElementList& Out, int32 Layer, const FWidgetStyle& Style, bool bEnabled) const override
    {
        const UColdSteelCookingBookPreviewWidget* Preview = Owner.Get();
        if (!Preview) return Layer;
        const FVector2D HostSz = Geo.GetLocalSize();
        if (HostSz.X <= 10.f || HostSz.Y <= 10.f) return Layer;

        FVector2D RectMin = FVector2D::ZeroVector;
        FVector2D RectMax = FVector2D::ZeroVector;
        bool bBookmark = false;
        if (!Preview->GetActiveHoverRect(HostSz, RectMin, RectMax, bBookmark)) return Layer;

        const FVector2D Size = RectMax - RectMin;
        if (Size.X <= 4.f || Size.Y <= 4.f) return Layer;

        const float Pulse01 = 0.5f + 0.5f * FMath::Sin(float(FPlatformTime::Seconds() * 4.5));
        const FLinearColor GoldBase = ColdSteelUI::HUDGold;
        const FLinearColor GoldGlow = FLinearColor::FromSRGBColor(FColor(255, 222, 126, 255));
        const FLinearColor GoldHot  = FLinearColor::FromSRGBColor(FColor(255, 232, 163, 255));
        const FLinearColor GoldRim  = FMath::Lerp(GoldBase, GoldHot, Pulse01);
        const FLinearColor GoldFill(GoldBase.R, GoldBase.G, GoldBase.B,
            (bBookmark ? 0.11f : 0.08f) + (bBookmark ? 0.09f : 0.08f) * Pulse01);
        const float Radius = bBookmark ? 7.f : 8.f;

        auto DrawHollowGlow = [&](float ExpandPx, float CornerR, float StrokePx, const FLinearColor& Col, int32 DrawLayer)
        {
            if (Col.A <= 0.005f || StrokePx <= 0.05f) return;
            const float X0 = float(RectMin.X) - ExpandPx;
            const float Y0 = float(RectMin.Y) - ExpandPx;
            const float X1 = float(RectMax.X) + ExpandPx;
            const float Y1 = float(RectMax.Y) + ExpandPx;
            const float W = X1 - X0, H = Y1 - Y0;
            if (W <= 1.f || H <= 1.f) return;
            const float R = FMath::Clamp(CornerR, 0.f, FMath::Min(W, H) * 0.5f);
            constexpr int32 Segs = 6;
            TArray<FVector2D> Pts;
            Pts.Reserve((Segs + 1) * 4 + 1);
            auto AddArc = [&](float CX, float CY, float StartAng, float EndAng)
            {
                for (int32 I = 0; I <= Segs; ++I)
                {
                    const float Ang = FMath::Lerp(StartAng, EndAng, float(I) / float(Segs));
                    Pts.Emplace(CX + R * FMath::Cos(Ang), CY + R * FMath::Sin(Ang));
                }
            };
            AddArc(X0 + R, Y0 + R, PI, PI * 1.5f);
            AddArc(X1 - R, Y0 + R, PI * 1.5f, PI * 2.f);
            AddArc(X1 - R, Y1 - R, 0.f, PI * 0.5f);
            AddArc(X0 + R, Y1 - R, PI * 0.5f, PI);
            if (!Pts.IsEmpty()) { const FVector2D First = Pts[0]; Pts.Add(First); }
            FSlateDrawElement::MakeLines(Out, DrawLayer, Geo.ToPaintGeometry(), Pts, ESlateDrawEffect::None, Col, true, StrokePx);
        };

        // 1. Layered breathing golden outer aura (tutorial HUD/column signature!)
        DrawHollowGlow(4.5f, Radius + 3.5f, 4.2f, GoldGlow.CopyWithNewOpacity(0.22f + 0.24f * Pulse01), Layer);
        DrawHollowGlow(2.0f, Radius + 1.5f, 2.6f, GoldGlow.CopyWithNewOpacity(0.38f + 0.30f * Pulse01), Layer + 1);

        // 2. Warm tutorial gold wash + crisp primary golden rounded border (exact ColdSteelInventoryPresentation.cpp semantics!)
        const float RimStroke = 2.6f + 0.6f * Pulse01;
        FSlateBrush CardBrush = ColdSteelUI::RoundedBrush(
            GoldFill, Radius, GoldRim.CopyWithNewOpacity(0.92f + 0.08f * Pulse01), RimStroke);
        CardBrush.OutlineSettings.bUseBrushTransparency = false;
        FSlateDrawElement::MakeBox(
            Out, Layer + 2,
            Geo.ToPaintGeometry(FVector2f(Size), FSlateLayoutTransform(FVector2f(RectMin))),
            &CardBrush, ESlateDrawEffect::NoPixelSnapping, GoldFill);

        // 3. Inner bright-gold specular hairline for unmistakable readability on both bright parchment & dark silk
        DrawHollowGlow(-1.2f, FMath::Max(2.f, Radius - 1.2f), 1.2f, GoldHot.CopyWithNewOpacity(0.48f + 0.32f * Pulse01), Layer + 3);
        return Layer + 4;
    }

private:
    TWeakObjectPtr<const UColdSteelCookingBookPreviewWidget> Owner;
};
} // namespace

UColdSteelCookingBookPreviewWidget::UColdSteelCookingBookPreviewWidget(const FObjectInitializer& Initializer)
    : Super(Initializer) {}

UColdSteelCookingBookPreviewWidget::~UColdSteelCookingBookPreviewWidget() = default;

void UColdSteelCookingBookPreviewWidget::NativeOnInitialized()
{
    Super::NativeOnInitialized();
    SetIsFocusable(true);
    SetVisibility(ESlateVisibility::Visible);
}

TSharedRef<SWidget> UColdSteelCookingBookPreviewWidget::RebuildWidget()
{
    UiScale = FMath::Max(0.5f, ColdSteelUI::PixelScale(this));
    const float S = UiScale;

    BackdropBrush = ColdSteelUI::RoundedBrush(FLinearColor(0.015f, 0.018f, 0.024f, 0.72f), 0.f);
    GoldBtnStyle = FButtonStyle()
        .SetNormal(ColdSteelUI::RoundedBrush(ColdSteelUI::ExclusiveCard, ColdSteelUI::ButtonRadius / S, ColdSteelUI::HUDGold, 1.2f / S))
        .SetHovered(ColdSteelUI::RoundedBrush(ColdSteelUI::ExclusiveCardHover, ColdSteelUI::ButtonRadius / S, ColdSteelUI::HUDGoldLight, 1.2f / S))
        .SetPressed(ColdSteelUI::RoundedBrush(ColdSteelUI::ExclusiveCardPressed, ColdSteelUI::ButtonRadius / S, ColdSteelUI::HUDGold, 1.2f / S))
        .SetDisabled(ColdSteelUI::RoundedBrush(ColdSteelUI::ButtonDisabled, ColdSteelUI::ButtonRadius / S, ColdSteelUI::Border, 1.f / S));

    const FSlateFontInfo BtnFont  = GunsmithUI::TextFont(15.f / S, true);
    const FSlateFontInfo LoadFont = GunsmithUI::TextFont(20.f / S, true);
    const float BtnH = (ColdSteelUI::ActionHeight + 4.f) / S;

    BookBrush = FSlateBrush();
    BookBrush.ImageSize = FVector2D(CookBookHostW, CookBookHostH);
    BookBrush.DrawAs = Composite ? ESlateBrushDrawType::Image : ESlateBrushDrawType::NoDrawType;
    if (Composite) BookBrush.SetResourceObject(Composite);

    const TSharedRef<SCookingManualHoverFrame> HoverFrame = SNew(SCookingManualHoverFrame).Owner(this);
    // Only the translucent outline pulses while the cursor rests on a printed row.
    // Keep the much larger offscreen page and its 3D capture cached.
    if (PrintedBook) HoverFrame->ForceVolatile(true);

    TSharedRef<SOverlay> Root = SNew(SOverlay)
        // Soft dimmed frosted backdrop so the illuminated 3D leather codex stands out cleanly
        + SOverlay::Slot().HAlign(HAlign_Fill).VAlign(VAlign_Fill)
        [
            SNew(SBackgroundBlur)
            .Visibility(EVisibility::HitTestInvisible)
            .BlurStrength(6.f)
            .BlurRadius(12)
        ]
        + SOverlay::Slot().HAlign(HAlign_Fill).VAlign(VAlign_Fill)
        [
            SNew(SBorder)
            .Visibility(EVisibility::Visible)
            .BorderImage(&BackdropBrush)
            .Padding(0)
        ]
        // Maximized 3D Book Surface: exact 1:1 (1480x1100 = 74:55) match to natural 3D book aspect & SceneCapture RT!
        + SOverlay::Slot().HAlign(HAlign_Fill).VAlign(VAlign_Fill).Padding(FMargin(10.f / S, 4.f / S, 10.f / S, 18.f / S))
        [
            SNew(SScaleBox)
            .Stretch(EStretch::ScaleToFit)
            .HAlign(HAlign_Center)
            .VAlign(VAlign_Center)
            [
                SAssignNew(BookHostWidget, SBox)
                .WidthOverride(CookBookHostW)
                .HeightOverride(CookBookHostH)
                [
                    SNew(SOverlay)
                    + SOverlay::Slot().HAlign(HAlign_Fill).VAlign(VAlign_Fill)
                    [
                        SAssignNew(BookSlateImage, SImage)
                        .Visibility(EVisibility::HitTestInvisible)
                        .Image(&BookBrush)
                    ]
                    + SOverlay::Slot().HAlign(HAlign_Fill).VAlign(VAlign_Fill)
                    [
                        HoverFrame
                    ]
                    + SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Center)
                    [
                        SAssignNew(LoadingSlateText, STextBlock)
                        .Visibility(bPrepared ? EVisibility::Collapsed : EVisibility::HitTestInvisible)
                        .Font(LoadFont)
                        .ColorAndOpacity(ColdSteelUI::HUDGoldLight)
                        .Text(FText::FromString(FString::Printf(TEXT("正在摊开《%s》…"), *ReaderTitle())))
                    ]
                ]
            ]
        ];

    if (PrintedBook) return Root;

    // Stove-only action. Printed books have no action strip or reserved space.
    Root->AddSlot().HAlign(HAlign_Right).VAlign(VAlign_Bottom).Padding(0.f, 0.f, 28.f / S, 22.f / S)
        [
            SAssignNew(CookActionWrap, SBox).HeightOverride(BtnH)
            [
                SAssignNew(CookNowBtn, SButton)
                .ButtonStyle(&GoldBtnStyle)
                .OnClicked(FOnClicked::CreateUObject(this, &ThisClass::OnCookThisRecipeClicked))
                .HAlign(HAlign_Center).VAlign(VAlign_Center)
                .ContentPadding(FMargin(20.f / S, 0))
                [
                    SAssignNew(CookNowBtnText, STextBlock).Font(BtnFont).AutoWrapText(false)
                    .ColorAndOpacity(ColdSteelUI::HUDGoldLight)
                    .Text(FText::FromString(TEXT("照此菜谱起锅")))
                ]
            ]
        ];

    UpdateActionStrip();
    return Root;
}

void UColdSteelCookingBookPreviewWidget::RebuildIndexEntries()
{
    IndexEntries.Reset();
    auto* CookSys = Cooking.Get();
    auto* StatusM = Model.Get();
    if (!CookSys) return;

    const AActor* SupplyCtx = bAllowStartCooking ? CookSys->Station() : nullptr;
    bIncludeWarehouse = CookSys->CanUseWarehouseSupply(SupplyCtx);

    const int32 TocSpreads = FMath::Max(1, FMath::DivideAndRoundUp(Chapters.Num(), CookingManualLayout::ContentsRows));
    for (int32 Ch = 0; Ch < Chapters.Num(); ++Ch)
    {
        const FCookingRecipe& R = Chapters[Ch];
        const bool bUnlocked = CookSys->IsRecipeUnlocked(StatusM, R.Id);
        FString Reason;
        const bool bCan = bUnlocked && CookSys->CanCook(StatusM, R.Id, Reason, bIncludeWarehouse);

        FCookingManualContentsEntry Entry;
        Entry.RecipeId = R.Id;
        Entry.Title = R.Name;
        Entry.MethodLabel = R.MethodLabel;
        Entry.DishOutput = R.Output;
        Entry.RequiredChefLevel = R.RequiredChefLevel;
        Entry.bUnlocked = bUnlocked;
        Entry.bCanCook = bCan;
        TArray<FString> BuffTags;
        for (const auto& B : R.Buffs)
        {
            const FString StatTag = UColdSteelCookingSystem::StatEffectDisplayName(B.StatKey);
            if (!StatTag.IsEmpty()) BuffTags.AddUnique(StatTag);
        }
        Entry.Meta = BuffTags.IsEmpty()
            ? FString::Printf(TEXT("【%s】%d 步工序"), *R.MethodLabel, R.Steps.Num())
            : FString::Printf(TEXT("【%s】%d 步工序 · %s"), *R.MethodLabel, R.Steps.Num(), *FString::Join(BuffTags, TEXT(" / ")));
        Entry.StatusTag = !bUnlocked
            ? FString::Printf(TEXT("需厨艺 Lv.%d 解锁"), R.RequiredChefLevel)
            : (bCan
                ? (bIncludeWarehouse ? TEXT("备料齐备 · 城镇全局") : TEXT("备料齐备 · 背包就绪"))
                : (bIncludeWarehouse ? TEXT("库存缺料（背包+仓库）") : TEXT("背包缺料（城外）")));
        Entry.TargetSpread = TocSpreads + Ch;
        Entry.FirstFolio = Entry.TargetSpread * 2 + 1;
        IndexEntries.Add(Entry);
    }
}

void UColdSteelCookingBookPreviewWidget::RefreshPantryState()
{
    if (bClosed || !Cooking.IsValid()) return;
    RebuildIndexEntries();
    UpdateActionStrip();
    if (Manual && Manual->Ready() && !Manual->Turning())
    {
        Manual->SetView(ReaderView(RequestedPage), false);
        SettleRemaining = FMath::Max(SettleRemaining, 0.25f);
    }
}

void UColdSteelCookingBookPreviewWidget::OnModelChanged()
{
    RefreshPantryState();
}

void UColdSteelCookingBookPreviewWidget::Configure(UColdSteelCookingSystem* InCooking, UColdSteelStatusModel* InModel, FName InitialRecipeId, bool bInAllowStartCooking)
{
    if (bReleased || !InCooking) return;
    if (auto* World = GetWorld()) World->GetTimerManager().ClearTimer(PreviewExpiry);

    if (Model.IsValid() && ModelChangedHandle.IsValid() && Model.Get() != InModel)
    {
        Model->OnChanged.Remove(ModelChangedHandle);
        ModelChangedHandle.Reset();
    }
    Cooking = InCooking;
    Model   = InModel;
    if (InModel && !ModelChangedHandle.IsValid())
    {
        ModelChangedHandle = InModel->OnChanged.AddUObject(this, &ThisClass::OnModelChanged);
    }
    bAllowStartCooking = bInAllowStartCooking;
    bClosed = false;
    HoveredBookmark = INDEX_NONE;
    HoveredContentsRow = INDEX_NONE;
    CancelInteraction();

    if (LoadingSlateText && !Manual)
    {
        LoadingSlateText->SetText(FText::FromString(FString::Printf(TEXT("正在摊开《%s》…"), *ReaderTitle())));
        LoadingSlateText->SetVisibility(EVisibility::HitTestInvisible);
    }

    Chapters = InCooking->Recipes();
    Contents.Reset();
    RequestedPage = 0;

    // 1. Table of Contents spreads (right page holds up to ContentsRows=5 recipes per spread!)
    const int32 TocSpreads = FMath::Max(1, FMath::DivideAndRoundUp(Chapters.Num(), CookingManualLayout::ContentsRows));
    for (int32 P = 0; P < TocSpreads; ++P)
    {
        Contents.Add({INDEX_NONE, P});
    }

    // 2. One full 2-page artisanal spread per recipe + live town-aware pantry evaluation!
    RebuildIndexEntries();
    for (int32 Ch = 0; Ch < Chapters.Num(); ++Ch)
    {
        if (InitialRecipeId != NAME_None && Chapters[Ch].Id == InitialRecipeId && IndexEntries.IsValidIndex(Ch))
        {
            RequestedPage = IndexEntries[Ch].TargetSpread;
        }
        Contents.Add({Ch, 0});
    }

    StartPreview();
}

FString UColdSteelCookingBookPreviewWidget::ReaderTitle() const
{
    return PrintedBook ? PrintedBook->Title : FString(TEXT("主厨手记"));
}

bool UColdSteelCookingBookPreviewWidget::CanReplacePrint() const
{
    return !bClosed && !bPointerHeld && !bDraggingPage && (!Manual || !Manual->Turning());
}

void UColdSteelCookingBookPreviewWidget::RedrawPrintedSpread(uint32 Revision)
{
    if (!CanReplacePrint() || !PrintedBook || !Manual || !Manual->Ready()) return;
    FCookingManualView View=ReaderView(RequestedPage);
    View.PantrySignature=Revision;
    Manual->SetView(View, false);
    SettleRemaining = 0.25f;
}

void UColdSteelCookingBookPreviewWidget::ConfigurePrintedBook(TSharedRef<const FPrintedManual> Book)
{
    ConfigurePrintedBook(Book,0);
}

void UColdSteelCookingBookPreviewWidget::ConfigurePrintedBook(TSharedRef<const FPrintedManual> Book, int32 StartSpread)
{
    // A live edition can replace a resting spread without reopening the preview.
    PrintedBook = Book;
    bAllowStartCooking = false;
    bClosed = false;
    Contents.Reset(Book->Spreads.Num());
    RequestedPage = FMath::Clamp(StartSpread, 0, Book->Spreads.Num()-1);
    HoveredContentsRow = INDEX_NONE;
    HoveredBookmark = INDEX_NONE;
    for (int32 Page = 0; Page < Book->Spreads.Num(); ++Page)
    {
        Contents.Add({Book->Spreads[Page].FirstFolio <= 1 ? INDEX_NONE : Page, Page});
    }
    StartPreview();
}

void UColdSteelCookingBookPreviewWidget::StartPreview()
{
    // Esc also belongs to the book while its art is loading or a page is turning.
    if (auto* PC = Cast<AFPSGAMEPlayerController>(GetOwningPlayer()))
        PC->SetBookReaderActive(this, true);
    SettleRemaining = 0.85f;
    UpdateActionStrip();

    if (Manual)
    {
        Manual->SetView(ReaderView(RequestedPage), false);
        UpdateBookmarks();
        return;
    }
    if (Loading || bClosed) return;

    LoadAge = 0.f;
    Loading = UAssetManager::GetStreamableManager().RequestAsyncLoad(
        TArray<FSoftObjectPath>{CookManualComposite, CookManualEnv, CookPageAudio},
        FStreamableDelegate::CreateUObject(this, &ThisClass::Loaded));
}

void UColdSteelCookingBookPreviewWidget::Loaded()
{
    if (bClosed) return;
    PaperSound = Cast<USoundBase>(CookPageAudio.ResolveObject());
    auto* Material = Cast<UMaterialInterface>(CookManualComposite.ResolveObject());
    auto* Environment = Cast<UTextureCube>(CookManualEnv.ResolveObject());
    if (!Material || !Environment)
    {
        if (LoadingSlateText) LoadingSlateText->SetText(FText::FromString(ReaderTitle() + TEXT("展示资源未就绪。")));
        return;
    }

    FString Reason;
    if (!Studio)
    {
        Studio = FColdSteelPreviewScene::TryCreate(
            FPreviewScene::ConstructionValues()
                .SetEditor(false)
                .SetCreatePhysicsScene(false)
                .SetTransactional(false)
                .SetForceMipsResident(false)
                .SetLightBrightness(1.48f)
                .SetSkyBrightness(0.32f),
            Reason);
        if (Studio)
        {
            // Balanced museum key light paired with matte M_CookingManual_Paper (Specular=0.02, Emissive=0.22)
            // -> preserves deep velvety iron-gall ink blacks while keeping bronze corners & leather richly modeled!
            Studio->DirectionalLight->SetCastShadows(false);
            Studio->DirectionalLight->SetLightColor(FColor(255, 248, 236));
            Studio->DirectionalLight->SetSpecularScale(0.24f);
            Studio->DirectionalLight->SetForwardShadingPriority(1);
            Studio->DirectionalLight->SetLightSourceAngle(8.f);
        }
    }
    if (!Studio)
    {
        if (LoadingSlateText) LoadingSlateText->SetText(FText::FromString(ReaderTitle() + TEXT("预览场景暂不可用。")));
        return;
    }

    Studio->ResumeRendering();
    if (!IsValid(StudioFill))
    {
        StudioFill = NewObject<UDirectionalLightComponent>(this);
        StudioFill->SetIntensity(0.42f);
        StudioFill->SetLightColor(FColor(242, 244, 248));
        StudioFill->SetCastShadows(false);
        StudioFill->SetSpecularScale(0.16f);
        Studio->AddComponent(StudioFill, FTransform(FRotator(-48.f, 146.f, 0.f)));
    }
    Studio->SetSkyCubemap(Environment);
    Studio->SetLightDirection(FRotator(-62.f, -30.f, 0.f));
    Studio->DirectionalLight->SetCastShadows(false);

    // 1.5x supersampled exact 74:55 (2220x1650) capture RT with hardware Trilinear Mipmaps (zero steady-state FPS cost!)
    Target = NewObject<UTextureRenderTarget2D>(this);
    Target->RenderTargetFormat = RTF_RGBA16f;
    Target->Filter = TF_Trilinear;
    Target->bAutoGenerateMips = true;
    Target->MipsSamplerFilter = TF_Trilinear;
    Target->ClearColor = FLinearColor(0.f, 0.f, 0.f, 1.f);
    Target->InitAutoFormat(2220, 1650);

    Mask = NewObject<UTextureRenderTarget2D>(this);
    Mask->RenderTargetFormat = RTF_RGBA8;
    Mask->ClearColor = FLinearColor(0.f, 0.f, 0.f, 1.f);
    Mask->InitAutoFormat(2220, 1650);

    Composite = UMaterialInstanceDynamic::Create(Material, this);
    Composite->SetTextureParameterValue(TEXT("PreviewTexture"), Target);
    Composite->SetTextureParameterValue(TEXT("PreviewCoverage"), Mask);
    BookBrush.DrawAs = ESlateBrushDrawType::Image;
    BookBrush.SetResourceObject(Composite);
    if (BookSlateImage) BookSlateImage->SetImage(&BookBrush);

    const FTransform View((CookBookAim - CookBookEye).Rotation(), CookBookEye);
    auto MakeCapture = [this, &View](UTextureRenderTarget2D* Tex, bool bColor)
    {
        auto* C = NewObject<USceneCaptureComponent2D>(this);
        C->TextureTarget = Tex;
        C->CaptureSource = bColor ? SCS_FinalToneCurveHDR : SCS_SceneColorHDR;
        C->ProjectionType = ECameraProjectionMode::Orthographic;
        C->OrthoWidth = ViewWidth;
        C->PrimitiveRenderMode = ESceneCapturePrimitiveRenderMode::PRM_UseShowOnlyList;
        C->bCaptureEveryFrame = false;
        C->bCaptureOnMovement = false;
        C->ShowFlags.SetAtmosphere(false);
        C->ShowFlags.SetFog(false);
        C->ShowFlags.SetVolumetricFog(false);
        C->ShowFlags.SetMotionBlur(false);
        C->ShowFlags.SetBloom(false);
        C->ShowFlags.SetTemporalAA(false);
        C->ShowFlags.SetLighting(bColor);
        C->ShowFlags.SetDynamicShadows(false);
        C->ShowFlags.SetAmbientOcclusion(false);
        C->ShowFlags.SetGlobalIllumination(false);
        C->ShowFlags.SetScreenSpaceReflections(false);
        C->PostProcessSettings.bOverride_AutoExposureMethod = true;
        C->PostProcessSettings.AutoExposureMethod = AEM_Manual;
        C->PostProcessSettings.bOverride_AutoExposureApplyPhysicalCameraExposure = true;
        C->PostProcessSettings.AutoExposureApplyPhysicalCameraExposure = false;
        C->PostProcessSettings.bOverride_AutoExposureBias = true;
        C->PostProcessSettings.AutoExposureBias = 0.f;
        C->bUseRayTracingIfEnabled = false;
        Studio->AddComponent(C, View);
        return C;
    };
    Capture = MakeCapture(Target, true);
    Coverage = MakeCapture(Mask, false);

    Manual = NewObject<UCookingManualComponent>(this);
    Studio->AddComponent(Manual, FTransform::Identity);
    Manual->SetOpen(true);
    Manual->SetView(ReaderView(RequestedPage), false);
    UpdateBookmarks();
    Manual->Initialize(GetWorld());
    Studio->UpdateCaptureContents();
}

void UColdSteelCookingBookPreviewWidget::FrameBook()
{
    const FRotationMatrix Camera((CookBookAim - CookBookEye).Rotation());
    const FVector Right = Camera.GetUnitAxis(EAxis::Y);
    const FVector Up    = Camera.GetUnitAxis(EAxis::Z);
    FBox Projected(ForceInit);
    for (auto Part : Manual->Meshes())
    {
        if (!Part || !Part->IsVisible() || !Part->GetStaticMesh()) continue;
        const FBox Box = Part->GetStaticMesh()->GetBoundingBox();
        for (int32 Corner = 0; Corner < 8; ++Corner)
        {
            const FVector Local(
                Corner & 1 ? Box.Max.X : Box.Min.X,
                Corner & 2 ? Box.Max.Y : Box.Min.Y,
                Corner & 4 ? Box.Max.Z : Box.Min.Z);
            const FVector P = Part->GetComponentTransform().TransformPosition(Local) - CookBookEye;
            Projected += FVector(P | Right, P | Up, 0.0);
        }
    }
    if (!Projected.IsValid) return;
    const FVector Size = Projected.GetSize(), Center = Projected.GetCenter();
    ViewWidth = FMath::Max(Size.X, Size.Y * CookBookAspect) / 0.992f;
    ViewEye = CookBookEye + Right * Center.X + Up * Center.Y;
    for (auto* C : {Capture.Get(), Coverage.Get()})
    {
        if (C)
        {
            C->OrthoWidth = ViewWidth;
            C->SetWorldLocation(ViewEye);
        }
    }
}

FGeometry UColdSteelCookingBookPreviewWidget::BookImageGeometry(const FGeometry& WidgetGeo) const
{
    if (BookHostWidget.IsValid())
    {
        const FGeometry G = BookHostWidget->GetCachedGeometry();
        if (G.GetLocalSize().X > 10.f && G.GetLocalSize().Y > 10.f) return G;
    }
    return WidgetGeo;
}

void UColdSteelCookingBookPreviewWidget::ResizeCapture(const FGeometry& Geometry)
{
    if (!Target || !Mask) return;
    const FGeometry BG = BookImageGeometry(Geometry);
    const float Pixels = FVector2D::Distance(
        BG.LocalToAbsolute(FVector2D(BG.GetLocalSize().X, 0.0)),
        BG.LocalToAbsolute(FVector2D::ZeroVector));
    // 1.5x supersampled exact 74:55 aspect capture (2220x1650 .. 2664x1980) -> razor-crisp on 1080p/1440p/4K!
    const int32 Width = FMath::Clamp(FMath::CeilToInt((Pixels * 1.5f) / 74.f) * 74, 2220, 2664);
    const FIntPoint Wanted(Width, Width * 55 / 74);
    if (Wanted == CaptureSize) return;
    CaptureSize = Wanted;
    Target->ResizeTarget(Wanted.X, Wanted.Y);
    Mask->ResizeTarget(Wanted.X, Wanted.Y);
    SettleRemaining = 0.35f;
}

void UColdSteelCookingBookPreviewWidget::NativeTick(const FGeometry& Geometry, float Delta)
{
    Super::NativeTick(Geometry, Delta);
    if (bClosed) return;
    if (!Manual || !Manual->Ready())
    {
        LoadAge += Delta;
        if (((Manual && Manual->Failed()) || LoadAge > 20.f) && LoadingSlateText)
        {
            LoadingSlateText->SetText(FText::FromString(ReaderTitle() + TEXT("资源加载失败，请合上后重试。")));
        }
        return;
    }
    const bool bOpening = !bPrepared;
    if (!bPrepared)
    {
        for (auto Part : Manual->Meshes())
        {
            if (Part)
            {
                Capture->ShowOnlyComponents.Add(Part.Get());
                Coverage->ShowOnlyComponents.Add(Part.Get());
            }
        }
        for (auto Leaf : Manual->Pages())
        {
            if (Leaf)
            {
                Capture->ShowOnlyComponents.Add(Leaf.Get());
                Coverage->ShowOnlyComponents.Add(Leaf.Get());
            }
        }
        FrameBook();
        bPrepared = true;
        SettleRemaining = 1.0f;
        CaptureClock = 0.f;
        // Flush initial RenderState creation on the 3 skeletal leaves first, then re-submit
        // the 180-deg posed bone transforms onto the live FSkeletalMeshObjectGPUSkin before
        // Frame-0 capture (eliminates UE 5.8 Frame-0 flipped-leaf dark quad artifacts).
        Studio->GetWorld()->SendAllEndOfFrameUpdates();
        Manual->RefreshRestingLeaves();
        Studio->GetWorld()->SendAllEndOfFrameUpdates();
        Capture->CaptureScene();
        Coverage->CaptureScene();
        if (LoadingSlateText) LoadingSlateText->SetVisibility(EVisibility::Collapsed);
    }

    ResizeCapture(Geometry);
    if (bPointerHeld && PressedBookmark == INDEX_NONE && !bDraggingPage && FPlatformTime::Seconds() - PressTime >= 0.16)
    {
        BeginReaderDrag();
    }
    const bool bWasTurning = Manual->Turning();
    const bool Turn = Manual->Advance(Delta);
    if (PrintedBook && !bPointerHeld && (bOpening || (bWasTurning && !Manual->Turning())))
    {
        // Re-evaluate the stationary pointer after a keyboard/scroll turn or async loading.
        UpdatePointerHover(Geometry, FSlateApplication::Get().GetCursorPos());
    }
    CaptureClock += Delta;
    if ((Turn || SettleRemaining > 0.f) && CaptureClock >= 1.f / 30.f)
    {
        CaptureClock = 0.f;
        Studio->GetWorld()->SendAllEndOfFrameUpdates();
        Capture->CaptureScene();
        Coverage->CaptureScene();
    }
    SettleRemaining = FMath::Max(0.f, SettleRemaining - Delta);
    if (Turn) SettleRemaining = 0.12f;
}

void UColdSteelCookingBookPreviewWidget::ReleasePreview(bool Final)
{
    bClosed = true;
    bReleased |= Final;
    if (!HasAnyFlags(RF_BeginDestroyed))
    {
        if (auto* PC = Cast<AFPSGAMEPlayerController>(GetOwningPlayer()))
            PC->SetBookReaderActive(this, false);
        CancelInteraction();
        if (FSlateApplication::IsInitialized() && HasMouseCapture())
            FSlateApplication::Get().ReleaseAllPointerCapture();
    }
    if (Final)
    {
        if (Model.IsValid() && ModelChangedHandle.IsValid())
        {
            Model->OnChanged.Remove(ModelChangedHandle);
            ModelChangedHandle.Reset();
        }
        OnCookRecipeRequested.Unbind();
        OnReaderClosed.Unbind();
    }
    if (auto* World = GetWorld(); !Final && World && !World->bIsTearingDown && bPrepared && Manual && Manual->Ready())
    {
        Manual->Advance(1.f);
        if (!World->GetTimerManager().IsTimerActive(PreviewExpiry))
        {
            World->GetTimerManager().SetTimer(PreviewExpiry, this, &ThisClass::ReleaseCachedPreview, 8.f, false);
        }
        return;
    }
    ReleaseCachedPreview();
}

void UColdSteelCookingBookPreviewWidget::ReleaseCachedPreview()
{
    if (auto* World = GetWorld()) World->GetTimerManager().ClearTimer(PreviewExpiry);
    if (!bClosed) return;
    if (Loading) Loading->CancelHandle();
    Loading.Reset();
    if (IsValid(Manual))
    {
        if (Studio) Studio->RemoveComponent(Manual);
        Manual->DestroyComponent();
    }
    Manual = nullptr;
    for (auto* C : {Capture.Get(), Coverage.Get()})
    {
        if (IsValid(C))
        {
            C->TextureTarget = nullptr;
            C->ShowOnlyComponents.Reset();
            if (Studio) Studio->RemoveComponent(C);
            C->DestroyComponent();
        }
    }
    if (IsValid(StudioFill))
    {
        if (Studio) Studio->RemoveComponent(StudioFill);
        StudioFill->DestroyComponent();
    }
    StudioFill = nullptr;
    if (IsValid(Target)) Target->ReleaseResource();
    if (IsValid(Mask)) Mask->ReleaseResource();
    Capture = nullptr;
    Coverage = nullptr;
    BookBrush.SetResourceObject(nullptr);
    Composite = nullptr;
    Target = nullptr;
    Mask = nullptr;
    Chapters.Reset();
    Contents.Reset();
    IndexEntries.Reset();
    PaperSound = nullptr;
    bPrepared = false;
    RequestedPage = 0;
    CaptureClock = SettleRemaining = LoadAge = 0.f;
    CaptureSize = FIntPoint(2220, 1650);
    ViewWidth = 40.f;
    ViewEye = CookBookEye;
    if (Studio)
    {
        Studio->SuspendRendering();
        if (bReleased)
        {
            // Release FPreviewScene BEFORE GC purge so ~UColdSteelCookingBookPreviewWidget
            // never tears down a PreviewWorld or PIE-outered components inside IncrementalPurgeGarbage.
            Studio.Reset();
        }
    }
}

void UColdSteelCookingBookPreviewWidget::NativeDestruct()
{
    ReleasePreview(true);
    Super::NativeDestruct();
}

void UColdSteelCookingBookPreviewWidget::BeginDestroy()
{
    ReleasePreview(true);
    Super::BeginDestroy();
}

FVector UColdSteelCookingBookPreviewWidget::BookPoint(const FGeometry& G, const FVector2D& Screen, float PlaneZ) const
{
    const FGeometry BG = BookImageGeometry(G);
    if (BG.GetLocalSize().X <= 0.f || BG.GetLocalSize().Y <= 0.f) return FVector(MAX_flt);
    const FVector2D P = BG.AbsoluteToLocal(Screen) / BG.GetLocalSize();
    const FRotationMatrix Camera((CookBookAim - CookBookEye).Rotation());
    const FVector Direction = Camera.GetUnitAxis(EAxis::X);
    const FVector Origin = ViewEye
        + Camera.GetUnitAxis(EAxis::Y) * ((P.X - 0.5) * ViewWidth)
        + Camera.GetUnitAxis(EAxis::Z) * ((0.5 - P.Y) * ViewWidth / CookBookAspect);
    return Origin + Direction * ((PlaneZ - Origin.Z) / Direction.Z);
}

FVector2D UColdSteelCookingBookPreviewWidget::ProjectBookPoint(const FVector& WorldPt, const FVector2D& HostSize) const
{
    const FRotationMatrix Camera((CookBookAim - CookBookEye).Rotation());
    const FVector Delta = WorldPt - ViewEye;
    const float U = float((Delta | Camera.GetUnitAxis(EAxis::Y)) / FMath::Max(0.001f, ViewWidth)) + 0.5f;
    const float V = 0.5f - float((Delta | Camera.GetUnitAxis(EAxis::Z)) / FMath::Max(0.001f, ViewWidth / CookBookAspect));
    return FVector2D(U * HostSize.X, V * HostSize.Y);
}

int32 UColdSteelCookingBookPreviewWidget::BookmarkAt(const FVector& P) const
{
    using namespace AlchemyManualGeometry;
    if (P.Y < BookmarkFrontY - 0.35f || P.Y > BookmarkBackY + 0.18f) return INDEX_NONE;
    if (FMath::Abs(P.X + BookmarkCenter) < BookmarkHalfWidth + 0.25f) return 0; // Left Bordeaux: 目录/首页
    if (FMath::Abs(P.X - BookmarkCenter) < BookmarkHalfWidth + 0.25f) return 1; // Right Olive: 末页
    return INDEX_NONE;
}

int32 UColdSteelCookingBookPreviewWidget::ContentsRowAt(const FVector& P, int32* OutTargetSpread) const
{
    if (OutTargetSpread) *OutTargetSpread = INDEX_NONE;
    if (!Contents.IsValidIndex(RequestedPage)) return INDEX_NONE;
    using namespace CookingManualLayout;
    const float X = (P.X / AlchemyManualGeometry::Width) * PageWidth;
    const float Y = (P.Y / AlchemyManualGeometry::Height + 0.5f) * PageHeight;
    if (PrintedBook)
    {
        const auto& Links = PrintedBook->Spreads[RequestedPage].Links;
        const FVector2f CursorOnSpread(X + PageWidth, Y);
        for (int32 I = 0; I < Links.Num(); ++I)
        {
            if (!Links[I].Bounds.IsInsideOrOn(CursorOnSpread)) continue;
            if (OutTargetSpread) *OutTargetSpread = Links[I].Destination;
            return I;
        }
        return INDEX_NONE;
    }
    if (Contents[RequestedPage].Chapter != INDEX_NONE || X < RightInnerPad - 16.f ||
        X > PageWidth - RightOuterPad + 16.f || Y < TopPad + ContentsHeading) return INDEX_NONE;
    const int32 Row = FMath::FloorToInt((Y - TopPad - ContentsHeading) / ContentsRow);
    if (Row < 0 || Row >= ContentsRows) return INDEX_NONE;
    const int32 Index = Contents[RequestedPage].Spread * ContentsRows + Row;
    if (!IndexEntries.IsValidIndex(Index)) return INDEX_NONE;
    if (OutTargetSpread) *OutTargetSpread = IndexEntries[Index].TargetSpread;
    return Row;
}

int32 UColdSteelCookingBookPreviewWidget::ContentsAt(const FVector& P) const
{
    int32 TargetSpread = INDEX_NONE;
    ContentsRowAt(P, &TargetSpread);
    return TargetSpread;
}

bool UColdSteelCookingBookPreviewWidget::GetActiveHoverRect(const FVector2D& HostSize, FVector2D& OutMin, FVector2D& OutMax, bool& bOutIsBookmark) const
{
    bOutIsBookmark = false;
    if (bClosed || !bPrepared || !Manual || !Manual->Ready() || Manual->Turning() || bDraggingPage) return false;

    if (HoveredBookmark == 0 || HoveredBookmark == 1)
    {
        using namespace AlchemyManualGeometry;
        bOutIsBookmark = true;
        const float CX = (HoveredBookmark == 0) ? -BookmarkCenter : BookmarkCenter;
        const float HW = 1.04f;
        const float YTop = -14.40f;
        const float YBot = -12.14f;
        const float Z = BookmarkPlaneZ + 0.14f;
        const FVector2D A = ProjectBookPoint(FVector(CX - HW, YTop, Z), HostSize);
        const FVector2D B = ProjectBookPoint(FVector(CX + HW, YBot, Z), HostSize);
        OutMin = FVector2D(FMath::Min(A.X, B.X), FMath::Min(A.Y, B.Y));
        OutMax = FVector2D(FMath::Max(A.X, B.X), FMath::Max(A.Y, B.Y));
        return true;
    }

    if (HoveredContentsRow != INDEX_NONE && Contents.IsValidIndex(RequestedPage))
    {
        using namespace CookingManualLayout;
        float X0, X1, Y0, Y1;
        if (PrintedBook)
        {
            const auto& Links = PrintedBook->Spreads[RequestedPage].Links;
            if (!Links.IsValidIndex(HoveredContentsRow)) return false;
            const FBox2f& Bounds = Links[HoveredContentsRow].Bounds;
            X0 = Bounds.Min.X - PageWidth;
            X1 = Bounds.Max.X - PageWidth;
            Y0 = Bounds.Min.Y;
            Y1 = Bounds.Max.Y;
        }
        else
        {
            if (Contents[RequestedPage].Chapter != INDEX_NONE) return false;
            const int32 Idx = Contents[RequestedPage].Spread * ContentsRows + HoveredContentsRow;
            if (!IndexEntries.IsValidIndex(Idx)) return false;
            X0 = RightInnerPad - 11.f;
            X1 = PageWidth - RightOuterPad + 11.f;
            Y0 = TopPad + ContentsHeading + HoveredContentsRow * ContentsRow + 3.f;
            Y1 = TopPad + ContentsHeading + (HoveredContentsRow + 1) * ContentsRow - 6.f;
        }
        const float WX0 = (X0 / PageWidth) * AlchemyManualGeometry::Width;
        const float WX1 = (X1 / PageWidth) * AlchemyManualGeometry::Width;
        const float WY0 = (Y0 / PageHeight - 0.5f) * AlchemyManualGeometry::Height;
        const float WY1 = (Y1 / PageHeight - 0.5f) * AlchemyManualGeometry::Height;
        const float WZ  = AlchemyManualGeometry::LeafHeight + 0.08f;

        const FVector2D A = ProjectBookPoint(FVector(WX0, WY0, WZ), HostSize);
        const FVector2D B = ProjectBookPoint(FVector(WX1, WY1, WZ), HostSize);
        OutMin = FVector2D(FMath::Min(A.X, B.X), FMath::Min(A.Y, B.Y));
        OutMax = FVector2D(FMath::Max(A.X, B.X), FMath::Max(A.Y, B.Y));
        return true;
    }
    return false;
}

FCookingManualView UColdSteelCookingBookPreviewWidget::ReaderView(int32 Page) const
{
    FCookingManualView View;
    if (!Contents.IsValidIndex(Page)) return View;
    const auto& Entry = Contents[Page];
    View.Spread = Entry.Spread;
    View.FirstFolio = Page * 2 + 1;
    View.TotalFolios = Contents.Num() * 2;
    View.bContents = (Entry.Chapter == INDEX_NONE);
    if (PrintedBook)
    {
        View.PrintedBook = PrintedBook;
        View.FirstFolio = PrintedBook->Spreads[Page].FirstFolio;
        View.TotalFolios = PrintedBook->TotalFolios;
        return View;
    }
    View.bIncludeWarehouse = bIncludeWarehouse;

    uint32 Sig = bIncludeWarehouse ? 0x51A7u : 0x1337u;
    auto* CookSys = Cooking.Get();
    auto* StatusM = Model.Get();
    if (View.bContents)
    {
        View.Chapters = IndexEntries;
        for (const auto& E : IndexEntries)
        {
            Sig = HashCombineFast(Sig, GetTypeHash(E.StatusTag));
            Sig = HashCombineFast(Sig, uint32(E.bUnlocked ? 1 : 0) | uint32(E.bCanCook ? 2 : 0));
        }
    }
    else if (Chapters.IsValidIndex(Entry.Chapter))
    {
        View.Recipe = Chapters[Entry.Chapter];
        if (IndexEntries.IsValidIndex(Entry.Chapter))
        {
            View.bUnlocked = IndexEntries[Entry.Chapter].bUnlocked;
            View.bCanCook  = IndexEntries[Entry.Chapter].bCanCook;
            View.StatusTag = IndexEntries[Entry.Chapter].StatusTag;
        }
        if (CookSys)
        {
            for (const auto& In : View.Recipe.Inputs)
            {
                const int64 Have = CookSys->FreshInputCount(StatusM, In, bIncludeWarehouse);
                const int64 Wh   = bIncludeWarehouse ? CookSys->FreshWarehouseInputCount(StatusM, In) : 0;
                Sig = HashCombineFast(Sig, GetTypeHash(Have));
                Sig = HashCombineFast(Sig, GetTypeHash(Wh));
            }
        }
    }
    View.PantrySignature = Sig;
    return View;
}

void UColdSteelCookingBookPreviewWidget::UpdateBookmarks()
{
    if (Manual)
    {
        Manual->SetBookmarkState(HoveredBookmark, PressedBookmark, RequestedPage == 0, RequestedPage == Contents.Num() - 1);
    }
}

void UColdSteelCookingBookPreviewWidget::UpdateActionStrip()
{
    const bool bOnRecipe = Contents.IsValidIndex(RequestedPage)
        && Contents[RequestedPage].Chapter != INDEX_NONE
        && Chapters.IsValidIndex(Contents[RequestedPage].Chapter);

    if (CookActionWrap && CookNowBtn && CookNowBtnText)
    {
        if (!bOnRecipe || !bAllowStartCooking)
        {
            CookActionWrap->SetVisibility(EVisibility::Collapsed);
        }
        else
        {
            CookActionWrap->SetVisibility(EVisibility::Visible);
            const int32 Ch = Contents[RequestedPage].Chapter;
            const FCookingRecipe& R = Chapters[Ch];
            const bool bUnlocked = IndexEntries.IsValidIndex(Ch) ? IndexEntries[Ch].bUnlocked : true;
            CookNowBtn->SetEnabled(bUnlocked);
            CookNowBtnText->SetText(FText::FromString(bUnlocked
                ? FString::Printf(TEXT("照此菜谱起锅 · %s"), *R.Name)
                : FString::Printf(TEXT("需厨艺 Lv.%d 解锁"), R.RequiredChefLevel)));
            CookNowBtnText->SetColorAndOpacity(bUnlocked ? ColdSteelUI::HUDGoldLight : ColdSteelUI::TextTertiary);
        }
    }
}

void UColdSteelCookingBookPreviewWidget::PageSound(bool Commit)
{
    if (PaperSound)
    {
        UGameplayStatics::PlaySound2D(this, PaperSound, Commit ? 0.25f : 0.09f, FMath::FRandRange(0.96f, 1.04f));
    }
}

void UColdSteelCookingBookPreviewWidget::BeginReaderDrag()
{
    const int32 Next = RequestedPage + DragDirection;
    if (bClosed || !bPointerHeld || PressedEntry != INDEX_NONE || !Manual || !Contents.IsValidIndex(Next)) return;
    bDraggingPage = Manual->BeginPageDrag(ReaderView(Next), DragDirection);
    if (bDraggingPage)
    {
        PressedEntry = INDEX_NONE;
        Manual->DragPage(DragProgress);
        SettleRemaining = 0.3f;
        SetCursor(EMouseCursor::GrabHandClosed);
    }
}

void UColdSteelCookingBookPreviewWidget::TurnTo(int32 Page)
{
    if (bClosed || !Manual || !Manual->Ready() || Manual->Turning() || Contents.IsEmpty()) return;
    Page = FMath::Clamp(Page, 0, Contents.Num() - 1);
    if (Page == RequestedPage) return;
    const int32 Direction = (Page > RequestedPage) ? 1 : -1;
    RequestedPage = Page;
    HoveredContentsRow = INDEX_NONE;
    Manual->SetView(ReaderView(Page), true, Direction);
    UpdateBookmarks();
    UpdateActionStrip();
    SettleRemaining = 0.85f;
    PageSound(true);
}

void UColdSteelCookingBookPreviewWidget::Flip(int32 Direction)
{
    CancelInteraction();
    TurnTo(RequestedPage + Direction);
}

void UColdSteelCookingBookPreviewWidget::TurnToContents()
{
    CancelInteraction();
    TurnTo(0);
}

void UColdSteelCookingBookPreviewWidget::TurnToLast()
{
    CancelInteraction();
    if (!Contents.IsEmpty()) TurnTo(Contents.Num() - 1);
}

void UColdSteelCookingBookPreviewWidget::CancelInteraction()
{
    bPointerHeld = false;
    PressedBookmark = INDEX_NONE;
    PressedEntry = INDEX_NONE;
    HoveredContentsRow = INDEX_NONE;
    if (bDraggingPage && Manual) Manual->ReleasePage(false);
    bDraggingPage = false;
    UpdateBookmarks();
    SetCursor(EMouseCursor::Default);
}

bool UColdSteelCookingBookPreviewWidget::HandleCloseShortcut(const FKey& Key, bool bRepeat)
{
    if (bClosed || (Key != EKeys::Escape && Key != EKeys::B && !(PrintedBook && Key == EKeys::Tab)))
        return false;
    if (!bRepeat) OnCloseClicked();
    return true;
}

FReply UColdSteelCookingBookPreviewWidget::NativeOnPreviewKeyDown(const FGeometry& G, const FKeyEvent& E)
{
    if (bClosed) return Super::NativeOnPreviewKeyDown(G, E);
    const FKey K = E.GetKey();
    if (HandleCloseShortcut(K, E.IsRepeat())) return FReply::Handled();
    if (PrintedBook && (K == EKeys::Home || K == EKeys::End))
    {
        if (K == EKeys::Home) TurnToContents();
        else TurnToLast();
        return FReply::Handled();
    }
    if (K == EKeys::Left || K == EKeys::A || (PrintedBook && K == EKeys::PageUp))
    {
        Flip(-1);
        return FReply::Handled();
    }
    if (K == EKeys::Right || K == EKeys::D || (PrintedBook && K == EKeys::PageDown))
    {
        Flip(1);
        return FReply::Handled();
    }
    return FReply::Handled();
}

FReply UColdSteelCookingBookPreviewWidget::NativeOnMouseButtonDown(const FGeometry& G, const FPointerEvent& E)
{
    if (bClosed) return FReply::Unhandled();
    if (E.GetEffectingButton() == EKeys::RightMouseButton)
    {
        OnCloseClicked();
        return FReply::Handled();
    }
    if (E.GetEffectingButton() != EKeys::LeftMouseButton) return FReply::Handled();
    if (!bPrepared || !Manual || !Manual->Ready() || Manual->Turning()) return FReply::Handled();

    const FVector P = BookPoint(G, E.GetScreenSpacePosition(), AlchemyManualGeometry::LeafHeight);
    PressedBookmark = BookmarkAt(BookPoint(G, E.GetScreenSpacePosition(), AlchemyManualGeometry::BookmarkPlaneZ));
    PressedEntry = ContentsAt(P);
    HoveredBookmark = PressedBookmark;
    UpdateBookmarks();

    // Clicking empty backdrop outside the open leather book smoothly closes the manual!
    if (PressedBookmark == INDEX_NONE && (FMath::Abs(P.X) > 16.4f || FMath::Abs(P.Y) > 13.0f))
    {
        OnCloseClicked();
        return FReply::Handled();
    }

    PressPosition = PointerPosition = E.GetScreenSpacePosition();
    PressTime = MotionTime = FPlatformTime::Seconds();
    DragProgress = DragVelocity = 0.f;
    DragDirection = (P.X > 0.0) ? 1 : -1;
    bPointerHeld = true;
    return FReply::Handled().CaptureMouse(TakeWidget());
}

void UColdSteelCookingBookPreviewWidget::UpdatePointerHover(const FGeometry& G, const FVector2D& ScreenPosition)
{
    const FVector Point = BookPoint(G, ScreenPosition, AlchemyManualGeometry::LeafHeight);
    HoveredBookmark = BookmarkAt(BookPoint(G, ScreenPosition, AlchemyManualGeometry::BookmarkPlaneZ));
    HoveredContentsRow = (HoveredBookmark == INDEX_NONE) ? ContentsRowAt(Point) : INDEX_NONE;
    UpdateBookmarks();
    const bool bOnPage = (FMath::Abs(Point.X) < 15.5f && FMath::Abs(Point.Y) < 12.1f);
    SetCursor((HoveredBookmark != INDEX_NONE || HoveredContentsRow != INDEX_NONE)
        ? EMouseCursor::Hand
        : (bOnPage ? EMouseCursor::GrabHand : EMouseCursor::Default));
}

FReply UColdSteelCookingBookPreviewWidget::NativeOnMouseMove(const FGeometry& G, const FPointerEvent& E)
{
    if (bClosed || !bPrepared || !Manual || !Manual->Ready()) return FReply::Handled();
    PointerPosition = E.GetScreenSpacePosition();
    if (!bPointerHeld)
    {
        UpdatePointerHover(G, PointerPosition);
        return FReply::Handled();
    }
    HoveredBookmark = BookmarkAt(BookPoint(G, PointerPosition, AlchemyManualGeometry::BookmarkPlaneZ));
    UpdateBookmarks();
    HoveredContentsRow = INDEX_NONE;
    if (!E.IsMouseButtonDown(EKeys::LeftMouseButton))
    {
        CancelInteraction();
        return FReply::Handled();
    }
    if (PressedBookmark != INDEX_NONE) return FReply::Handled();

    const FGeometry BG = BookImageGeometry(G);
    const FVector2D Start = BG.AbsoluteToLocal(PressPosition);
    const FVector2D Now   = BG.AbsoluteToLocal(PointerPosition);
    const float Distance  = float(Start.X - Now.X) * DragDirection;
    if (PrintedBook && PressedEntry != INDEX_NONE)
    {
        // A row press may move within its title or page number. Never turn an
        // unrelated leaf on a cancelled click. A deliberate horizontal drag can still peel the page.
        if (Distance > 12.f && FPlatformTime::Seconds() - PressTime >= 0.16)
        {
            PressedEntry = INDEX_NONE;
            BeginReaderDrag();
        }
        else
        {
            UpdatePointerHover(G, PointerPosition);
            return FReply::Handled();
        }
    }
    else if (FVector2D::Distance(Start, Now) > 6.0) PressedEntry = INDEX_NONE;

    const double Clock = FPlatformTime::Seconds();
    if (!bDraggingPage && Clock - PressTime >= 0.16) BeginReaderDrag();

    const float Progress = FMath::Clamp(Distance / float(FMath::Max(200.0, BG.GetLocalSize().X * 0.60)), 0.f, 1.f);
    DragVelocity = FMath::Lerp(DragVelocity, (Progress - DragProgress) / float(FMath::Max(0.008, Clock - MotionTime)), 0.65f);
    DragProgress = Progress;
    MotionTime = Clock;
    if (bDraggingPage)
    {
        Manual->DragPage(DragProgress);
        SettleRemaining = 0.12f;
        SetCursor(EMouseCursor::GrabHandClosed);
    }
    return FReply::Handled();
}

FReply UColdSteelCookingBookPreviewWidget::NativeOnMouseButtonUp(const FGeometry& G, const FPointerEvent& E)
{
    if (bClosed) return FReply::Handled().ReleaseMouseCapture();
    if (E.GetEffectingButton() != EKeys::LeftMouseButton || !bPointerHeld) return FReply::Handled();
    bPointerHeld = false;

    const int32 UpBookmark = BookmarkAt(BookPoint(G, E.GetScreenSpacePosition(), AlchemyManualGeometry::BookmarkPlaneZ));
    if (PressedBookmark != INDEX_NONE)
    {
        const int32 ClickBm = PressedBookmark;
        PressedBookmark = INDEX_NONE;
        UpdateBookmarks();
        if (UpBookmark == ClickBm)
        {
            TurnTo(ClickBm == 0 ? 0 : Contents.Num() - 1);
        }
        return FReply::Handled().ReleaseMouseCapture();
    }

    if (bDraggingPage && Manual)
    {
        const bool bCommit = (DragProgress > 0.36f) || (DragVelocity > 1.15f && DragProgress > 0.12f);
        bDraggingPage = false;
        Manual->ReleasePage(bCommit);
        if (bCommit)
        {
            RequestedPage = FMath::Clamp(RequestedPage + DragDirection, 0, FMath::Max(0, Contents.Num() - 1));
            UpdateBookmarks();
            UpdateActionStrip();
        }
        PageSound(bCommit);
        SettleRemaining = 0.65f;
        SetCursor(EMouseCursor::Default);
        return FReply::Handled().ReleaseMouseCapture();
    }

    // Short click: either TOC row jump OR standard click-to-turn page!
    if (PressedEntry != INDEX_NONE)
    {
        const int32 TargetPage = PressedEntry;
        PressedEntry = INDEX_NONE;
        if (!PrintedBook || ContentsAt(BookPoint(G, E.GetScreenSpacePosition(), AlchemyManualGeometry::LeafHeight)) == TargetPage)
        {
            TurnTo(TargetPage);
        }
    }
    else
    {
        TurnTo(RequestedPage + DragDirection);
    }
    return FReply::Handled().ReleaseMouseCapture();
}

FReply UColdSteelCookingBookPreviewWidget::NativeOnMouseWheel(const FGeometry& G, const FPointerEvent& E)
{
    if (bClosed) return FReply::Unhandled();
    const float Delta = E.GetWheelDelta();
    if (FMath::Abs(Delta) > 0.01f)
    {
        Flip(Delta > 0.f ? -1 : 1);
        return FReply::Handled();
    }
    return FReply::Handled();
}

void UColdSteelCookingBookPreviewWidget::NativeOnMouseCaptureLost(const FCaptureLostEvent& E)
{
    Super::NativeOnMouseCaptureLost(E);
    CancelInteraction();
}

void UColdSteelCookingBookPreviewWidget::NativeOnMouseLeave(const FPointerEvent& E)
{
    Super::NativeOnMouseLeave(E);
    if (!bPointerHeld)
    {
        HoveredBookmark = INDEX_NONE;
        HoveredContentsRow = INDEX_NONE;
        UpdateBookmarks();
    }
}

FReply UColdSteelCookingBookPreviewWidget::OnCookThisRecipeClicked()
{
    if (!bAllowStartCooking || !Contents.IsValidIndex(RequestedPage)) return FReply::Handled();
    const int32 Ch = Contents[RequestedPage].Chapter;
    if (Ch == INDEX_NONE || !Chapters.IsValidIndex(Ch)) return FReply::Handled();
    const FName RecipeId = Chapters[Ch].Id;
    ReleasePreview(false);
    OnCookRecipeRequested.ExecuteIfBound(RecipeId);
    return FReply::Handled();
}

FReply UColdSteelCookingBookPreviewWidget::OnCloseClicked()
{
    ReleasePreview(false);
    // The printed reader removes itself on close, which also clears the bound delegates.
    FOnReaderClosed Close = OnReaderClosed;
    Close.ExecuteIfBound();
    return FReply::Handled();
}
