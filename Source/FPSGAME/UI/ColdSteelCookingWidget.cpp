#include "ColdSteelCookingWidget.h"
#include "ColdSteelCookingBookWidget.h"

#include "../Building/CookingSystem.h"
#include "../Building/CookingWorkbenchVisualComponent.h"
#include "../Building/CookingWorldView.h"
#include "../Building/VoxelBuildPrefabActor.h"
#include "../FPSGAMEPlayerController.h"
#include "../Tasks/ChefApprenticeship.h"
#include "Blueprint/SlateBlueprintLibrary.h"
#include "ColdSteelHUDWidget.h"
#include "ColdSteelScrollBar.h"
#include "ColdSteelStatusModel.h"
#include "ColdSteelUIStyle.h"
#include "ColdSteelWorkbenchTheme.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/GameInstance.h"
#include "Engine/Texture2D.h"
#include "Engine/World.h"
#include "Framework/Application/SlateApplication.h"
#include "GunsmithUIStyle.h"
#include "ImageUtils.h"
#include "Misc/Paths.h"
#include "Rendering/DrawElements.h"
#include "Styling/CoreStyle.h"
#include "Widgets/Images/SImage.h"
#include "Widgets/Input/SButton.h"
#include "Widgets/Layout/SBackgroundBlur.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/Layout/SScaleBox.h"
#include "Widgets/Layout/SScrollBox.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/SLeafWidget.h"
#include "Widgets/SOverlay.h"
#include "Widgets/Text/STextBlock.h"

namespace
{
/**
 * Restrained Cold-Steel card chrome: top-center subtle gold hairline + 4×6px corner ticks.
 * ALWAYS HitTestInvisible so it NEVER blocks mouse hover/clicks on buttons underneath!
 */
class SColdSteelCookChrome : public SLeafWidget
{
public:
    SLATE_BEGIN_ARGS(SColdSteelCookChrome) : _UiScale(1.f) {}
        SLATE_ARGUMENT(float, UiScale)
    SLATE_END_ARGS()

    void Construct(const FArguments& InArgs)
    {
        Scale = FMath::Max(0.25f, InArgs._UiScale);
        SetVisibility(EVisibility::HitTestInvisible);
    }
    virtual FVector2D ComputeDesiredSize(float) const override { return FVector2D::ZeroVector; }

    virtual int32 OnPaint(const FPaintArgs& Args, const FGeometry& Geo, const FSlateRect& Clip,
        FSlateWindowElementList& Out, int32 Layer, const FWidgetStyle& Style, bool bEnabled) const override
    {
        const FSlateBrush* White = FCoreStyle::Get().GetBrush(TEXT("WhiteBrush"));
        const FVector2D Sz = Geo.GetLocalSize();
        const float W = Sz.X, H = Sz.Y;
        if (W < 24.f || H < 16.f) return Layer;

        const float T = 1.f / Scale;
        const float Tick = 6.f / Scale;
        const float Pad = 4.f / Scale;
        const FLinearColor GoldLine = ColdSteelUI::HUDGoldRim;

        const float LineW = FMath::Min(W * 0.56f, 180.f / Scale);
        FSlateDrawElement::MakeBox(Out, Layer, Geo.ToPaintGeometry(FVector2f(LineW, T), FSlateLayoutTransform(FVector2f((W - LineW) * 0.5f, 0.f))),
            White, ESlateDrawEffect::None, FLinearColor(GoldLine.R, GoldLine.G, GoldLine.B, 0.42f));

        auto DrawTick = [&](float X, float Y, float Dx, float Dy)
        {
            FSlateDrawElement::MakeBox(Out, Layer, Geo.ToPaintGeometry(FVector2f(Tick, T), FSlateLayoutTransform(FVector2f(Dx > 0 ? X : X - Tick, Y))),
                White, ESlateDrawEffect::None, GoldLine);
            FSlateDrawElement::MakeBox(Out, Layer, Geo.ToPaintGeometry(FVector2f(T, Tick), FSlateLayoutTransform(FVector2f(X, Dy > 0 ? Y : Y - Tick))),
                White, ESlateDrawEffect::None, GoldLine);
        };
        DrawTick(Pad, Pad, 1.f, 1.f);
        DrawTick(W - Pad, Pad, -1.f, 1.f);
        DrawTick(Pad, H - Pad, 1.f, -1.f);
        DrawTick(W - Pad, H - Pad, -1.f, -1.f);
        return Layer + 1;
    }

private:
    float Scale = 1.f;
};
} // namespace

/** Compact Cold-Steel stove telemetry gauge: target heat band + live temperature needle + cook/scorch track. */
class SCookingTempMeter : public SLeafWidget
{
public:
    SLATE_BEGIN_ARGS(SCookingTempMeter) : _UiScale(1.f) {}
        SLATE_ARGUMENT(float, UiScale)
    SLATE_END_ARGS()

    void Construct(const FArguments& InArgs)
    {
        Scale = FMath::Max(0.25f, InArgs._UiScale);
        SetVisibility(EVisibility::HitTestInvisible);
    }

    void UpdateMeter(float InTempC, float InMinC, float InMaxC, float InScaleMaxC, float InProgress01, float InScorch01)
    {
        bStewTimeMode = false;
        TempC = InTempC;
        TargetMinC = InMinC;
        TargetMaxC = InMaxC;
        ScaleMaxC = FMath::Max(120.f, InScaleMaxC);
        Progress01 = FMath::Clamp(InProgress01, 0.f, 1.f);
        Scorch01 = FMath::Clamp(InScorch01, 0.f, 1.f);
    }

    void UpdateStewMeter(float InTempC, float InMinC, float InMaxC, float InScaleMaxC,
        float InElapsedSec, float InMinPlateSec, float InIdealMinSec, float InIdealMaxSec, float InMaxOvercookSec,
        bool bInTimerActive, float InScorch01)
    {
        bStewTimeMode = true;
        TempC = InTempC;
        TargetMinC = InMinC;
        TargetMaxC = InMaxC;
        ScaleMaxC = FMath::Max(120.f, InScaleMaxC);
        ElapsedSec = FMath::Max(0.f, InElapsedSec);
        MinPlateSec = FMath::Max(1.f, InMinPlateSec);
        IdealMinSec = FMath::Max(MinPlateSec, InIdealMinSec);
        IdealMaxSec = FMath::Max(IdealMinSec + 1.f, InIdealMaxSec);
        MaxOvercookSec = FMath::Max(IdealMaxSec + 2.f, InMaxOvercookSec);
        bTimerActive = bInTimerActive;
        Scorch01 = FMath::Clamp(InScorch01, 0.f, 1.f);
    }

    virtual FVector2D ComputeDesiredSize(float) const override { return FVector2D(268.f / Scale, 34.f / Scale); }

    virtual int32 OnPaint(const FPaintArgs& Args, const FGeometry& Geo, const FSlateRect& Clip,
        FSlateWindowElementList& Out, int32 Layer, const FWidgetStyle& Style, bool bEnabled) const override
    {
        const FSlateBrush* White = FCoreStyle::Get().GetBrush(TEXT("WhiteBrush"));
        const FVector2D Sz = Geo.GetLocalSize();
        const float W = FMath::Max(1.f, Sz.X);

        const float H1 = 12.f / Scale;
        // Track 1: Cold-Steel recessed temperature gauge with 1px border + Emerald ideal band + live needle
        FSlateDrawElement::MakeBox(Out, Layer, Geo.ToPaintGeometry(FVector2f(W, H1), FSlateLayoutTransform()),
            White, ESlateDrawEffect::None, ColdSteelUI::Content);
        FSlateDrawElement::MakeLines(Out, Layer, Geo.ToPaintGeometry(),
            {FVector2D(0, 0), FVector2D(W, 0), FVector2D(W, H1), FVector2D(0, H1), FVector2D(0, 0)},
            ESlateDrawEffect::None, ColdSteelUI::Border, true, 1.f / Scale);
        const float BandL = FMath::Clamp(TargetMinC / ScaleMaxC, 0.f, 1.f) * W;
        const float BandR = FMath::Clamp(TargetMaxC / ScaleMaxC, 0.f, 1.f) * W;
        FSlateDrawElement::MakeBox(Out, Layer + 1,
            Geo.ToPaintGeometry(FVector2f(FMath::Max(4.f / Scale, BandR - BandL), H1 - 2.f / Scale), FSlateLayoutTransform(FVector2f(BandL, 1.f / Scale))),
            White, ESlateDrawEffect::None, FLinearColor(ColdSteelUI::Success.R, ColdSteelUI::Success.G, ColdSteelUI::Success.B, 0.36f));

        const float CurX = FMath::Clamp(TempC / ScaleMaxC, 0.f, 1.f) * W;
        const FLinearColor NeedleCol = (TempC > TargetMaxC + (bStewTimeMode ? 5.f : 8.f))
            ? ColdSteelUI::Danger
            : (TempC >= TargetMinC - (bStewTimeMode ? 5.f : 8.f) ? ColdSteelUI::HUDGoldLight : ColdSteelUI::Accent);
        const float NW = 3.5f / Scale;
        FSlateDrawElement::MakeBox(Out, Layer + 2,
            Geo.ToPaintGeometry(FVector2f(NW, H1 + 2.f / Scale), FSlateLayoutTransform(FVector2f(FMath::Clamp(CurX - NW * 0.5f, 0.f, W - NW), -1.f / Scale))),
            White, ESlateDrawEffect::None, NeedleCol);

        const float Y2 = H1 + 8.f / Scale;
        if (bStewTimeMode)
        {
            // Track 2 (SimmerStew): Visual Golden Time Window Bar (0 .. MaxOvercookSec) synced 1:1 with 3D Hourglass!
            const float H2 = 11.f / Scale;
            FSlateDrawElement::MakeBox(Out, Layer, Geo.ToPaintGeometry(FVector2f(W, H2), FSlateLayoutTransform(FVector2f(0.f, Y2))),
                White, ESlateDrawEffect::None, ColdSteelUI::Content);
            FSlateDrawElement::MakeLines(Out, Layer, Geo.ToPaintGeometry(),
                {FVector2D(0, Y2), FVector2D(W, Y2), FVector2D(W, Y2 + H2), FVector2D(0, Y2 + H2), FVector2D(0, Y2)},
                ESlateDrawEffect::None, ColdSteelUI::Border, true, 1.f / Scale);

            const float MinPX = FMath::Clamp(MinPlateSec / MaxOvercookSec, 0.f, 1.f) * W;
            const float WinL  = FMath::Clamp(IdealMinSec / MaxOvercookSec, 0.f, 1.f) * W;
            const float WinR  = FMath::Clamp(IdealMaxSec / MaxOvercookSec, 0.f, 1.f) * W;

            // Emerald Golden Plating Window [IdealMin..IdealMax]
            FSlateDrawElement::MakeBox(Out, Layer + 1,
                Geo.ToPaintGeometry(FVector2f(FMath::Max(4.f / Scale, WinR - WinL), H2 - 2.f / Scale), FSlateLayoutTransform(FVector2f(WinL, Y2 + 1.f / Scale))),
                White, ESlateDrawEffect::None, FLinearColor(ColdSteelUI::Success.R, ColdSteelUI::Success.G, ColdSteelUI::Success.B, 0.42f));
            // Crimson Overdue Danger Zone (IdealMax..MaxOvercook]
            FSlateDrawElement::MakeBox(Out, Layer + 1,
                Geo.ToPaintGeometry(FVector2f(FMath::Max(2.f / Scale, W - WinR), H2 - 2.f / Scale), FSlateLayoutTransform(FVector2f(WinR, Y2 + 1.f / Scale))),
                White, ESlateDrawEffect::None, FLinearColor(ColdSteelUI::Danger.R, ColdSteelUI::Danger.G, ColdSteelUI::Danger.B, 0.28f));
            // Subtle earliest-plate tick at MinPlateSec
            FSlateDrawElement::MakeBox(Out, Layer + 2,
                Geo.ToPaintGeometry(FVector2f(1.2f / Scale, H2), FSlateLayoutTransform(FVector2f(MinPX, Y2))),
                White, ESlateDrawEffect::None, FLinearColor(ColdSteelUI::HUDGold.R, ColdSteelUI::HUDGold.G, ColdSteelUI::HUDGold.B, 0.55f));

            if (bTimerActive)
            {
                const float TimeX = FMath::Clamp(ElapsedSec / MaxOvercookSec, 0.f, 1.f) * W;
                const bool bInGolden = (ElapsedSec >= IdealMinSec && ElapsedSec <= IdealMaxSec);
                const bool bOverdue = (ElapsedSec > IdealMaxSec);
                const FLinearColor TCol = bOverdue ? ColdSteelUI::Danger : (bInGolden ? ColdSteelUI::Success : ColdSteelUI::HUDGold);
                FSlateDrawElement::MakeBox(Out, Layer + 1,
                    Geo.ToPaintGeometry(FVector2f(TimeX, H2 - 2.f / Scale), FSlateLayoutTransform(FVector2f(0.f, Y2 + 1.f / Scale))),
                    White, ESlateDrawEffect::None, FLinearColor(TCol.R, TCol.G, TCol.B, 0.42f));
                FSlateDrawElement::MakeBox(Out, Layer + 2,
                    Geo.ToPaintGeometry(FVector2f(NW, H2 + 2.f / Scale), FSlateLayoutTransform(FVector2f(FMath::Clamp(TimeX - NW * 0.5f, 0.f, W - NW), Y2 - 1.f / Scale))),
                    White, ESlateDrawEffect::None, bOverdue ? ColdSteelUI::Danger : (bInGolden ? ColdSteelUI::Success : ColdSteelUI::HUDGoldLight));
            }
            return Layer + 3;
        }

        // Track 2 (StirFry): Cook Progress + Scorch
        const float H2 = 6.f / Scale;
        FSlateDrawElement::MakeBox(Out, Layer, Geo.ToPaintGeometry(FVector2f(W, H2), FSlateLayoutTransform(FVector2f(0.f, Y2))),
            White, ESlateDrawEffect::None, ColdSteelUI::Content);
        const FLinearColor ProgCol = Progress01 >= 0.78f ? ColdSteelUI::Success : ColdSteelUI::HUDGold;
        FSlateDrawElement::MakeBox(Out, Layer + 1,
            Geo.ToPaintGeometry(FVector2f(W * Progress01, H2 - 2.f / Scale), FSlateLayoutTransform(FVector2f(0.f, Y2 + 1.f / Scale))),
            White, ESlateDrawEffect::None, ProgCol);
        FSlateDrawElement::MakeBox(Out, Layer + 2,
            Geo.ToPaintGeometry(FVector2f(1.5f / Scale, H2 + 2.f / Scale), FSlateLayoutTransform(FVector2f(W * 0.78f, Y2 - 1.f / Scale))),
            White, ESlateDrawEffect::None, ColdSteelUI::HUDGoldLight);

        if (Scorch01 > 0.02f)
        {
            const float SW = W * FMath::Min(0.45f, Scorch01 * 0.45f);
            FSlateDrawElement::MakeBox(Out, Layer + 2,
                Geo.ToPaintGeometry(FVector2f(SW, H2 - 2.f / Scale), FSlateLayoutTransform(FVector2f(W - SW, Y2 + 1.f / Scale))),
                White, ESlateDrawEffect::None, ColdSteelUI::Danger);
        }
        return Layer + 3;
    }

private:
    float Scale = 1.f;
    bool bStewTimeMode = false;
    float TempC = 28.f;
    float TargetMinC = 155.f;
    float TargetMaxC = 210.f;
    float ScaleMaxC = 250.f;
    float Progress01 = 0.f;
    float Scorch01 = 0.f;
    float ElapsedSec = 0.f;
    float MinPlateSec = 8.f;
    float IdealMinSec = 12.f;
    float IdealMaxSec = 16.f;
    float MaxOvercookSec = 24.f;
    bool bTimerActive = false;
};

void UColdSteelCookingWidget::NativeOnInitialized()
{
    Super::NativeOnInitialized();
    SetIsFocusable(true);
    UiScale = FMath::Max(0.5f, ColdSteelUI::PixelScale(this));
    if (auto* GI = GetGameInstance())
    {
        Cooking = GI->GetSubsystem<UColdSteelCookingSystem>();
        Model = GI->GetSubsystem<UColdSteelStatusModel>();
    }
    if (Model && !ModelChangedHandle.IsValid())
    {
        ModelChangedHandle = Model->OnChanged.AddUObject(this, &UColdSteelCookingWidget::OnModelChanged);
    }
    if (FSlateApplication::IsInitialized() && !AppActivationHandle.IsValid())
    {
        AppActivationHandle = FSlateApplication::Get().OnApplicationActivationStateChanged().AddUObject(
            this, &UColdSteelCookingWidget::OnApplicationActivationChanged);
    }
}

void UColdSteelCookingWidget::OnModelChanged()
{
    bRecipeListDirty = true;
    LastIngredientsRecipeId = NAME_None;
    if (!bClosed && Cooking)
    {
        RebuildRecipeList();
        RebuildIngredientRows();
        RefreshUI();
    }
    if (IsManualReaderOpen())
    {
        ManualReader->RefreshPantryState();
    }
}

void UColdSteelCookingWidget::OnApplicationActivationChanged(bool bIsActive)
{
    if (!bIsActive && !bClosed && Cooking)
    {
        Cooking->HandleWindowDeactivated();
        RefreshUI();
    }
}

const FSlateBrush* UColdSteelCookingWidget::LoadItemIconBrush(const FString& Def)
{
    if (Def.IsEmpty() || !Model) return nullptr;
    if (const auto* Found = IconBrushes.Find(Def); Found && Found->IsValid())
    {
        return Found->Get();
    }
    const FColdSteelItem Sample = Model->CreateItem(Def, 1);
    const FString RelIcon = ColdSteelInventory::Text(Sample, TEXT("ue_icon"));
    if (RelIcon.IsEmpty()) return nullptr;

    UTexture2D* Tex = ColdSteelWorkbenchTheme::LoadIcon(this, RelIcon);
    if (!Tex) return nullptr;

    IconTextures.Add(Def, Tex);
    TSharedPtr<FSlateBrush> Brush = MakeShared<FSlateBrush>();
    Brush->SetResourceObject(Tex);
    Brush->ImageSize = FVector2D(Tex->GetSizeX(), Tex->GetSizeY());
    Brush->DrawAs = ESlateBrushDrawType::Image;
    IconBrushes.Add(Def, Brush);
    return Brush.Get();
}

bool UColdSteelCookingWidget::Configure(AActor* Station)
{
    if (!Cooking && GetGameInstance()) Cooking = GetGameInstance()->GetSubsystem<UColdSteelCookingSystem>();
    if (!Model && GetGameInstance()) Model = GetGameInstance()->GetSubsystem<UColdSteelStatusModel>();
    if (Model && !ModelChangedHandle.IsValid())
    {
        ModelChangedHandle = Model->OnChanged.AddUObject(this, &UColdSteelCookingWidget::OnModelChanged);
    }
    if (!Cooking || !Cooking->OpenSession(Station)) return false;

    // Auto-select the next pending Chef Apprenticeship dish so learners immediately see their target!
    if (Model)
    {
        const auto ChefStage = ChefApprenticeship::Stage(Model->ProfileView());
        if (ChefApprenticeship::IsActiveQuest(ChefStage))
        {
            const FName TargetId = !ChefApprenticeship::HasCompletedStirFry(ChefStage)
                ? FName(ChefApprenticeship::StirFryRecipe)
                : FName(ChefApprenticeship::SimmerRecipe);
            if (Cooking->FindRecipe(TargetId))
            {
                Cooking->SelectRecipe(TargetId);
            }
        }
    }

    Workbench = Station;
    bClosed = false;
    bClosingDrawer = false;
    bCloseAnimationDone = false;
    bStartingTabletop = false;
    bPendingPractice = false;
    DrawerMotion = 0.f; // Waits for Backpack slide-in, then emerges Right-to-Left from behind Backpack left edge!
    LastStepRecipeId = NAME_None;
    LastIngredientsRecipeId = NAME_None;
    LastCuttingRecipeId = NAME_None;
    LastAppliedHeat = -1;
    bRecipeListDirty = true;

    // Attach client-only 3D Tabletop Visuals & Smooth Chef POV Camera (with local NPC occlusion hiding!)
    UStaticMeshComponent* BenchMesh = nullptr;
    if (auto* Piece = Cast<AVoxelBuildPrefabActor>(Station))
    {
        BenchMesh = Piece->Body();
    }
    if (!BenchMesh && Station)
    {
        BenchMesh = Station->FindComponentByClass<UStaticMeshComponent>();
    }

    if (BenchMesh && GetWorld() && GetWorld()->GetNetMode() != NM_DedicatedServer)
    {
        TabletopVisual = NewObject<UCookingWorkbenchVisualComponent>(Station, NAME_None, RF_Transient);
        if (TabletopVisual)
        {
            Station->AddInstanceComponent(TabletopVisual);
            TabletopVisual->RegisterComponent();
            TabletopVisual->BeginTabletop(BenchMesh, Cooking);
            Cooking->BindVisual(TabletopVisual);
        }

        FActorSpawnParameters Spawn;
        Spawn.ObjectFlags |= RF_Transient;
        Spawn.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
        WorldView = GetWorld()->SpawnActor<ACookingWorldView>(ACookingWorldView::StaticClass(), BenchMesh->GetComponentTransform(), Spawn);
        if (WorldView && WorldView->Prepare(GetOwningPlayer(), BenchMesh))
        {
            WorldView->Enter();
        }
    }

    RebuildRecipeList();
    RebuildIngredientRows();
    RebuildStepChecklist();
    RebuildCuttingRows();
    RefreshUI();
    return true;
}

bool UColdSteelCookingWidget::IsInTabletopMinigame() const
{
    if (bClosed || !Cooking) return false;
    const ECookingPhase Ph = Cooking->CurrentPhase();
    return Ph == ECookingPhase::ActiveTabletop
        || Ph == ECookingPhase::PlatingAnim
        || Ph == ECookingPhase::PendingNetwork
        || Ph == ECookingPhase::Complete;
}

void UColdSteelCookingWidget::ShowManagementInventory(bool bOpen)
{
    if (auto* PC = Cast<AFPSGAMEPlayerController>(GetOwningPlayer()))
    {
        if (auto* HUD = PC->GetColdSteelHUD())
        {
            if (bOpen) HUD->SetCookingManagement(true);
            else HUD->SetCookingDrawerOpen(false);
        }
    }
}

float UColdSteelCookingWidget::GetBagDrawerProgress() const
{
    if (auto* PC = Cast<AFPSGAMEPlayerController>(GetOwningPlayer()))
    {
        if (auto* HUD = PC->GetColdSteelHUD())
        {
            return HUD->CookingDrawerProgress();
        }
    }
    return (bClosingDrawer || bStartingTabletop) ? 0.f : 1.f;
}

bool UColdSteelCookingWidget::ContainsManagement(FVector2D ScreenPosition) const
{
    if (IsManualReaderOpen()) return true;
    return PreviewDrawerInnerBox.IsValid()
        && PreviewDrawerOuterBox.IsValid()
        && PreviewDrawerOuterBox->GetVisibility() != EVisibility::Collapsed
        && PreviewDrawerInnerBox->GetCachedGeometry().IsUnderLocation(ScreenPosition);
}

bool UColdSteelCookingWidget::IsDrawerInputReady() const
{
    return !bClosed && !bClosingDrawer && !bStartingTabletop
        && DrawerMotion > 0.65f && GetBagDrawerProgress() > 1.f - KINDA_SMALL_NUMBER;
}

bool UColdSteelCookingWidget::BeginAnimatedClose()
{
    if (bCloseAnimationDone || bClosed) return false;
    const bool bInPreview = !Cooking || Cooking->CurrentPhase() == ECookingPhase::Preview || Cooking->CurrentPhase() == ECookingPhase::Idle;
    if (!bInPreview || !PreviewDrawerOuterBox.IsValid() || GetBagDrawerProgress() <= KINDA_SMALL_NUMBER)
    {
        return false;
    }
    if (!bClosingDrawer)
    {
        bClosingDrawer = true;
        bStartingTabletop = false;
        // Keep paired layout while both Backpack and Cooking Drawer glide Left->Right off-screen together!
        ShowManagementInventory(false);
    }
    return true;
}

void UColdSteelCookingWidget::FinishCloseImmediately()
{
    if (bClosed) return;
    bCloseAnimationDone = true;
    bClosed = true;
    bClosingDrawer = false;
    bStartingTabletop = false;
    if (auto* PC = Cast<AFPSGAMEPlayerController>(GetOwningPlayer()))
        PC->CloseCooking();
}

void UColdSteelCookingWidget::HandleSpaceLock()
{
    HandleCookKey(EKeys::SpaceBar);
}

bool UColdSteelCookingWidget::HandleCookKey(const FKey& Key)
{
    if (bClosed || bClosingDrawer || !Cooking) return false;
    if (IsManualReaderOpen())
    {
        if (Key == EKeys::Escape || Key == EKeys::B) { CloseCookingManual(); return true; }
        if (Key == EKeys::Left || Key == EKeys::A) { if (ManualReader) ManualReader->Flip(-1); return true; }
        if (Key == EKeys::Right || Key == EKeys::D) { if (ManualReader) ManualReader->Flip(1); return true; }
        return true;
    }
    const ECookingPhase Ph = Cooking->CurrentPhase();

    if (Key == EKeys::Escape)
    {
        if (Ph == ECookingPhase::PlatingAnim || Ph == ECookingPhase::PendingNetwork)
        {
            return true;
        }
        if (Ph == ECookingPhase::ActiveTabletop && Cooking->IsInCuttingBoardMode())
        {
            Cooking->ExitCuttingBoardMode();
            if (WorldView) WorldView->SetCuttingBoardView(false);
            RefreshUI();
            UpdateTabletopHover();
            return true;
        }
        if (Ph == ECookingPhase::ActiveTabletop || Ph == ECookingPhase::Complete)
        {
            Cooking->ResetToPreview();
            if (WorldView) WorldView->SetCuttingBoardView(false);
            DrawerMotion = 0.f;
            bStartingTabletop = false;
            bClosingDrawer = false;
            bRecipeListDirty = true;
            LastIngredientsRecipeId = NAME_None;
            ShowManagementInventory(true);
            RebuildRecipeList();
            RebuildIngredientRows();
            RefreshUI();
            return true;
        }
        if (auto* PC = Cast<AFPSGAMEPlayerController>(GetOwningPlayer())) PC->CloseCooking();
        return true;
    }

    if (Ph == ECookingPhase::ActiveTabletop)
    {
        // While zoomed vertically over the cutting board, ignore stove-only hotkeys to prevent accidental fires!
        if (Cooking->IsInCuttingBoardMode()) return false;
        if (Key == EKeys::SpaceBar)
        {
            Cooking->TriggerWokToss();
            RefreshUI();
            return true;
        }
        if (Key == EKeys::Zero  || Key == EKeys::NumPadZero)  { Cooking->SetHeatLevel(0); RefreshUI(); return true; }
        if (Key == EKeys::One   || Key == EKeys::NumPadOne)   { Cooking->SetHeatLevel(1); RefreshUI(); return true; }
        if (Key == EKeys::Two   || Key == EKeys::NumPadTwo)   { Cooking->SetHeatLevel(2); RefreshUI(); return true; }
        if (Key == EKeys::Three || Key == EKeys::NumPadThree) { Cooking->SetHeatLevel(3); RefreshUI(); return true; }
        if (Key == EKeys::F)
        {
            Cooking->RequestPlateDish();
            RefreshUI();
            return true;
        }
    }
    return false;
}

void UColdSteelCookingWidget::RequestClose()
{
    if (bClosed) return;
    if (IsManualReaderOpen())
    {
        CloseCookingManual();
        return;
    }
    if (Cooking)
    {
        const ECookingPhase Ph = Cooking->CurrentPhase();
        if (Ph == ECookingPhase::PlatingAnim || Ph == ECookingPhase::PendingNetwork) return;
        if (Ph == ECookingPhase::ActiveTabletop && Cooking->IsInCuttingBoardMode())
        {
            Cooking->ExitCuttingBoardMode();
            if (WorldView) WorldView->SetCuttingBoardView(false);
            RefreshUI();
            UpdateTabletopHover();
            return;
        }
        if (Ph == ECookingPhase::ActiveTabletop || Ph == ECookingPhase::Complete)
        {
            Cooking->ResetToPreview();
            if (WorldView) WorldView->SetCuttingBoardView(false);
            DrawerMotion = 0.f;
            bStartingTabletop = false;
            bClosingDrawer = false;
            bRecipeListDirty = true;
            LastIngredientsRecipeId = NAME_None;
            ShowManagementInventory(true);
            RebuildRecipeList();
            RebuildIngredientRows();
            RefreshUI();
            return;
        }
    }
    if (auto* PC = Cast<AFPSGAMEPlayerController>(GetOwningPlayer())) PC->CloseCooking();
}

void UColdSteelCookingWidget::EndSession()
{
    bClosed = true;
    bClosingDrawer = false;
    bStartingTabletop = false;
    if (ManualReader)
    {
        ManualReader->ReleasePreview(true);
        ManualReader->RemoveFromParent();
        ManualReader = nullptr;
    }
    if (auto* PC = Cast<AFPSGAMEPlayerController>(GetOwningPlayer()))
    {
        if (auto* HUD = PC->GetColdSteelHUD())
        {
            HUD->SetCookingManagement(false);
        }
    }
    if (Model && ModelChangedHandle.IsValid())
    {
        Model->OnChanged.Remove(ModelChangedHandle);
        ModelChangedHandle.Reset();
    }
    if (FSlateApplication::IsInitialized() && AppActivationHandle.IsValid())
    {
        FSlateApplication::Get().OnApplicationActivationStateChanged().Remove(AppActivationHandle);
        AppActivationHandle.Reset();
    }
    SetCursor(EMouseCursor::Default);
    if (Cooking)
    {
        Cooking->BindVisual(nullptr);
        Cooking->CloseSession();
    }
    if (TabletopVisual)
    {
        TabletopVisual->EndTabletop();
        TabletopVisual->DestroyComponent();
        TabletopVisual = nullptr;
    }
    if (WorldView)
    {
        WorldView->Leave();
        WorldView->Destroy();
        WorldView = nullptr;
    }
    Workbench.Reset();
}

FString UColdSteelCookingWidget::ItemDisplayName(const FString& Def) const
{
    if (!Model) return Def;
    const FColdSteelItem Sample = Model->CreateItem(Def, 1);
    const FString N = ColdSteelInventory::Text(Sample, TEXT("name"));
    return N.IsEmpty() ? Def : N;
}

bool UColdSteelCookingWidget::IsCursorOverHudCard() const
{
    auto Under = [this](const TSharedPtr<SWidget>& W) -> bool
    {
        return W.IsValid() && W->GetVisibility() != EVisibility::Collapsed
            && (W->IsHovered() || (bHasPointer && W->GetCachedGeometry().IsUnderLocation(PointerScreen)));
    };
    return Under(StepCardBox) || Under(TempCardBox) || Under(BottomBarBox);
}

bool UColdSteelCookingWidget::PointerRay(FVector& OutOrigin, FVector& OutDirection) const
{
    APlayerController* PC = GetOwningPlayer();
    if (!PC) return false;
    // Primary path: UE native viewport-space DeprojectMousePositionToWorld guarantees 1:1 pixel accuracy
    // across docked PIE viewports, standalone windows, and High-DPI Windows (125%/150%/200%) scaling!
    if (PC->DeprojectMousePositionToWorld(OutOrigin, OutDirection))
    {
        return true;
    }
    if (!bHasPointer) return false;
    FVector2D Pixels, Viewport;
    USlateBlueprintLibrary::AbsoluteToViewport(this, PointerScreen, Pixels, Viewport);
    return PC->DeprojectScreenPositionToWorld(Pixels.X, Pixels.Y, OutOrigin, OutDirection);
}

FCookingTableHit UColdSteelCookingWidget::TraceCurrentPointer() const
{
    if (!TabletopVisual || !Cooking || IsManualReaderOpen()) return {};
    const ECookingPhase Ph = Cooking->CurrentPhase();
    if (Ph == ECookingPhase::ActiveTabletop)
    {
        if (IsCursorOverHudCard()) return {};
        FVector Origin, Dir;
        return PointerRay(Origin, Dir) ? TabletopVisual->TraceTabletop(Origin, Dir.GetSafeNormal()) : FCookingTableHit{};
    }
    if (Ph == ECookingPhase::Preview)
    {
        if (bHasPointer && ContainsManagement(PointerScreen)) return {};
        FVector Origin, Dir;
        if (!PointerRay(Origin, Dir)) return {};
        const FCookingTableHit Hit = TabletopVisual->TraceTabletop(Origin, Dir.GetSafeNormal());
        return (Hit.Object == ECookingTableObject::Manual) ? Hit : FCookingTableHit{};
    }
    return {};
}

TSharedRef<SWidget> UColdSteelCookingWidget::RebuildWidget()
{
    UiScale = FMath::Max(0.5f, ColdSteelUI::PixelScale(this));
    const float S = UiScale;
    DrawerWidthPx = 720.f;

    // Authoritative Cold Steel V2 workbench tokens (unified with Blacksmith/Woodworking/Smelting)
    GlassPanelBrush    = ColdSteelWorkbenchTheme::ShellBrush(S);
    TabletopHudBrush   = ColdSteelUI::RoundedBrush(ColdSteelUI::HUDGlassTint, ColdSteelUI::PanelRadius / S, ColdSteelUI::HUDGlassBorder, 1.f / S);
    GlassFallbackBrush = ColdSteelUI::RoundedBrush(ColdSteelUI::GlassFallback, ColdSteelUI::PanelRadius / S);
    HeaderBarBrush     = ColdSteelWorkbenchTheme::HeaderBrush(S);
    FooterBarBrush     = ColdSteelWorkbenchTheme::FooterBrush(S);
    CardBrush          = ColdSteelWorkbenchTheme::CardBrush(S, false, ColdSteelWorkbenchTheme::AccentFire);
    ChipBrush          = ColdSteelWorkbenchTheme::InsetBrush(S, ColdSteelWorkbenchTheme::CardBorder);
    StepActiveBrush    = ColdSteelUI::RoundedBrush(ColdSteelUI::AttributeRow, 4.f / S, FLinearColor::Transparent, 0.f);
    HoverCardBrush     = ColdSteelUI::RoundedBrush(ColdSteelUI::TooltipGlass, ColdSteelUI::CardRadius / S, ColdSteelUI::HUDGoldRim, 1.f / S);
    BadgeStirBrush     = ColdSteelUI::RoundedBrush(ColdSteelUI::ExclusiveCard, 4.f / S, ColdSteelUI::HUDGold, 1.f / S);
    BadgeStewBrush     = ColdSteelUI::RoundedBrush(ColdSteelUI::HUDChipFill, 4.f / S, ColdSteelUI::Accent, 1.f / S);
    BadgeDangerBrush   = ColdSteelUI::RoundedBrush(FLinearColor(0.24f, 0.08f, 0.11f, 0.90f), 4.f / S, ColdSteelUI::Danger, 1.f / S);
    BadgeSuccessBrush  = ColdSteelUI::RoundedBrush(FLinearColor(0.08f, 0.22f, 0.16f, 0.90f), 4.f / S, ColdSteelUI::Success, 1.f / S);
    DividerGoldBrush   = ColdSteelUI::RoundedBrush(FLinearColor(ColdSteelUI::HUDGold.R, ColdSteelUI::HUDGold.G, ColdSteelUI::HUDGold.B, 0.34f), 0.f, FLinearColor::Transparent, 0.f);
    CraftBadgeBrush    = ColdSteelWorkbenchTheme::PillBrush(S, ColdSteelWorkbenchTheme::AccentFireBg, ColdSteelWorkbenchTheme::AccentFire, 8.f);

    NormalBtnStyle     = ColdSteelUI::ButtonStyle(S);
    SelectedBtnStyle   = FButtonStyle()
        .SetNormal(ColdSteelUI::RoundedBrush(ColdSteelUI::ExclusiveCard, ColdSteelUI::ButtonRadius / S, ColdSteelUI::HUDGold, 1.2f / S))
        .SetHovered(ColdSteelUI::RoundedBrush(ColdSteelUI::ExclusiveCardHover, ColdSteelUI::ButtonRadius / S, ColdSteelUI::HUDGoldLight, 1.2f / S))
        .SetPressed(ColdSteelUI::RoundedBrush(ColdSteelUI::ExclusiveCardPressed, ColdSteelUI::ButtonRadius / S, ColdSteelUI::HUDGold, 1.2f / S))
        .SetDisabled(ColdSteelUI::RoundedBrush(ColdSteelUI::ButtonDisabled, ColdSteelUI::ButtonRadius / S, ColdSteelUI::Border, 1.f / S));
    PrimaryBtnStyle    = SelectedBtnStyle;
    ReadyPlateBtnStyle = FButtonStyle()
        .SetNormal(ColdSteelUI::RoundedBrush(FLinearColor(0.11f, 0.25f, 0.19f, 0.92f), ColdSteelUI::ButtonRadius / S, ColdSteelUI::Success, 1.2f / S))
        .SetHovered(ColdSteelUI::RoundedBrush(FLinearColor(0.15f, 0.34f, 0.26f, 0.96f), ColdSteelUI::ButtonRadius / S, ColdSteelUI::Success, 1.4f / S))
        .SetPressed(ColdSteelUI::RoundedBrush(FLinearColor(0.08f, 0.19f, 0.14f, 0.96f), ColdSteelUI::ButtonRadius / S, ColdSteelUI::Success, 1.2f / S))
        .SetDisabled(ColdSteelUI::RoundedBrush(ColdSteelUI::ButtonDisabled, ColdSteelUI::ButtonRadius / S, ColdSteelUI::Border, 1.f / S));
    CloseEscBtnStyle   = ColdSteelWorkbenchTheme::MakeButtonStyle(S, ColdSteelWorkbenchTheme::EButtonKind::CloseEsc, ColdSteelWorkbenchTheme::AccentFire);

    // Unified Cold Steel V2 typography: Bold 700 ONLY for drawer title, SemiBold 600 for section/buttons/chips, Regular 400 for body.
    const FSlateFontInfo DrawerTitleFont = ColdSteelWorkbenchTheme::WorkbenchFont(17.5f, S, false, true);
    const FSlateFontInfo HeroNumFont     = ColdSteelWorkbenchTheme::WorkbenchFont(20.f, S, true, true);
    const FSlateFontInfo TitleFont       = ColdSteelWorkbenchTheme::WorkbenchFont(15.f, S, false, true);
    const FSlateFontInfo BodyFont        = ColdSteelWorkbenchTheme::WorkbenchFont(14.f, S, false, false);
    const FSlateFontInfo BtnFont         = ColdSteelWorkbenchTheme::WorkbenchFont(13.5f, S, false, true);
    const FSlateFontInfo SmallFont       = ColdSteelWorkbenchTheme::WorkbenchFont(12.f, S, false, false);
    const FSlateFontInfo SmallSemiFont   = ColdSteelWorkbenchTheme::WorkbenchFont(12.f, S, false, true);
    const FSlateFontInfo NumFont         = ColdSteelWorkbenchTheme::WorkbenchFont(14.f, S, true, true);
    const float BtnH = ColdSteelUI::ActionHeight / S;

    // Cold Steel V2 surface composition:
    //   - Opaque preview drawer (!bHudSurface): zero redundant GPU blur; machined gunsteel ShellBrush + SColdSteelWorkbenchChrome.
    //   - Translucent 3D tabletop corner HUD cards (bHudSurface): subtle frosted blur + SColdSteelCookChrome.
    auto MakeGlassCard = [this, S](const TSharedRef<SWidget>& Inner, FMargin Pad, bool bHudSurface = false) -> TSharedRef<SWidget>
    {
        if (!bHudSurface)
        {
            return SNew(SOverlay)
            + SOverlay::Slot()
            [
                SNew(SBorder)
                .BorderImage(&GlassPanelBrush)
                .Padding(Pad)
                [Inner]
            ]
            + SOverlay::Slot()
            [
                SNew(SColdSteelWorkbenchChrome)
                .AccentColor(ColdSteelWorkbenchTheme::AccentFire)
                .CornerRadiusPx(12.f)
                .PixelScale(S)
            ];
        }
        return SNew(SOverlay)
        + SOverlay::Slot()
        [
            SNew(SBackgroundBlur)
            .Visibility(EVisibility::HitTestInvisible)
            .BlurStrength(ColdSteelUI::GlassBlurStrength)
            .BlurRadius(ColdSteelUI::GlassBlurRadius)
            .CornerRadius(FVector4(ColdSteelUI::PanelRadius / S))
            .LowQualityFallbackBrush(&GlassFallbackBrush)
        ]
        + SOverlay::Slot()
        [
            SNew(SBorder)
            .BorderImage(&TabletopHudBrush)
            .Padding(Pad)
            [Inner]
        ]
        + SOverlay::Slot()
        [
            SNew(SColdSteelCookChrome)
            .Visibility(EVisibility::HitTestInvisible)
            .UiScale(S)
        ];
    };

    // Method filter row (全部 / 爆炒 / 炖蒸)
    TSharedRef<SHorizontalBox> FilterRow = SNew(SHorizontalBox);
    static const TCHAR* FilterNames[3] = {TEXT("全部"), TEXT("爆炒"), TEXT("炖蒸")};
    for (int32 I = 0; I < 3; ++I)
    {
        FilterRow->AddSlot().FillWidth(1.f).Padding(I == 0 ? FMargin(0, 0, 4.f / S, 0) : I == 2 ? FMargin(4.f / S, 0, 0, 0) : FMargin(2.f / S, 0))
        [
            SNew(SBox).HeightOverride(BtnH)
            [
                SAssignNew(FilterBtns[I], SButton)
                .IsFocusable(false)
                .ButtonStyle(I == MethodFilter ? &SelectedBtnStyle : &NormalBtnStyle)
                .OnClicked(FOnClicked::CreateUObject(this, &UColdSteelCookingWidget::OnFilterMethod, I))
                .HAlign(HAlign_Center).VAlign(VAlign_Center)
                .ContentPadding(FMargin(8.f / S, 0))
                [
                    SAssignNew(FilterBtnTexts[I], STextBlock)
                    .Font(BtnFont).AutoWrapText(false)
                    .ColorAndOpacity(I == MethodFilter ? ColdSteelUI::HUDGoldLight : ColdSteelUI::TextPrimary)
                    .Text(FText::FromString(FilterNames[I]))
                ]
            ]
        ];
    }

    // Heat control buttons (0..3) — standard 36px Cold-Steel buttons with 13.5px SemiBold text
    TSharedRef<SHorizontalBox> HeatRow = SNew(SHorizontalBox);
    static const TCHAR* HeatLabels[4] = {TEXT("0 关"), TEXT("1 文"), TEXT("2 中"), TEXT("3 旺")};
    for (int32 I = 0; I < 4; ++I)
    {
        HeatRow->AddSlot().FillWidth(1.f).Padding(I == 0 ? FMargin(0, 0, 3.f / S, 0) : I == 3 ? FMargin(3.f / S, 0, 0, 0) : FMargin(2.f / S, 0))
        [
            SNew(SBox).HeightOverride(BtnH)
            [
                SAssignNew(HeatBtns[I], SButton)
                .IsFocusable(false)
                .ButtonStyle(&NormalBtnStyle)
                .OnClicked(FOnClicked::CreateUObject(this, &UColdSteelCookingWidget::OnHeatClicked, I))
                .HAlign(HAlign_Center).VAlign(VAlign_Center)
                .ContentPadding(FMargin(4.f / S, 0))
                [
                    SAssignNew(HeatBtnTexts[I], STextBlock)
                    .Font(BtnFont).AutoWrapText(false)
                    .ColorAndOpacity(ColdSteelUI::TextPrimary)
                    .Text(FText::FromString(HeatLabels[I]))
                ]
            ]
        ];
    }

    // Scrollable main body inside the right-docked Blacksmith/Woodworking-style drawer
    TSharedRef<SScrollBox> RecipeScroll = SNew(SScrollBox)
        + SScrollBox::Slot()[SAssignNew(RecipeListBox, SVerticalBox)];
    ColdSteelUI::ApplyGoldScroll(RecipeScroll, FVector2D(5.5f / S, 5.5f / S));

    TSharedRef<SScrollBox> BodyScroll = SNew(SScrollBox)
        + SScrollBox::Slot()
        [
            SNew(SVerticalBox)
            // Card 1: Recipe Category & Selection (compact list)
            + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 10.f / S)
            [
                SNew(SBorder).BorderImage(&CardBrush).Padding(12.f / S)
                [
                    SNew(SVerticalBox)
                    + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 6.f / S)
                    [
                        SNew(STextBlock).Font(SmallFont).AutoWrapText(false)
                        .ColorAndOpacity(ColdSteelUI::TextTertiary).Text(FText::FromString(TEXT("菜系筛选 · 选择菜谱")))
                    ]
                    + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 8.f / S)[FilterRow]
                    + SVerticalBox::Slot().MaxHeight(162.f / S)[RecipeScroll]
                ]
            ]

            // Card 2: Dish Overview + 3-Column Material & Seasoning Table (Blacksmith/Woodworking layout!)
            + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 10.f / S)
            [
                SNew(SBorder).BorderImage(&CardBrush).Padding(12.f / S)
                [
                    SNew(SVerticalBox)
                    // Hero dish thumbnail + title + method pill
                    + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 8.f / S)
                    [
                        SNew(SHorizontalBox)
                        + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, 12.f / S, 0)
                        [
                            SNew(SBorder).BorderImage(&CardBrush).Padding(3.f / S)
                            [
                                SNew(SBox).WidthOverride(96.f / S).HeightOverride(54.f / S)
                                [
                                    SNew(SScaleBox).Stretch(EStretch::ScaleToFit)
                                    [
                                        SAssignNew(DishHeroIcon, SImage)
                                    ]
                                ]
                            ]
                        ]
                        + SHorizontalBox::Slot().FillWidth(1.f).VAlign(VAlign_Center)
                        [
                            SNew(SVerticalBox)
                            + SVerticalBox::Slot().AutoHeight()
                            [
                                SAssignNew(DishTitleText, STextBlock).Font(TitleFont).AutoWrapText(false)
                                .ColorAndOpacity(ColdSteelUI::HUDGoldLight)
                            ]
                            + SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Left).Padding(0, 5.f / S, 0, 0)
                            [
                                SAssignNew(DishMethodBadgeBorder, SBorder)
                                .BorderImage(&BadgeStirBrush)
                                .Padding(FMargin(8.f / S, 2.f / S))
                                [
                                    SAssignNew(DishMethodBadge, STextBlock).Font(SmallFont).AutoWrapText(false)
                                    .ColorAndOpacity(ColdSteelUI::HUDGoldLight)
                                ]
                            ]
                        ]
                    ]
                    + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 10.f / S)
                    [
                        SAssignNew(DishDescText, STextBlock).Font(SmallFont)
                        .ColorAndOpacity(ColdSteelUI::TextSecondary).AutoWrapText(true)
                    ]
                    // 3-Column Header (exact Blacksmith/Woodworking style: 原料 | 持有 / 需要 | 状态)
                    + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 4.f / S)
                    [
                        SNew(SHorizontalBox)
                        + SHorizontalBox::Slot().FillWidth(1.f)
                        [
                            SAssignNew(IngredientsHeaderText, STextBlock).Font(SmallFont).AutoWrapText(false)
                            .ColorAndOpacity(ColdSteelUI::TextTertiary).Text(FText::FromString(TEXT("所需新鲜食材与调料（城镇全局 · 背包 + 仓库）")))
                        ]
                        + SHorizontalBox::Slot().AutoWidth().Padding(10.f / S, 0, 0, 0)
                        [
                            SNew(SBox).WidthOverride(78.f / S)
                            [
                                SNew(STextBlock).Font(SmallFont).AutoWrapText(false).Justification(ETextJustify::Right)
                                .ColorAndOpacity(ColdSteelUI::TextTertiary).Text(FText::FromString(TEXT("持有 / 需要")))
                            ]
                        ]
                        + SHorizontalBox::Slot().AutoWidth().Padding(10.f / S, 0, 0, 0)
                        [
                            SNew(SBox).WidthOverride(42.f / S)
                            [
                                SNew(STextBlock).Font(SmallFont).AutoWrapText(false).Justification(ETextJustify::Right)
                                .ColorAndOpacity(ColdSteelUI::TextTertiary).Text(FText::FromString(TEXT("状态")))
                            ]
                        ]
                    ]
                    + SVerticalBox::Slot().AutoHeight()
                    [
                        SAssignNew(IngredientsBox, SVerticalBox)
                    ]
                ]
            ]

            // Card 3: 600s Coexisting Dish Buffs
            + SVerticalBox::Slot().AutoHeight()
            [
                SNew(SBorder).BorderImage(&CardBrush).Padding(12.f / S)
                [
                    SAssignNew(BuffsText, STextBlock).Font(SmallFont)
                    .ColorAndOpacity(ColdSteelUI::Success).AutoWrapText(true)
                ]
            ]
        ];
    ColdSteelUI::ApplyGoldScroll(BodyScroll, FVector2D(5.5f / S, 5.5f / S));

    // Right-Docked Blacksmith/Woodworking-Style Preview Drawer (Header + ScrollBody + Footer)
    TSharedRef<SWidget> PreviewDrawerInner = SNew(SVerticalBox)
        // Top Header Band (unified Cold Steel V2 craft badge + title + manual + Esc 关闭)
        + SVerticalBox::Slot().AutoHeight()
        [
            SNew(SBorder).BorderImage(&HeaderBarBrush).Padding(FMargin(16.f / S, 10.f / S))
            [
                SNew(SHorizontalBox)
                + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, 10.f / S, 0)
                [
                    SNew(SBox).WidthOverride(34.f / S).HeightOverride(34.f / S)
                    [
                        SNew(SBorder).BorderImage(&CraftBadgeBrush).HAlign(HAlign_Center).VAlign(VAlign_Center).Padding(FMargin(0))
                        [
                            SNew(STextBlock)
                            .Font(ColdSteelWorkbenchTheme::TextFont(16.f, S, ColdSteelUI::ETextWeight::SemiBold))
                            .ColorAndOpacity(ColdSteelWorkbenchTheme::AccentFireBright)
                            .AutoWrapText(false)
                            .Text(FText::FromString(TEXT("厨")))
                        ]
                    ]
                ]
                + SHorizontalBox::Slot().FillWidth(1.f).VAlign(VAlign_Center).Padding(0, 0, 8.f / S, 0)
                [
                    SNew(SVerticalBox)
                    + SVerticalBox::Slot().AutoHeight()
                    [
                        SNew(STextBlock).Font(DrawerTitleFont).AutoWrapText(false)
                        .OverflowPolicy(ETextOverflowPolicy::Ellipsis)
                        .ColorAndOpacity(ColdSteelUI::TextPrimary).Text(FText::FromString(TEXT("厨台·烹饪工作台")))
                    ]
                    + SVerticalBox::Slot().AutoHeight().Padding(0, 3.f / S, 0, 0)
                    [
                        SAssignNew(ChefHeaderText, STextBlock).Font(SmallFont).AutoWrapText(false)
                        .OverflowPolicy(ETextOverflowPolicy::Ellipsis)
                        .ColorAndOpacity(ColdSteelUI::HUDGoldLight)
                    ]
                ]
                + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, 6.f / S, 0)
                [
                    SNew(SBox).HeightOverride(32.f / S)
                    [
                        SNew(SButton)
                        .IsFocusable(false)
                        .ButtonStyle(&SelectedBtnStyle)
                        .OnClicked(FOnClicked::CreateUObject(this, &UColdSteelCookingWidget::OnOpenManualClicked))
                        .HAlign(HAlign_Center).VAlign(VAlign_Center)
                        .ContentPadding(FMargin(12.f / S, 0))
                        [
                            SNew(STextBlock).Font(BtnFont).AutoWrapText(false)
                            .ColorAndOpacity(ColdSteelUI::HUDGoldLight).Text(FText::FromString(TEXT("厨师手册")))
                        ]
                    ]
                ]
                + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
                [
                    SNew(SBox).WidthOverride(78.f / S).HeightOverride(32.f / S)
                    [
                        SNew(SButton)
                        .IsFocusable(false)
                        .ButtonStyle(&CloseEscBtnStyle)
                        .OnClicked(FOnClicked::CreateUObject(this, &UColdSteelCookingWidget::OnCloseClicked))
                        .HAlign(HAlign_Center).VAlign(VAlign_Center)
                        .ContentPadding(FMargin(6.f / S, 0))
                        [
                            SNew(STextBlock).Font(BtnFont).AutoWrapText(false)
                            .ColorAndOpacity(ColdSteelUI::TextPrimary).Text(FText::FromString(ColdSteelWorkbenchTheme::EscCloseCaption()))
                        ]
                    ]
                ]
            ]
        ]
        // Scrollable Body Area
        + SVerticalBox::Slot().FillHeight(1.f).Padding(12.f / S, 10.f / S)
        [
            BodyScroll
        ]
        // Fixed Action Footer (exact Blacksmith/Woodworking footer!)
        + SVerticalBox::Slot().AutoHeight()
        [
            SNew(SBorder).BorderImage(&FooterBarBrush).Padding(FMargin(14.f / S, 10.f / S))
            [
                SNew(SVerticalBox)
                + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 8.f / S)
                [
                    SAssignNew(PreviewStatusText, STextBlock).Font(SmallFont)
                    .ColorAndOpacity(ColdSteelUI::TextSecondary).AutoWrapText(true)
                ]
                + SVerticalBox::Slot().AutoHeight()
                [
                    SNew(SHorizontalBox)
                    + SHorizontalBox::Slot().FillWidth(1.f).Padding(0, 0, 6.f / S, 0)
                    [
                        SNew(SBox).HeightOverride(BtnH)
                        [
                            SAssignNew(StartCookBtn, SButton)
                            .IsFocusable(false)
                            .ButtonStyle(&PrimaryBtnStyle)
                            .OnClicked(FOnClicked::CreateUObject(this, &UColdSteelCookingWidget::OnStartClicked, false))
                            .HAlign(HAlign_Center).VAlign(VAlign_Center)
                            .ContentPadding(FMargin(12.f / S, 0))
                            [
                                SAssignNew(StartCookBtnText, STextBlock).Font(BtnFont).AutoWrapText(false)
                                .ColorAndOpacity(ColdSteelUI::HUDGoldLight).Text(FText::FromString(TEXT("开灶制作")))
                            ]
                        ]
                    ]
                    + SHorizontalBox::Slot().FillWidth(0.52f)
                    [
                        SNew(SBox).HeightOverride(BtnH)
                        [
                            SAssignNew(PracticeBtn, SButton)
                            .IsFocusable(false)
                            .ButtonStyle(&NormalBtnStyle)
                            .OnClicked(FOnClicked::CreateUObject(this, &UColdSteelCookingWidget::OnStartClicked, true))
                            .HAlign(HAlign_Center).VAlign(VAlign_Center)
                            .ContentPadding(FMargin(16.f / S, 0))
                            [
                                SNew(STextBlock).Font(BtnFont).AutoWrapText(false)
                                .ColorAndOpacity(ColdSteelUI::TextPrimary).Text(FText::FromString(TEXT("试火练习")))
                            ]
                        ]
                    ]
                ]
            ]
        ];

    // Live 3D Tabletop Corner Cards (Cold-Steel UI Standard: 20/16/14/12 px tiers, recessed chips, hairline gold rules)
    TSharedRef<SWidget> StepCardInner = SNew(SVerticalBox)
        + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 8.f / S)
        [
            SNew(SHorizontalBox)
            + SHorizontalBox::Slot().FillWidth(1.f).VAlign(VAlign_Center)
            [
                SAssignNew(LiveHeaderText, STextBlock).Font(TitleFont).AutoWrapText(false)
                .ColorAndOpacity(ColdSteelUI::HUDGoldLight)
            ]
            + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(8.f / S, 0, 0, 0)
            [
                SAssignNew(LiveMethodPillBorder, SBorder)
                .BorderImage(&BadgeStirBrush)
                .Padding(FMargin(7.f / S, 2.f / S))
                [
                    SAssignNew(LiveMethodPillText, STextBlock).Font(SmallSemiFont).AutoWrapText(false)
                    .ColorAndOpacity(ColdSteelUI::HUDGoldLight)
                ]
            ]
        ]
        + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 8.f / S)
        [
            SNew(SBox).HeightOverride(1.f / S)
            [
                SNew(SBorder).BorderImage(&DividerGoldBrush).Padding(0)
            ]
        ]
        + SVerticalBox::Slot().AutoHeight()
        [
            SAssignNew(StepListBox, SVerticalBox)
        ];

    auto MakeMetricChip = [this, S, SmallFont, NumFont](const TCHAR* DefaultLabel, TSharedPtr<STextBlock>* OutLabel, TSharedPtr<STextBlock>& OutValue) -> TSharedRef<SWidget>
    {
        TSharedPtr<STextBlock> Lbl;
        TSharedRef<SWidget> Chip = SNew(SBorder)
            .BorderImage(&ChipBrush)
            .Padding(FMargin(8.f / S, 6.f / S))
            [
                SNew(SVerticalBox)
                + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 2.f / S)
                [
                    SAssignNew(Lbl, STextBlock).Font(SmallFont).AutoWrapText(false)
                    .Justification(ETextJustify::Center)
                    .ColorAndOpacity(ColdSteelUI::TextTertiary)
                    .Text(FText::FromString(DefaultLabel))
                ]
                + SVerticalBox::Slot().AutoHeight()
                [
                    SAssignNew(OutValue, STextBlock).Font(NumFont).AutoWrapText(false)
                    .Justification(ETextJustify::Center)
                    .ColorAndOpacity(ColdSteelUI::TextPrimary)
                ]
            ];
        if (OutLabel) *OutLabel = Lbl;
        return Chip;
    };

    TSharedRef<SWidget> TempCardInner = SNew(SVerticalBox)
        // Top-Right Card Header + Semantic Status Pill
        + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 8.f / S)
        [
            SNew(SHorizontalBox)
            + SHorizontalBox::Slot().FillWidth(1.f).VAlign(VAlign_Center)
            [
                SAssignNew(RightCardTitleText, STextBlock).Font(TitleFont).AutoWrapText(false)
                .ColorAndOpacity(ColdSteelUI::HUDGoldLight)
                .Text(FText::FromString(TEXT("火候与锅况")))
            ]
            + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(8.f / S, 0, 0, 0)
            [
                SAssignNew(RightCardBadgeBorder, SBorder)
                .BorderImage(&BadgeStewBrush)
                .Padding(FMargin(8.f / S, 2.f / S))
                [
                    SAssignNew(RightCardBadgeText, STextBlock).Font(SmallSemiFont).AutoWrapText(false)
                    .ColorAndOpacity(ColdSteelUI::TextPrimary)
                    .Text(FText::FromString(TEXT("关火")))
                ]
            ]
        ]
        + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 10.f / S)
        [
            SNew(SBox).HeightOverride(1.f / S)
            [
                SNew(SBorder).BorderImage(&DividerGoldBrush).Padding(0)
            ]
        ]
        // Stove Telemetry Body (Main Tabletop View)
        + SVerticalBox::Slot().AutoHeight()
        [
            SAssignNew(StoveTelemetryBox, SVerticalBox)
            + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 6.f / S)
            [
                SNew(SHorizontalBox)
                + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Bottom)
                [
                    SAssignNew(LiveTempValueText, STextBlock).Font(HeroNumFont).AutoWrapText(false)
                    .ColorAndOpacity(ColdSteelUI::TextPrimary)
                    .Text(FText::FromString(TEXT("28 °C")))
                ]
                + SHorizontalBox::Slot().FillWidth(1.f).VAlign(VAlign_Bottom).Padding(8.f / S, 0, 0, 2.f / S)
                [
                    SAssignNew(LiveTempBandText, STextBlock).Font(SmallFont).AutoWrapText(false)
                    .Justification(ETextJustify::Right)
                    .ColorAndOpacity(ColdSteelUI::TextSecondary)
                ]
            ]
            + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 10.f / S)
            [
                SAssignNew(TempMeter, SCookingTempMeter).UiScale(S)
            ]
            // 3-Column Cold-Steel Recessed Metric Chips
            + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 8.f / S)
            [
                SNew(SHorizontalBox)
                + SHorizontalBox::Slot().FillWidth(1.f).Padding(0, 0, 4.f / S, 0)
                [
                    MakeMetricChip(TEXT("熟度"), &MetricDoneLabelText, MetricDoneValueText)
                ]
                + SHorizontalBox::Slot().FillWidth(1.f).Padding(2.f / S, 0)
                [
                    MakeMetricChip(TEXT("颠勺"), &MetricTechLabelText, MetricTechValueText)
                ]
                + SHorizontalBox::Slot().FillWidth(1.f).Padding(4.f / S, 0, 0, 0)
                [
                    MakeMetricChip(TEXT("预估评分"), &MetricScoreLabelText, MetricScoreValueText)
                ]
            ]
            + SVerticalBox::Slot().AutoHeight()[HeatRow]
        ]
        // Cutting-Board Telemetry Body (Vertical Overhead Prep View — Per-Ingredient Cut-Count Judgment!)
        + SVerticalBox::Slot().AutoHeight()
        [
            SAssignNew(CuttingTelemetryBox, SVerticalBox)
            .Visibility(EVisibility::Collapsed)
            + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 6.f / S)
            [
                SNew(STextBlock).Font(SmallFont).AutoWrapText(true)
                .ColorAndOpacity(ColdSteelUI::TextSecondary)
                .Text(FText::FromString(TEXT("点击砧板生鲜 1 击 1 刀，切满规定刀数即成片；切过头将扣分。")))
            ]
            + SVerticalBox::Slot().AutoHeight()
            [
                SAssignNew(CuttingListBox, SVerticalBox)
            ]
        ]
        // Shared Mistake / Scorch Warning Strip (collapsed when 0 mistakes & 0 scorch risk)
        + SVerticalBox::Slot().AutoHeight().Padding(0, 8.f / S, 0, 0)
        [
            SAssignNew(LiveScorchBox, SBorder)
            .Visibility(EVisibility::Collapsed)
            .BorderImage(&BadgeDangerBrush)
            .Padding(FMargin(10.f / S, 6.f / S))
            [
                SAssignNew(LiveScorchText, STextBlock).Font(SmallSemiFont).AutoWrapText(true)
                .ColorAndOpacity(ColdSteelUI::Danger)
            ]
        ];

    TSharedRef<SWidget> BottomInner = SNew(SVerticalBox)
        // Recessed Guidance Banner Strip (Semantic Badge + 14px SemiBold Single-Line Guidance)
        + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 10.f / S)
        [
            SNew(SBorder)
            .BorderImage(&ChipBrush)
            .Padding(FMargin(12.f / S, 7.f / S))
            [
                SNew(SHorizontalBox)
                + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, 10.f / S, 0)
                [
                    SAssignNew(BannerBadgeBorder, SBorder)
                    .BorderImage(&BadgeStirBrush)
                    .Padding(FMargin(8.f / S, 2.f / S))
                    [
                        SAssignNew(BannerBadgeText, STextBlock).Font(SmallSemiFont).AutoWrapText(false)
                        .ColorAndOpacity(ColdSteelUI::HUDGoldLight)
                        .Text(FText::FromString(TEXT("指引")))
                    ]
                ]
                + SHorizontalBox::Slot().FillWidth(1.f).VAlign(VAlign_Center)
                [
                    SAssignNew(LiveBannerText, STextBlock).Font(BtnFont).Justification(ETextJustify::Left)
                    .ColorAndOpacity(ColdSteelUI::TextPrimary).AutoWrapText(false)
                ]
            ]
        ]
        // Row A: Main Stove Tabletop Controls
        + SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center)
        [
            SAssignNew(MainActionRow, SHorizontalBox)
            + SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 8.f / S, 0)
            [
                SNew(SBox).HeightOverride(BtnH)
                [
                    SAssignNew(ChopModeBtn, SButton)
                    .IsFocusable(false)
                    .ButtonStyle(&NormalBtnStyle)
                    .OnClicked(FOnClicked::CreateUObject(this, &UColdSteelCookingWidget::OnEnterCuttingBoardClicked))
                    .HAlign(HAlign_Center).VAlign(VAlign_Center)
                    .ContentPadding(FMargin(16.f / S, 0))
                    [
                        SAssignNew(ChopModeBtnText, STextBlock).Font(BtnFont).AutoWrapText(false)
                        .ColorAndOpacity(ColdSteelUI::TextPrimary).Text(FText::FromString(TEXT("砧板切配")))
                    ]
                ]
            ]
            + SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 8.f / S, 0)
            [
                SNew(SBox).HeightOverride(BtnH)
                [
                    SAssignNew(TossBtn, SButton)
                    .IsFocusable(false)
                    .ButtonStyle(&PrimaryBtnStyle)
                    .OnClicked(FOnClicked::CreateUObject(this, &UColdSteelCookingWidget::OnTossOrStirClicked))
                    .HAlign(HAlign_Center).VAlign(VAlign_Center)
                    .ContentPadding(FMargin(16.f / S, 0))
                    [
                        SAssignNew(TossBtnText, STextBlock).Font(BtnFont).AutoWrapText(false)
                        .ColorAndOpacity(ColdSteelUI::HUDGoldLight).Text(FText::FromString(TEXT("抖锅颠勺 [空格]")))
                    ]
                ]
            ]
            + SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 8.f / S, 0)
            [
                SNew(SBox).HeightOverride(BtnH)
                [
                    SAssignNew(PlateBtn, SButton)
                    .IsFocusable(false)
                    .ButtonStyle(&ReadyPlateBtnStyle)
                    .OnClicked(FOnClicked::CreateUObject(this, &UColdSteelCookingWidget::OnPlateClicked))
                    .HAlign(HAlign_Center).VAlign(VAlign_Center)
                    .ContentPadding(FMargin(16.f / S, 0))
                    [
                        SAssignNew(PlateBtnText, STextBlock).Font(BtnFont).AutoWrapText(false)
                        .ColorAndOpacity(ColdSteelUI::Success).Text(FText::FromString(TEXT("起锅装盘 [F]")))
                    ]
                ]
            ]
            + SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 8.f / S, 0)
            [
                SNew(SBox).HeightOverride(BtnH)
                [
                    SNew(SButton)
                    .IsFocusable(false)
                    .ButtonStyle(&NormalBtnStyle)
                    .OnClicked(FOnClicked::CreateUObject(this, &UColdSteelCookingWidget::OnOpenManualClicked))
                    .HAlign(HAlign_Center).VAlign(VAlign_Center)
                    .ContentPadding(FMargin(14.f / S, 0))
                    [
                        SNew(STextBlock).Font(BtnFont).AutoWrapText(false)
                        .ColorAndOpacity(ColdSteelUI::HUDGoldLight).Text(FText::FromString(TEXT("厨师手册")))
                    ]
                ]
            ]
            + SHorizontalBox::Slot().AutoWidth()
            [
                SNew(SBox).HeightOverride(BtnH)
                [
                    SNew(SButton)
                    .IsFocusable(false)
                    .ButtonStyle(&NormalBtnStyle)
                    .OnClicked(FOnClicked::CreateUObject(this, &UColdSteelCookingWidget::OnBackToPreviewClicked))
                    .HAlign(HAlign_Center).VAlign(VAlign_Center)
                    .ContentPadding(FMargin(14.f / S, 0))
                    [
                        SNew(STextBlock).Font(BtnFont).AutoWrapText(false)
                        .ColorAndOpacity(ColdSteelUI::TextSecondary).Text(FText::FromString(TEXT("收火返回 [Esc]")))
                    ]
                ]
            ]
        ]
        // Row B: Vertical Overhead Cutting-Board Controls (prominent Return button + concise controls!)
        + SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center)
        [
            SAssignNew(CuttingActionRow, SHorizontalBox)
            .Visibility(EVisibility::Collapsed)
            + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, 16.f / S, 0)
            [
                SNew(STextBlock).Font(SmallFont).AutoWrapText(false)
                .ColorAndOpacity(ColdSteelUI::TextSecondary)
                .Text(FText::FromString(TEXT("左键点击生鲜逐刀切配（1 击 1 刀）  ·  右键或 Esc 随时回到灶台")))
            ]
            + SHorizontalBox::Slot().AutoWidth()
            [
                SNew(SBox).HeightOverride(BtnH)
                [
                    SNew(SButton)
                    .IsFocusable(false)
                    .ButtonStyle(&PrimaryBtnStyle)
                    .OnClicked(FOnClicked::CreateUObject(this, &UColdSteelCookingWidget::OnExitCuttingBoardClicked))
                    .HAlign(HAlign_Center).VAlign(VAlign_Center)
                    .ContentPadding(FMargin(20.f / S, 0))
                    [
                        SNew(STextBlock).Font(BtnFont).AutoWrapText(false)
                        .ColorAndOpacity(ColdSteelUI::HUDGoldLight)
                        .Text(FText::FromString(TEXT("返回厨台 [Esc / 右键]")))
                    ]
                ]
            ]
        ];

    TSharedRef<SWidget> CompleteInner = SNew(SVerticalBox)
        + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 6.f / S)
        [
            SAssignNew(CompleteTitleText, STextBlock).Font(TitleFont).Justification(ETextJustify::Center)
            .AutoWrapText(false).ColorAndOpacity(ColdSteelUI::HUDGoldLight)
        ]
        + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 12.f / S)
        [
            SAssignNew(CompleteDetailText, STextBlock).Font(BodyFont).Justification(ETextJustify::Center)
            .ColorAndOpacity(ColdSteelUI::TextPrimary).AutoWrapText(true)
        ]
        + SVerticalBox::Slot().AutoHeight()
        [
            SNew(SHorizontalBox)
            + SHorizontalBox::Slot().FillWidth(1.f).Padding(0, 0, 6.f / S, 0)
            [
                SNew(SBox).HeightOverride(BtnH)
                [
                    SAssignNew(CookAgainBtn, SButton)
                    .IsFocusable(false)
                    .ButtonStyle(&PrimaryBtnStyle)
                    .OnClicked(FOnClicked::CreateUObject(this, &UColdSteelCookingWidget::OnStartClicked, false))
                    .HAlign(HAlign_Center).VAlign(VAlign_Center)
                    .ContentPadding(FMargin(12.f / S, 0))
                    [
                        SAssignNew(CookAgainBtnText, STextBlock).Font(BtnFont).AutoWrapText(false)
                        .ColorAndOpacity(ColdSteelUI::HUDGoldLight).Text(FText::FromString(TEXT("再做一份")))
                    ]
                ]
            ]
            + SHorizontalBox::Slot().FillWidth(1.f).Padding(0, 0, 6.f / S, 0)
            [
                SNew(SBox).HeightOverride(BtnH)
                [
                    SNew(SButton)
                    .IsFocusable(false)
                    .ButtonStyle(&NormalBtnStyle)
                    .OnClicked(FOnClicked::CreateUObject(this, &UColdSteelCookingWidget::OnBackToPreviewClicked))
                    .HAlign(HAlign_Center).VAlign(VAlign_Center)
                    .ContentPadding(FMargin(12.f / S, 0))
                    [
                        SNew(STextBlock).Font(BtnFont).AutoWrapText(false)
                        .ColorAndOpacity(ColdSteelUI::TextPrimary).Text(FText::FromString(TEXT("更换菜谱")))
                    ]
                ]
            ]
            + SHorizontalBox::Slot().AutoWidth()
            [
                SNew(SBox).HeightOverride(BtnH)
                [
                    SNew(SButton)
                    .IsFocusable(false)
                    .ButtonStyle(&NormalBtnStyle)
                    .OnClicked(FOnClicked::CreateUObject(this, &UColdSteelCookingWidget::OnCloseClicked))
                    .HAlign(HAlign_Center).VAlign(VAlign_Center)
                    .ContentPadding(FMargin(14.f / S, 0))
                    [
                        SNew(STextBlock).Font(BtnFont).AutoWrapText(false)
                        .ColorAndOpacity(ColdSteelUI::TextSecondary).Text(FText::FromString(TEXT("离开厨台")))
                    ]
                ]
            ]
        ];

    TSharedRef<SOverlay> RootOverlay = SNew(SOverlay)

    // 1. BLACKSMITH/WOODWORKING-STYLE BACKPACK-PAIRED PREVIEW DRAWER
    //    Docked flush to the LEFT edge of the Inventory Drawer (padding right = PairedWidth + NavigationDrawerInset).
    //    ClipToBounds on OuterBox makes InnerBox emerge smoothly Right->Left FROM BEHIND the Backpack on open,
    //    while OuterBox rides Left->Right in rigid-body tandem with the Backpack on Start/Close!
    + SOverlay::Slot().HAlign(HAlign_Right).VAlign(VAlign_Fill)
    [
        SAssignNew(PreviewDrawerHost, SBorder)
        .Visibility(EVisibility::SelfHitTestInvisible)
        .BorderImage(FCoreStyle::Get().GetBrush(TEXT("NoBrush")))
        .Padding(FMargin(12.f / S, 12.f / S, (DrawerWidthPx + ColdSteelUI::NavigationDrawerInset) / S, 12.f / S))
        [
            SAssignNew(PreviewDrawerOuterBox, SBox)
            .Visibility(EVisibility::Collapsed)
            .WidthOverride(DrawerWidthPx / S)
            .Clipping(EWidgetClipping::ClipToBounds)
            [
                SAssignNew(PreviewDrawerInnerBox, SBox)
                [
                    MakeGlassCard(PreviewDrawerInner, FMargin(0.f))
                ]
            ]
        ]
    ]

    // 2. ACTIVE 3D TABLETOP MODE: Minimal corner frosted cards + cursor-following hover tooltip
    + SOverlay::Slot().HAlign(HAlign_Fill).VAlign(VAlign_Fill)
    [
        SAssignNew(TabletopHudRoot, SOverlay)
        .Visibility(EVisibility::Collapsed)

        // Transparent empty-space hit catcher behind corner cards so 3D clicks always route to NativeOnMouse*
        + SOverlay::Slot().HAlign(HAlign_Fill).VAlign(VAlign_Fill)
        [
            SNew(SBorder)
            .Visibility(EVisibility::Visible)
            .BorderImage(FCoreStyle::Get().GetBrush(TEXT("NoBrush")))
        ]

        // Top-Left: Cold-Steel Live Step Checklist Card
        + SOverlay::Slot().HAlign(HAlign_Left).VAlign(VAlign_Top).Padding(16.f / S, 16.f / S, 0, 0)
        [
            SAssignNew(StepCardBox, SBox).WidthOverride(314.f / S)
            [
                MakeGlassCard(StepCardInner, FMargin(14.f / S, 12.f / S), true)
            ]
        ]

        // Top-Right: Cold-Steel Stove Telemetry / Cutting-Board Cut-Count Card
        + SOverlay::Slot().HAlign(HAlign_Right).VAlign(VAlign_Top).Padding(0, 16.f / S, 16.f / S, 0)
        [
            SAssignNew(TempCardBox, SBox).WidthOverride(340.f / S)
            [
                MakeGlassCard(TempCardInner, FMargin(14.f / S, 12.f / S), true)
            ]
        ]

        // Bottom Center: Cold-Steel Live Guidance Banner + Direct Action Bar (main HUD is hidden during minigame!)
        + SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Bottom).Padding(0, 0, 0, 20.f / S)
        [
            SAssignNew(BottomBarBox, SBox).MinDesiredWidth(580.f / S)
            [
                MakeGlassCard(BottomInner, FMargin(14.f / S, 10.f / S), true)
            ]
        ]

        // Cursor-Following Golden Hover Tooltip
        + SOverlay::Slot().HAlign(HAlign_Left).VAlign(VAlign_Top)
        [
            SAssignNew(HoverPopupBox, SBorder)
            .Visibility(EVisibility::Collapsed)
            .BorderImage(&HoverCardBrush)
            .Padding(FMargin(12.f / S, 9.f / S))
            [
                SNew(SBox).MaxDesiredWidth(340.f / S)
                [
                    SNew(SVerticalBox)
                    + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 4.f / S)
                    [
                        SAssignNew(HoverTitleText, STextBlock).Font(BtnFont).AutoWrapText(false)
                        .ColorAndOpacity(ColdSteelUI::HUDGoldLight)
                    ]
                    + SVerticalBox::Slot().AutoHeight()
                    [
                        SAssignNew(HoverHintText, STextBlock).Font(SmallFont).AutoWrapText(true)
                        .ColorAndOpacity(ColdSteelUI::TextPrimary)
                    ]
                ]
            ]
        ]
    ]

    // 3. COMPLETION CARD (bottom centered cleanly while admiring steaming plated dish)
    + SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Bottom).Padding(0, 0, 0, 24.f / S)
    [
        SAssignNew(CompleteCardRoot, SBox)
        .Visibility(EVisibility::Collapsed)
        .WidthOverride(560.f / S)
        [
            MakeGlassCard(CompleteInner, FMargin(18.f / S, 14.f / S), true)
        ]
    ]

    // 4. CHEF APPRENTICESHIP LIVE COACHING BANNER (ColdSteelTutorialBanner visual language, HitTestInvisible)
    + SOverlay::Slot().HAlign(HAlign_Fill).VAlign(VAlign_Top)
    [
        SAssignNew(ChefCoachPosBox, SBox)
        .Visibility(EVisibility::Collapsed)
        .HAlign(HAlign_Center)
        .Padding(FMargin(340.f / S, 16.f / S, 364.f / S, 0.f))
        [
            SAssignNew(ChefCoachWidthBox, SBox)
            .MinDesiredWidth(340.f / S)
            .MaxDesiredWidth(580.f / S)
            [
                SAssignNew(ChefCoachCard, SBorder)
                .Visibility(EVisibility::HitTestInvisible)
                .BorderImage(&ChefCoachCardBrush)
                .Padding(FMargin(0.f))
                [
                    SNew(SVerticalBox)
                    + SVerticalBox::Slot().AutoHeight()
                    [
                        SAssignNew(ChefCoachAccent, SBorder)
                        .BorderImage(&ChefCoachAccentBrush)
                        .Padding(FMargin(0.f))
                        [
                            SNew(SBox).HeightOverride(2.5f / S)
                        ]
                    ]
                    + SVerticalBox::Slot().AutoHeight().Padding(FMargin(18.f / S, 9.f / S, 18.f / S, 9.f / S))
                    [
                        SNew(SVerticalBox)
                        + SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center)
                        [
                            SAssignNew(ChefCoachBadgeText, STextBlock)
                            .Font(SmallFont)
                            .ColorAndOpacity(ColdSteelUI::HUDGoldLight)
                            .Justification(ETextJustify::Center)
                            .ShadowOffset(FVector2D(0.f, 1.f / S))
                            .ShadowColorAndOpacity(FLinearColor(0.f, 0.f, 0.f, 0.85f))
                        ]
                        + SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).Padding(FMargin(0.f, 3.f / S, 0.f, 0.f))
                        [
                            SAssignNew(ChefCoachHeadlineText, STextBlock)
                            .Font(TitleFont)
                            .ColorAndOpacity(ColdSteelUI::TextPrimary)
                            .Justification(ETextJustify::Center)
                            .AutoWrapText(true)
                            .ShadowOffset(FVector2D(0.f, 1.5f / S))
                            .ShadowColorAndOpacity(FLinearColor(0.f, 0.f, 0.f, 0.90f))
                        ]
                        + SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).Padding(FMargin(0.f, 3.f / S, 0.f, 0.f))
                        [
                            SAssignNew(ChefCoachSublineText, STextBlock)
                            .Font(SmallFont)
                            .ColorAndOpacity(ColdSteelUI::TextSecondary)
                            .Justification(ETextJustify::Center)
                            .AutoWrapText(true)
                            .ShadowOffset(FVector2D(0.f, 1.f / S))
                            .ShadowColorAndOpacity(FLinearColor(0.f, 0.f, 0.f, 0.80f))
                        ]
                        + SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).Padding(FMargin(0.f, 5.f / S, 0.f, 0.f))
                        [
                            SAssignNew(ChefCoachKeysText, STextBlock)
                            .Font(BtnFont)
                            .ColorAndOpacity(ColdSteelUI::HUDGoldLight)
                            .Justification(ETextJustify::Center)
                            .AutoWrapText(true)
                            .ShadowOffset(FVector2D(0.f, 1.f / S))
                            .ShadowColorAndOpacity(FLinearColor(0.f, 0.f, 0.f, 0.85f))
                        ]
                    ]
                ]
            ]
        ]
    ];

    LastChefCoachTone = -1;
    bLastChefCoachPreviewLayout = false;

    // Configure() runs before AddToViewport() creates the Slate tree: start tucked off-screen behind Backpack
    // and populate texts/icons immediately so there is zero 1-frame flash!
    if (PreviewDrawerInnerBox.IsValid())
    {
        PreviewDrawerInnerBox->SetRenderTransform(FSlateRenderTransform(FVector2f((DrawerWidthPx + 24.f) / S, 0.f)));
    }
    if (Cooking && !bClosed)
    {
        RebuildRecipeList();
        RebuildIngredientRows();
        RebuildStepChecklist();
        RebuildCuttingRows();
        RefreshUI();
    }
    return RootOverlay;
}

void UColdSteelCookingWidget::UpdateDrawerAnimation(const FGeometry& MyGeometry, float DeltaTime)
{
    if (!PreviewDrawerOuterBox.IsValid() || !PreviewDrawerInnerBox.IsValid()) return;
    const float S = FMath::Max(0.5f, UiScale);
    const float RightInset = ColdSteelUI::NavigationDrawerInset;

    // Exact Blacksmith/Woodworking 50/50 paired drawer width formula (matches ColdSteelInventoryTheme.cpp!)
    const float ViewPx = float(MyGeometry.GetLocalSize().X) * S;
    if (ViewPx > 300.f)
    {
        const float PairedW = FMath::Max(1.f, FMath::Min((ViewPx - RightInset - 12.f) * 0.5f, FMath::Clamp(ViewPx * 0.48f, 720.f, 1040.f)));
        if (!FMath::IsNearlyEqual(PairedW, DrawerWidthPx, 1.f))
        {
            DrawerWidthPx = PairedW;
            PreviewDrawerOuterBox->SetWidthOverride(DrawerWidthPx / S);
            if (PreviewDrawerHost.IsValid())
            {
                PreviewDrawerHost->SetPadding(FMargin(12.f / S, 12.f / S, (DrawerWidthPx + RightInset) / S, 12.f / S));
            }
        }
    }

    const ECookingPhase Ph = Cooking ? Cooking->CurrentPhase() : ECookingPhase::Idle;
    const bool bPreviewPhase = (Ph == ECookingPhase::Preview || Ph == ECookingPhase::Idle);
    const float BagProg = GetBagDrawerProgress();
    const bool bRidingOut = bClosingDrawer || bStartingTabletop;

    if (bRidingOut)
    {
        // Rigid-body tandem Left->Right slide-out together with the Backpack (exact WoodworkingPanel.inl math!)
        const float BagEase = ColdSteelUI::EaseSmooth(BagProg);
        const float OuterSlideX = (1.f - BagEase) * (2.f * DrawerWidthPx + RightInset + 24.f) / S;
        PreviewDrawerOuterBox->SetRenderTransform(FSlateRenderTransform(FVector2f(OuterSlideX, 0.f)));
        PreviewDrawerInnerBox->SetRenderTransform(FSlateRenderTransform(FVector2f::ZeroVector));
        const EVisibility Vis = (BagProg > KINDA_SMALL_NUMBER) ? EVisibility::HitTestInvisible : EVisibility::Collapsed;
        if (PreviewDrawerOuterBox->GetVisibility() != Vis) PreviewDrawerOuterBox->SetVisibility(Vis);

        if (BagProg <= KINDA_SMALL_NUMBER)
        {
            DrawerMotion = 0.f;
            if (bClosingDrawer)
            {
                FinishCloseImmediately();
            }
            else if (bStartingTabletop)
            {
                bStartingTabletop = false;
                if (auto* PC = Cast<AFPSGAMEPlayerController>(GetOwningPlayer()))
                {
                    if (auto* HUD = PC->GetColdSteelHUD()) HUD->SetCookingManagement(false);
                }
                if (Cooking && Cooking->StartCooking(bPendingPractice))
                {
                    LastAppliedHeat = -1;
                    RebuildStepChecklist();
                }
                RefreshUI();
            }
        }
        return;
    }

    // Open / Emerge Phase: wait until Backpack settles, then glide Right->Left from behind Backpack's left edge!
    const float Target = (bPreviewPhase && BagProg >= 1.f - KINDA_SMALL_NUMBER) ? 1.f : 0.f;
    DrawerMotion = FMath::FInterpConstantTo(DrawerMotion, Target, FMath::Min(DeltaTime, 0.1f), 4.0f);

    const float Eased = ColdSteelUI::EaseSmooth(DrawerMotion);
    const float InnerSlideX = (1.f - Eased) * (DrawerWidthPx + 24.f) / S;
    PreviewDrawerOuterBox->SetRenderTransform(FSlateRenderTransform(FVector2f::ZeroVector));
    PreviewDrawerInnerBox->SetRenderTransform(FSlateRenderTransform(FVector2f(InnerSlideX, 0.f)));

    const EVisibility Vis = (DrawerMotion <= KINDA_SMALL_NUMBER)
        ? EVisibility::Collapsed
        : (bPreviewPhase ? EVisibility::SelfHitTestInvisible : EVisibility::HitTestInvisible);
    if (PreviewDrawerOuterBox->GetVisibility() != Vis)
    {
        PreviewDrawerOuterBox->SetVisibility(Vis);
    }
}

void UColdSteelCookingWidget::RebuildRecipeList()
{
    if (!RecipeListBox || !Cooking) return;
    bRecipeListDirty = false;
    RecipeListBox->ClearChildren();

    const float S = FMath::Max(0.5f, UiScale);
    const FSlateFontInfo RowFont = ColdSteelWorkbenchTheme::WorkbenchFont(14.f, S, false, true);
    const FSlateFontInfo SubFont = ColdSteelWorkbenchTheme::WorkbenchFont(12.f, S, false, false);

    for (int32 I = 0; I < 3; ++I)
    {
        if (FilterBtns[I]) FilterBtns[I]->SetButtonStyle(I == MethodFilter ? &SelectedBtnStyle : &NormalBtnStyle);
        if (FilterBtnTexts[I]) FilterBtnTexts[I]->SetColorAndOpacity(I == MethodFilter ? ColdSteelUI::HUDGoldLight : ColdSteelUI::TextPrimary);
    }

    const bool bUseWarehouse = Cooking->CanUseWarehouseSupply(Workbench.Get());
    for (const FCookingRecipe& R : Cooking->Recipes())
    {
        if (MethodFilter == 1 && R.Method != ECookingMethod::StirFry) continue;
        if (MethodFilter == 2 && R.Method != ECookingMethod::SimmerStew) continue;

        const bool bSel = (R.Id == Cooking->SelectedRecipeId());
        const bool bUnlocked = Cooking->IsRecipeUnlocked(Model, R.Id);
        FString ReadyReason;
        const bool bCan = bUnlocked && Cooking->CanCook(Model, R.Id, ReadyReason, bUseWarehouse);
        const FString Tag = !bUnlocked
            ? FString::Printf(TEXT("未解锁 · Lv.%d"), R.RequiredChefLevel)
            : (bCan ? TEXT("食材齐备") : TEXT("缺料/调料"));
        const FSlateBrush* DishIcon = LoadItemIconBrush(R.Output);

        TSharedRef<SHorizontalBox> Row = SNew(SHorizontalBox);
        if (DishIcon)
        {
            Row->AddSlot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, 8.f / S, 0)
            [
                SNew(SBox).WidthOverride(56.f / S).HeightOverride(34.f / S)
                [
                    SNew(SScaleBox).Stretch(EStretch::ScaleToFit)
                    [
                        SNew(SImage).Image(DishIcon)
                    ]
                ]
            ];
        }
        Row->AddSlot().FillWidth(1.f).VAlign(VAlign_Center)
        [
            SNew(STextBlock).Font(RowFont).AutoWrapText(false)
            .ColorAndOpacity(bSel ? ColdSteelUI::HUDGoldLight : ColdSteelUI::TextPrimary)
            .Text(FText::FromString(FString::Printf(TEXT("【%s】%s"), *R.MethodLabel, *R.Name)))
        ];
        Row->AddSlot().AutoWidth().VAlign(VAlign_Center).Padding(8.f / S, 0, 0, 0)
        [
            SNew(STextBlock).Font(SubFont).AutoWrapText(false)
            .ColorAndOpacity(bCan ? ColdSteelUI::Success : ColdSteelUI::Warning)
            .Text(FText::FromString(Tag))
        ];

        RecipeListBox->AddSlot().AutoHeight().Padding(0, 0, 0, 4.f / S)
        [
            SNew(SBox).MinDesiredHeight(44.f / S)
            [
                SNew(SButton)
                .IsFocusable(false)
                .ButtonStyle(bSel ? &SelectedBtnStyle : &NormalBtnStyle)
                .OnClicked(FOnClicked::CreateUObject(this, &UColdSteelCookingWidget::OnSelectRecipe, R.Id))
                .ContentPadding(FMargin(8.f / S, 4.f / S))
                [Row]
            ]
        ];
    }
}

void UColdSteelCookingWidget::RebuildIngredientRows()
{
    if (!IngredientsBox || !Cooking) return;
    const FCookingRecipe* R = Cooking->CurrentRecipe();
    if (!R) return;

    IngredientsBox->ClearChildren();
    LastIngredientsRecipeId = R->Id;

    const float S = FMath::Max(0.5f, UiScale);
    const FSlateFontInfo NameFont  = ColdSteelWorkbenchTheme::WorkbenchFont(14.f, S, false, false);
    const FSlateFontInfo CountFont = ColdSteelWorkbenchTheme::WorkbenchFont(14.f, S, true, true);
    const FSlateFontInfo StateFont = ColdSteelWorkbenchTheme::WorkbenchFont(12.f, S, false, true);
    const FSlateFontInfo TagFont   = ColdSteelWorkbenchTheme::WorkbenchFont(11.f, S, false, false);

    const bool bUseWarehouse = Cooking->CanUseWarehouseSupply(Workbench.Get());
    if (IngredientsHeaderText)
    {
        IngredientsHeaderText->SetText(FText::FromString(bUseWarehouse
            ? TEXT("所需新鲜食材与调料（城镇全局调用 · 背包 + 仓库）")
            : TEXT("所需新鲜食材与调料（城外 · 仅检测背包）")));
    }

    for (const auto& In : R->Inputs)
    {
        const int64 Have = Cooking->FreshInputCount(Model, In, bUseWarehouse);
        const int64 WhHave = bUseWarehouse ? Cooking->FreshWarehouseInputCount(Model, In) : 0;
        const bool bEnough = (Have >= In.Count);
        const FString IconDef = Cooking->ResolveVisualItemForInput(Model, In, bUseWarehouse);
        const FSlateBrush* Icon = LoadItemIconBrush(IconDef);
        const FString Label = Cooking->InputDisplayName(Model, In);

        TSharedRef<SHorizontalBox> Row = SNew(SHorizontalBox);
        if (Icon)
        {
            Row->AddSlot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, 8.f / S, 0)
            [
                SNew(SBox).WidthOverride(34.f / S).HeightOverride(24.f / S)
                [
                    SNew(SScaleBox).Stretch(EStretch::ScaleToFit)
                    [
                        SNew(SImage).Image(Icon)
                    ]
                ]
            ];
        }
        Row->AddSlot().FillWidth(1.f).VAlign(VAlign_Center)
        [
            SNew(SHorizontalBox)
            + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
            [
                SNew(STextBlock).Font(NameFont).AutoWrapText(false)
                .ColorAndOpacity(ColdSteelUI::TextPrimary)
                .Text(FText::FromString(Label))
            ]
            + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(6.f / S, 0, 0, 0)
            [
                SNew(STextBlock).Font(TagFont).AutoWrapText(false)
                .Visibility(WhHave > 0 ? EVisibility::Visible : EVisibility::Collapsed)
                .ColorAndOpacity(ColdSteelUI::HUDGold)
                .Text(FText::FromString(FString::Printf(TEXT("含仓 %lld"), WhHave)))
            ]
        ];
        Row->AddSlot().AutoWidth().VAlign(VAlign_Center).Padding(10.f / S, 0, 0, 0)
        [
            SNew(SBox).WidthOverride(78.f / S)
            [
                SNew(STextBlock).Font(CountFont).AutoWrapText(false).Justification(ETextJustify::Right)
                .ColorAndOpacity(bEnough ? ColdSteelUI::TextPrimary : ColdSteelUI::Danger)
                .Text(FText::FromString(FString::Printf(TEXT("%lld / %lld"), Have, In.Count)))
            ]
        ];
        Row->AddSlot().AutoWidth().VAlign(VAlign_Center).Padding(10.f / S, 0, 0, 0)
        [
            SNew(SBox).WidthOverride(42.f / S)
            [
                SNew(STextBlock).Font(StateFont).AutoWrapText(false).Justification(ETextJustify::Right)
                .ColorAndOpacity(bEnough ? ColdSteelUI::Success : ColdSteelUI::Danger)
                .Text(FText::FromString(bEnough ? TEXT("充足") : TEXT("不足")))
            ]
        ];

        IngredientsBox->AddSlot().AutoHeight().Padding(0, 3.f / S)[Row];
    }
}

void UColdSteelCookingWidget::RebuildStepChecklist()
{
    if (!StepListBox || !Cooking) return;
    StepListBox->ClearChildren();
    StepRowBorders.Reset();
    StepRowRails.Reset();
    StepRowTexts.Reset();

    const FCookingRecipe* R = Cooking->CurrentRecipe();
    if (!R) return;
    LastStepRecipeId = R->Id;

    const float S = FMath::Max(0.5f, UiScale);
    const FSlateFontInfo StepFont = GunsmithUI::TextFont(12.f / S, false);

    for (int32 I = 0; I < R->Steps.Num(); ++I)
    {
        TSharedPtr<SBorder> RowBox;
        TSharedPtr<SBorder> Rail;
        TSharedPtr<STextBlock> Line;
        StepListBox->AddSlot().AutoHeight().Padding(0, 2.f / S)
        [
            SAssignNew(RowBox, SBorder)
            .BorderImage(FCoreStyle::Get().GetBrush(TEXT("NoBrush")))
            .Padding(FMargin(6.f / S, 3.f / S))
            [
                SNew(SHorizontalBox)
                + SHorizontalBox::Slot().AutoWidth().Padding(0, 1.f / S, 6.f / S, 1.f / S)
                [
                    SNew(SBox).WidthOverride(2.f / S)
                    [
                        SAssignNew(Rail, SBorder)
                        .BorderImage(&DividerGoldBrush)
                        .Visibility(EVisibility::Hidden)
                    ]
                ]
                + SHorizontalBox::Slot().FillWidth(1.f).VAlign(VAlign_Center)
                [
                    SAssignNew(Line, STextBlock).Font(StepFont).AutoWrapText(true)
                ]
            ]
        ];
        StepRowBorders.Add(RowBox);
        StepRowRails.Add(Rail);
        StepRowTexts.Add(Line);
    }
    UpdateStepChecklistInPlace();
}

void UColdSteelCookingWidget::UpdateStepChecklistInPlace()
{
    if (!Cooking) return;
    const FCookingRecipe* R = Cooking->CurrentRecipe();
    if (!R) return;
    if (LastStepRecipeId != R->Id || StepRowTexts.Num() != R->Steps.Num())
    {
        RebuildStepChecklist();
        return;
    }

    const float S = FMath::Max(0.5f, UiScale);
    const FSlateFontInfo ActiveFont = ColdSteelWorkbenchTheme::WorkbenchFont(14.f, S, false, true);
    const FSlateFontInfo NormalFont = ColdSteelWorkbenchTheme::WorkbenchFont(12.f, S, false, false);
    const int32 CurStep = Cooking->CurrentStepIndex();
    for (int32 I = 0; I < R->Steps.Num(); ++I)
    {
        auto& Line = StepRowTexts[I];
        if (!Line) continue;
        const bool bDone = Cooking->IsStepDone(I);
        const bool bCur = (I == CurStep && !bDone);
        const FLinearColor Col = bDone
            ? ColdSteelUI::Success
            : (bCur ? ColdSteelUI::HUDGoldLight : ColdSteelUI::TextSecondary);
        const TCHAR* Mark = bDone ? TEXT("✓ ") : (bCur ? TEXT("◆ ") : TEXT("· "));
        FString StepLabel = R->Steps[I].Label;
        if (R->Steps[I].Action == TEXT("chop"))
        {
            for (int32 InIdx = 0; InIdx < R->Inputs.Num(); ++InIdx)
            {
                if (R->Inputs[InIdx].Item == R->Steps[I].Item)
                {
                    StepLabel += FString::Printf(TEXT("（%d/%d 刀）"), Cooking->InputCutCount(InIdx), Cooking->InputTargetCuts(InIdx));
                    break;
                }
            }
        }
        else if (R->Steps[I].Action == TEXT("simmer") && Cooking->IsSimmerTimerActive())
        {
            StepLabel += FString::Printf(TEXT("（%.1f / %.0f 秒）"), Cooking->CurrentSimmerElapsedSeconds(), R->CookSeconds);
        }
        const FString Text = FString(Mark) + StepLabel;
        if (Line->GetText().ToString() != Text) Line->SetText(FText::FromString(Text));
        Line->SetFont(bCur ? ActiveFont : NormalFont);
        Line->SetColorAndOpacity(Col);
        if (StepRowBorders.IsValidIndex(I) && StepRowBorders[I])
        {
            StepRowBorders[I]->SetBorderImage(bCur ? &StepActiveBrush : FCoreStyle::Get().GetBrush(TEXT("NoBrush")));
        }
        if (StepRowRails.IsValidIndex(I) && StepRowRails[I])
        {
            StepRowRails[I]->SetVisibility(bCur ? EVisibility::HitTestInvisible : EVisibility::Hidden);
        }
    }
}

void UColdSteelCookingWidget::RebuildCuttingRows()
{
    if (!CuttingListBox || !Cooking) return;
    CuttingListBox->ClearChildren();
    CuttingRowInputIndices.Reset();
    CuttingRowNameTexts.Reset();
    CuttingRowCountTexts.Reset();
    CuttingRowStateTexts.Reset();

    const FCookingRecipe* R = Cooking->CurrentRecipe();
    if (!R) return;
    LastCuttingRecipeId = R->Id;

    const float S = FMath::Max(0.5f, UiScale);
    const FSlateFontInfo NameFont  = ColdSteelWorkbenchTheme::WorkbenchFont(14.f, S, false, true);
    const FSlateFontInfo CountFont = ColdSteelWorkbenchTheme::WorkbenchFont(14.f, S, true, true);
    const FSlateFontInfo StateFont = ColdSteelWorkbenchTheme::WorkbenchFont(12.f, S, false, true);

    for (int32 I = 0; I < R->Inputs.Num(); ++I)
    {
        if (!Cooking->IsInputChoppable(I)) continue;
        TSharedPtr<STextBlock> NameTxt, CountTxt, StateTxt;
        CuttingListBox->AddSlot().AutoHeight().Padding(0, 3.f / S)
        [
            SNew(SBorder)
            .BorderImage(&ChipBrush)
            .Padding(FMargin(10.f / S, 7.f / S))
            [
                SNew(SHorizontalBox)
                + SHorizontalBox::Slot().FillWidth(1.f).VAlign(VAlign_Center)
                [
                    SAssignNew(NameTxt, STextBlock).Font(NameFont).AutoWrapText(false)
                    .ColorAndOpacity(ColdSteelUI::TextPrimary)
                    .Text(FText::FromString(Cooking->InputDisplayName(Model, R->Inputs[I])))
                ]
                + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(8.f / S, 0)
                [
                    SAssignNew(CountTxt, STextBlock).Font(CountFont).AutoWrapText(false)
                    .ColorAndOpacity(ColdSteelUI::HUDGoldLight)
                ]
                + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(4.f / S, 0, 0, 0)
                [
                    SNew(SBox).WidthOverride(48.f / S)
                    [
                        SAssignNew(StateTxt, STextBlock).Font(StateFont).AutoWrapText(false)
                        .Justification(ETextJustify::Right)
                    ]
                ]
            ]
        ];
        CuttingRowInputIndices.Add(I);
        CuttingRowNameTexts.Add(NameTxt);
        CuttingRowCountTexts.Add(CountTxt);
        CuttingRowStateTexts.Add(StateTxt);
    }
    UpdateCuttingRowsInPlace();
}

void UColdSteelCookingWidget::UpdateCuttingRowsInPlace()
{
    if (!Cooking) return;
    const FCookingRecipe* R = Cooking->CurrentRecipe();
    if (!R) return;
    if (LastCuttingRecipeId != R->Id)
    {
        RebuildCuttingRows();
        return;
    }

    for (int32 Row = 0; Row < CuttingRowInputIndices.Num(); ++Row)
    {
        const int32 Idx = CuttingRowInputIndices[Row];
        const int32 Cuts = Cooking->InputCutCount(Idx);
        const int32 Req = FMath::Max(1, Cooking->InputTargetCuts(Idx));
        const bool bOver = (Cuts > Req);
        const bool bDone = (Cuts >= Req);
        const FLinearColor Col = bOver ? ColdSteelUI::Danger : (bDone ? ColdSteelUI::Success : (Cuts > 0 ? ColdSteelUI::HUDGoldLight : ColdSteelUI::TextSecondary));
        if (CuttingRowCountTexts.IsValidIndex(Row) && CuttingRowCountTexts[Row])
        {
            CuttingRowCountTexts[Row]->SetText(FText::FromString(FString::Printf(TEXT("%d / %d 刀"), Cuts, Req)));
            CuttingRowCountTexts[Row]->SetColorAndOpacity(Col);
        }
        if (CuttingRowStateTexts.IsValidIndex(Row) && CuttingRowStateTexts[Row])
        {
            CuttingRowStateTexts[Row]->SetText(FText::FromString(bOver ? TEXT("过切!") : (bDone ? TEXT("达标 ✓") : TEXT("待切"))));
            CuttingRowStateTexts[Row]->SetColorAndOpacity(Col);
        }
    }
}

void UColdSteelCookingWidget::RefreshUI()
{
    if (!Cooking) return;
    const ECookingPhase Ph = Cooking->CurrentPhase();
    const FCookingRecipe* R = Cooking->CurrentRecipe();

    const bool bPreview = (Ph == ECookingPhase::Preview || Ph == ECookingPhase::Idle);
    const bool bTabletop = (Ph == ECookingPhase::ActiveTabletop || Ph == ECookingPhase::PlatingAnim || Ph == ECookingPhase::PendingNetwork);
    const bool bComplete = (Ph == ECookingPhase::Complete);

    // Note: PreviewDrawerBox visibility is driven smoothly by UpdateDrawerAnimation!
    if (TabletopHudRoot) TabletopHudRoot->SetVisibility(bTabletop ? EVisibility::SelfHitTestInvisible : EVisibility::Collapsed);
    if (CompleteCardRoot) CompleteCardRoot->SetVisibility(bComplete ? EVisibility::Visible : EVisibility::Collapsed);

    if (ChefHeaderText)
    {
        const int32 Lv = Cooking->ChefLevelFor(Model);
        const int32 CurXp = Cooking->ChefLevelProgressXp(Model);
        const int32 NextXp = Cooking->ChefNextLevelXp(Model);
        ChefHeaderText->SetText(FText::FromString(FString::Printf(TEXT("生活技能 · 厨艺 Lv.%d（%d / %d XP）"), Lv, CurXp, NextXp)));
    }

    if (bPreview && R)
    {
        if (bRecipeListDirty) RebuildRecipeList();
        if (LastIngredientsRecipeId != R->Id) RebuildIngredientRows();

        if (DishHeroIcon)
        {
            if (const FSlateBrush* Hero = LoadItemIconBrush(R->Output))
            {
                DishHeroIcon->SetImage(Hero);
            }
        }
        if (DishTitleText) DishTitleText->SetText(FText::FromString(R->Name));
        if (DishMethodBadgeBorder)
        {
            DishMethodBadgeBorder->SetBorderImage(R->Method == ECookingMethod::StirFry ? &BadgeStirBrush : &BadgeStewBrush);
        }
        if (DishMethodBadge)
        {
            DishMethodBadge->SetText(FText::FromString(R->Method == ECookingMethod::StirFry
                ? TEXT("爆炒 · 炒锅颠勺")
                : FString::Printf(TEXT("%s · 砂锅计时控火"), *R->MethodLabel)));
            DishMethodBadge->SetColorAndOpacity(R->Method == ECookingMethod::StirFry ? ColdSteelUI::HUDGoldLight : ColdSteelUI::TextPrimary);
        }
        if (DishDescText) DishDescText->SetText(FText::FromString(R->Description));

        if (BuffsText)
        {
            if (R->Buffs.IsEmpty())
            {
                BuffsText->SetText(FText::GetEmpty());
            }
            else
            {
                const int32 HeaderDurSec = FMath::Max(1, FMath::RoundToInt(R->Buffs[0].DurationSeconds));
                FString BLines = FString::Printf(TEXT("出锅增益（%d秒独立共存 · 精制×1.15 / 珍馐×1.30）：\n"), HeaderDurSec);
                for (const auto& B : R->Buffs)
                {
                    const int32 ItemDurSec = FMath::Max(1, FMath::RoundToInt(B.DurationSeconds));
                    const FString EffectStr = UColdSteelCookingSystem::FormatBuffEffectText(B.StatKey, B.Magnitude);
                    BLines += (ItemDurSec != HeaderDurSec)
                        ? FString::Printf(TEXT("  · %s（%d秒）\n"), *EffectStr, ItemDurSec)
                        : FString::Printf(TEXT("  · %s\n"), *EffectStr);
                }
                BuffsText->SetText(FText::FromString(BLines.TrimEnd()));
            }
        }

        const bool bUnlocked = Cooking->IsRecipeUnlocked(Model, R->Id);
        const bool bUseWarehouse = Cooking->CanUseWarehouseSupply(Workbench.Get());
        FString Reason;
        const bool bCan = bUnlocked && Cooking->CanCook(Model, R->Id, Reason, bUseWarehouse);
        if (PreviewStatusText)
        {
            const FString Msg = !bUnlocked
                ? FString::Printf(TEXT("需厨艺 Lv.%d · 消耗 %d 灵魂解锁"), R->RequiredChefLevel, R->UnlockCostSouls)
                : (!bCan ? Reason : (bUseWarehouse
                    ? TEXT("城镇全局备料齐备（背包+主仓库），点击「开灶制作」上灶，或「试火练习」免消耗演练手感。")
                    : TEXT("背包新鲜食材与调料齐备（城外仅用背包），点击「开灶制作」上灶，或「试火练习」免消耗演练手感。")));
            PreviewStatusText->SetText(FText::FromString(Msg));
            PreviewStatusText->SetColorAndOpacity(bCan ? ColdSteelUI::TextSecondary : ColdSteelUI::Warning);
        }
        if (StartCookBtnText)
        {
            StartCookBtnText->SetText(FText::FromString(!bUnlocked
                ? FString::Printf(TEXT("解锁菜谱（%d 灵魂）"), R->UnlockCostSouls)
                : TEXT("开灶制作")));
        }
        if (StartCookBtn) StartCookBtn->SetEnabled(!bUnlocked || bCan);
        if (PracticeBtn) PracticeBtn->SetEnabled(true);
    }

    if (bTabletop && R)
    {
        const bool bCutting = Cooking->IsInCuttingBoardMode();
        if (WorldView) WorldView->SetCuttingBoardView(bCutting);

        if (LiveHeaderText)
        {
            LiveHeaderText->SetText(FText::FromString(FString::Printf(TEXT("%s%s"),
                *R->Name, Cooking->IsPracticeMode() ? TEXT(" · 练习") : TEXT(""))));
        }
        if (LiveMethodPillBorder)
        {
            LiveMethodPillBorder->SetBorderImage(R->Method == ECookingMethod::StirFry ? &BadgeStirBrush : &BadgeStewBrush);
        }
        if (LiveMethodPillText)
        {
            LiveMethodPillText->SetText(FText::FromString(bCutting ? TEXT("砧板备菜") : R->MethodLabel));
            LiveMethodPillText->SetColorAndOpacity(R->Method == ECookingMethod::StirFry ? ColdSteelUI::HUDGoldLight : ColdSteelUI::TextPrimary);
        }
        UpdateStepChecklistInPlace();

        if (StoveTelemetryBox) StoveTelemetryBox->SetVisibility(bCutting ? EVisibility::Collapsed : EVisibility::Visible);
        if (CuttingTelemetryBox) CuttingTelemetryBox->SetVisibility(bCutting ? EVisibility::Visible : EVisibility::Collapsed);
        if (MainActionRow) MainActionRow->SetVisibility(bCutting ? EVisibility::Collapsed : EVisibility::Visible);
        if (CuttingActionRow) CuttingActionRow->SetVisibility(bCutting ? EVisibility::Visible : EVisibility::Collapsed);

        const int32 CurHeat = FMath::Clamp(Cooking->CurrentHeatLevel(), 0, 3);
        const float TempC = Cooking->CurrentPanTempC();
        const float Sc = Cooking->CurrentScorchRatio();
        const int32 Pen = Cooking->CurrentMistakePenalty();

        if (bCutting)
        {
            const bool bAllCut = Cooking->AreAllChoppableInputsChopped();
            if (RightCardTitleText) RightCardTitleText->SetText(FText::FromString(TEXT("砧板切配 · 刀数判定")));
            if (RightCardBadgeBorder) RightCardBadgeBorder->SetBorderImage(bAllCut ? &BadgeSuccessBrush : &BadgeStirBrush);
            if (RightCardBadgeText)
            {
                RightCardBadgeText->SetText(FText::FromString(bAllCut ? TEXT("备菜达标") : TEXT("逐刀切配")));
                RightCardBadgeText->SetColorAndOpacity(bAllCut ? ColdSteelUI::Success : ColdSteelUI::HUDGoldLight);
            }
            UpdateCuttingRowsInPlace();
        }
        else
        {
            const bool bStew = (R->Method == ECookingMethod::SimmerStew);
            const bool bSteam = bStew && R->MethodLabel.Contains(TEXT("蒸"));
            const int32 TimeState = bStew ? Cooking->CurrentSimmerTimingState() : 0;
            if (RightCardTitleText) RightCardTitleText->SetText(FText::FromString(bStew ? TEXT("砂锅火候与计时") : TEXT("火候与锅况")));
            const bool bOver = (TempC > R->TargetTempMax + (bStew ? 5.f : 10.f) || Sc > 0.25f || TimeState == 4);
            const bool bIdeal = (TempC >= R->TargetTempMin - (bStew ? 5.f : 10.f) && TempC <= R->TargetTempMax + (bStew ? 5.f : 10.f));
            if (RightCardBadgeBorder)
            {
                if (bOver) RightCardBadgeBorder->SetBorderImage(&BadgeDangerBrush);
                else if (bStew && TimeState == 3) RightCardBadgeBorder->SetBorderImage(&BadgeSuccessBrush);
                else if (bIdeal) RightCardBadgeBorder->SetBorderImage(&BadgeSuccessBrush);
                else if (CurHeat > 0) RightCardBadgeBorder->SetBorderImage(&BadgeStirBrush);
                else RightCardBadgeBorder->SetBorderImage(&BadgeStewBrush);
            }
            if (RightCardBadgeText)
            {
                FString BadgeStr;
                FLinearColor BadgeCol = ColdSteelUI::TextSecondary;
                if (TimeState == 4)
                {
                    BadgeStr = TEXT("超时预警!");
                    BadgeCol = ColdSteelUI::Danger;
                }
                else if (bOver)
                {
                    BadgeStr = TEXT("过热预警");
                    BadgeCol = ColdSteelUI::Danger;
                }
                else if (bStew && TimeState == 3)
                {
                    BadgeStr = TEXT("黄金窗口!");
                    BadgeCol = ColdSteelUI::Success;
                }
                else if (bStew && TimeState == 2)
                {
                    BadgeStr = TEXT("接近出锅");
                    BadgeCol = ColdSteelUI::HUDGoldLight;
                }
                else if (bStew && TimeState == 1)
                {
                    BadgeStr = bSteam ? TEXT("计时蒸煮") : TEXT("计时熬炖");
                    BadgeCol = ColdSteelUI::HUDGoldLight;
                }
                else if (bIdeal)
                {
                    BadgeStr = TEXT("火候极佳");
                    BadgeCol = ColdSteelUI::Success;
                }
                else
                {
                    BadgeStr = UColdSteelCookingSystem::HeatLevelName(CurHeat);
                    BadgeCol = CurHeat > 0 ? ColdSteelUI::HUDGoldLight : ColdSteelUI::TextSecondary;
                }
                RightCardBadgeText->SetText(FText::FromString(BadgeStr));
                RightCardBadgeText->SetColorAndOpacity(BadgeCol);
            }

            if (LastAppliedHeat != CurHeat)
            {
                LastAppliedHeat = CurHeat;
                for (int32 I = 0; I < 4; ++I)
                {
                    if (HeatBtns[I]) HeatBtns[I]->SetButtonStyle(I == CurHeat ? &SelectedBtnStyle : &NormalBtnStyle);
                    if (HeatBtnTexts[I]) HeatBtnTexts[I]->SetColorAndOpacity(I == CurHeat ? ColdSteelUI::HUDGoldLight : ColdSteelUI::TextPrimary);
                }
            }

            if (LiveTempValueText)
            {
                const FLinearColor ColdTint(0.45f, 0.78f, 0.96f, 1.f);
                const bool bTempHigh = TempC > R->TargetTempMax + (bStew ? 5.f : 10.f);
                const FLinearColor TCol = bTempHigh ? ColdSteelUI::Danger
                    : (bIdeal ? ColdSteelUI::Success : (TempC < R->TargetTempMin - 10.f ? ColdTint : ColdSteelUI::Warning));
                LiveTempValueText->SetText(FText::FromString(FString::Printf(TEXT("%.0f °C"), TempC)));
                LiveTempValueText->SetColorAndOpacity(TCol);
            }
            if (LiveTempBandText)
            {
                LiveTempBandText->SetText(FText::FromString(bStew
                    ? FString::Printf(TEXT("稳温 %.0f–%.0f °C · 窗 %.0f–%.0fs"), R->TargetTempMin, R->TargetTempMax, R->IdealTimeMin, R->IdealTimeMax)
                    : FString::Printf(TEXT("目标 %.0f–%.0f °C · %s"), R->TargetTempMin, R->TargetTempMax, UColdSteelCookingSystem::HeatLevelName(CurHeat))));
            }
            if (TempMeter)
            {
                if (bStew)
                {
                    TempMeter->UpdateStewMeter(
                        TempC, R->TargetTempMin, R->TargetTempMax, 135.f,
                        Cooking->CurrentSimmerElapsedSeconds(), R->MinPlateTime, R->IdealTimeMin, R->IdealTimeMax, R->MaxOvercookTime,
                        Cooking->IsSimmerTimerActive(), Sc);
                }
                else
                {
                    TempMeter->UpdateMeter(
                        TempC, R->TargetTempMin, R->TargetTempMax, 250.f,
                        Cooking->CurrentCookProgress(), Sc);
                }
            }
            if (MetricDoneLabelText)
            {
                MetricDoneLabelText->SetText(FText::FromString(bStew ? TEXT("控火稳温") : TEXT("熟度")));
            }
            if (MetricDoneValueText)
            {
                if (bStew)
                {
                    const int32 HeatPct = FMath::RoundToInt(Cooking->ComputeHeatControlScore01() * 100.f);
                    MetricDoneValueText->SetText(FText::FromString(FString::Printf(TEXT("%d%%"), HeatPct)));
                    MetricDoneValueText->SetColorAndOpacity(HeatPct >= 80 ? ColdSteelUI::Success : (HeatPct >= 55 ? ColdSteelUI::HUDGoldLight : ColdSteelUI::Warning));
                }
                else
                {
                    const int32 Pct = FMath::RoundToInt(Cooking->CurrentCookProgress() * 100.f);
                    MetricDoneValueText->SetText(FText::FromString(FString::Printf(TEXT("%d%%"), Pct)));
                    MetricDoneValueText->SetColorAndOpacity(Pct >= 78 ? ColdSteelUI::Success : ColdSteelUI::TextPrimary);
                }
            }
            if (MetricTechLabelText)
            {
                MetricTechLabelText->SetText(FText::FromString(bStew ? (bSteam ? TEXT("蒸煮计时") : TEXT("炖煮计时")) : TEXT("颠勺次数")));
            }
            if (MetricTechValueText)
            {
                if (!bStew)
                {
                    const bool bMet = Cooking->CurrentTossCount() >= R->TargetTosses;
                    MetricTechValueText->SetText(FText::FromString(FString::Printf(TEXT("%d / %d"), Cooking->CurrentTossCount(), R->TargetTosses)));
                    MetricTechValueText->SetColorAndOpacity(bMet ? ColdSteelUI::Success : ColdSteelUI::HUDGoldLight);
                }
                else
                {
                    const float Sec = Cooking->CurrentSimmerElapsedSeconds();
                    MetricTechValueText->SetText(FText::FromString(Cooking->IsSimmerTimerActive()
                        ? FString::Printf(TEXT("%.1f / %.0fs"), Sec, R->CookSeconds)
                        : FString(bSteam ? TEXT("待起蒸") : TEXT("待起炖"))));
                    const FLinearColor TimerCol = (TimeState == 3) ? ColdSteelUI::Success
                        : (TimeState == 4 ? ColdSteelUI::Danger
                            : (TimeState >= 1 ? ColdSteelUI::HUDGoldLight : ColdSteelUI::TextSecondary));
                    MetricTechValueText->SetColorAndOpacity(TimerCol);
                }
            }
            if (MetricScoreLabelText && MetricScoreValueText)
            {
                if (Pen > 0)
                {
                    MetricScoreLabelText->SetText(FText::FromString(TEXT("失误扣分")));
                    MetricScoreValueText->SetText(FText::FromString(FString::Printf(TEXT("-%d/%d"), Pen, UColdSteelCookingSystem::FailPenaltyThreshold)));
                    MetricScoreValueText->SetColorAndOpacity(ColdSteelUI::Danger);
                }
                else
                {
                    const int32 Est = Cooking->ComputeLiveScorePreview();
                    MetricScoreLabelText->SetText(FText::FromString(TEXT("预估评分")));
                    MetricScoreValueText->SetText(FText::FromString(FString::Printf(TEXT("%d 分"), Est)));
                    MetricScoreValueText->SetColorAndOpacity(Est >= 85 ? ColdSteelUI::HUDGoldLight : (Est >= 60 ? ColdSteelUI::Success : ColdSteelUI::TextPrimary));
                }
            }
        }

        if (LiveScorchBox && LiveScorchText)
        {
            TArray<FString> Warnings;
            if (Pen > 0)
            {
                Warnings.Add(FString::Printf(TEXT("失误扣分 -%d / %d 分（扣满即烹饪失败）"), Pen, UColdSteelCookingSystem::FailPenaltyThreshold));
            }
            if (R->Method == ECookingMethod::SimmerStew && Cooking->CurrentSimmerTimingState() == 4)
            {
                const bool bSteamWarn = R->MethodLabel.Contains(TEXT("蒸"));
                Warnings.Add(FString::Printf(TEXT("%s超时（%.1f / %.0f 秒黄金窗已过）— 立即出锅防%s失败！"),
                    bSteamWarn ? TEXT("蒸煮") : TEXT("炖煮"),
                    Cooking->CurrentSimmerElapsedSeconds(), R->IdealTimeMax,
                    bSteamWarn ? TEXT("蒸烂") : TEXT("熬干")));
            }
            if (Sc > 0.20f)
            {
                Warnings.Add(R->Method == ECookingMethod::StirFry
                    ? FString::Printf(TEXT("焦糊风险 %d%% — 立即抖锅颠勺散热"), FMath::RoundToInt(Sc * 100.f))
                    : FString::Printf(TEXT("砂锅过热 %d%% — 降火或按空格开盖放气"), FMath::RoundToInt(Sc * 100.f)));
            }
            if (!Warnings.IsEmpty())
            {
                LiveScorchBox->SetVisibility(EVisibility::Visible);
                LiveScorchText->SetText(FText::FromString(FString::Join(Warnings, TEXT("\n"))));
            }
            else
            {
                LiveScorchBox->SetVisibility(EVisibility::Collapsed);
            }
        }

        const bool bNeedsChop = !Cooking->AreAllChoppableInputsChopped();
        if (ChopModeBtn) ChopModeBtn->SetButtonStyle(bNeedsChop ? &PrimaryBtnStyle : &NormalBtnStyle);
        if (ChopModeBtnText)
        {
            ChopModeBtnText->SetText(FText::FromString(bNeedsChop ? TEXT("砧板切配 [备菜]") : TEXT("查看砧板")));
            ChopModeBtnText->SetColorAndOpacity(bNeedsChop ? ColdSteelUI::HUDGoldLight : ColdSteelUI::TextSecondary);
        }
        if (TossBtnText)
        {
            TossBtnText->SetText(FText::FromString(R->Method == ECookingMethod::StirFry
                ? TEXT("抖锅颠勺 [空格]") : TEXT("开盖散热 [空格]")));
        }
        const bool bReadyPlate = Cooking->CanPlateDish();
        const bool bGoldenStew = (R->Method == ECookingMethod::SimmerStew && Cooking->CurrentSimmerTimingState() == 3);
        const bool bOverdueStew = (R->Method == ECookingMethod::SimmerStew && Cooking->CurrentSimmerTimingState() == 4);
        if (PlateBtn) PlateBtn->SetEnabled(bReadyPlate);
        if (PlateBtnText)
        {
            const bool bSteamBtn = (R->Method == ECookingMethod::SimmerStew) && R->MethodLabel.Contains(TEXT("蒸"));
            PlateBtnText->SetText(FText::FromString(R->Method == ECookingMethod::SimmerStew
                ? (bGoldenStew ? TEXT("黄金出锅 [F]") : (bSteamBtn ? TEXT("起锅装盘 [F]") : TEXT("起锅盛汤 [F]")))
                : TEXT("起锅装盘 [F]")));
            PlateBtnText->SetColorAndOpacity(bReadyPlate ? ColdSteelUI::Success : ColdSteelUI::TextTertiary);
        }

        const FString& Msg = Cooking->StatusMessage();
        const bool bIsWarn = Msg.Contains(TEXT("⚠")) || Msg.Contains(TEXT("失误")) || Msg.Contains(TEXT("扣分")) || bOverdueStew;
        if (BannerBadgeBorder && BannerBadgeText)
        {
            if (bIsWarn)
            {
                BannerBadgeBorder->SetBorderImage(&BadgeDangerBrush);
                BannerBadgeText->SetText(FText::FromString(bOverdueStew ? TEXT("超时预警") : TEXT("扣分预警")));
                BannerBadgeText->SetColorAndOpacity(ColdSteelUI::Danger);
            }
            else if (bGoldenStew)
            {
                BannerBadgeBorder->SetBorderImage(&BadgeSuccessBrush);
                BannerBadgeText->SetText(FText::FromString(TEXT("黄金窗口")));
                BannerBadgeText->SetColorAndOpacity(ColdSteelUI::Success);
            }
            else if (bReadyPlate)
            {
                BannerBadgeBorder->SetBorderImage(&BadgeSuccessBrush);
                BannerBadgeText->SetText(FText::FromString(TEXT("可出锅")));
                BannerBadgeText->SetColorAndOpacity(ColdSteelUI::Success);
            }
            else if (bCutting)
            {
                BannerBadgeBorder->SetBorderImage(&BadgeStirBrush);
                BannerBadgeText->SetText(FText::FromString(TEXT("砧板备菜")));
                BannerBadgeText->SetColorAndOpacity(ColdSteelUI::HUDGoldLight);
            }
            else
            {
                BannerBadgeBorder->SetBorderImage(&BadgeStirBrush);
                BannerBadgeText->SetText(FText::FromString(TEXT("烹饪指引")));
                BannerBadgeText->SetColorAndOpacity(ColdSteelUI::HUDGoldLight);
            }
        }
        if (LiveBannerText)
        {
            LiveBannerText->SetText(FText::FromString(Msg));
            LiveBannerText->SetColorAndOpacity(bIsWarn ? ColdSteelUI::Danger : (bReadyPlate ? ColdSteelUI::Success : ColdSteelUI::TextPrimary));
        }
    }

    if (bComplete && R)
    {
        const bool bFailed = Cooking->LastRunFailed();
        if (CompleteTitleText)
        {
            if (bFailed)
            {
                CompleteTitleText->SetText(FText::FromString(FString::Printf(TEXT("%s · 【烹饪失败】"), *R->Name)));
                CompleteTitleText->SetColorAndOpacity(ColdSteelUI::Danger);
            }
            else
            {
                const TCHAR* QName = UColdSteelCookingSystem::QualityTierName(Cooking->LastQualityTier());
                CompleteTitleText->SetText(FText::FromString(FString::Printf(TEXT("%s · 【%s】%d 分"),
                    *R->Name, QName, Cooking->LastFinalScore())));
                CompleteTitleText->SetColorAndOpacity(ColdSteelUI::HUDGoldLight);
            }
        }
        FString AgainReason;
        const bool bCanAgain = Cooking->IsPracticeMode() || Cooking->CanCook(Model, R->Id, AgainReason);
        if (CompleteDetailText)
        {
            FString Detail = Cooking->StatusMessage();
            if (!bCanAgain && !AgainReason.IsEmpty())
            {
                Detail += TEXT("\n") + AgainReason;
            }
            CompleteDetailText->SetText(FText::FromString(Detail));
        }
        if (CookAgainBtn) CookAgainBtn->SetEnabled(bCanAgain);
        if (CookAgainBtnText)
        {
            CookAgainBtnText->SetText(FText::FromString(bFailed
                ? TEXT("重新挑战")
                : (Cooking->IsPracticeMode() ? TEXT("再练一次") : (bCanAgain ? TEXT("再做一份") : TEXT("库存不足")))));
            CookAgainBtnText->SetColorAndOpacity(bCanAgain ? ColdSteelUI::HUDGoldLight : ColdSteelUI::TextTertiary);
        }
        if (HoverPopupBox) HoverPopupBox->SetVisibility(EVisibility::Collapsed);
        SetCursor(EMouseCursor::Default);
    }

    RefreshChefCoachBanner();
}

void UColdSteelCookingWidget::RefreshChefCoachBanner()
{
    if (!ChefCoachPosBox || !ChefCoachCard || !ChefCoachAccent) return;
    if (!Cooking || !Model || bClosed || IsManualReaderOpen())
    {
        ChefCoachPosBox->SetVisibility(EVisibility::Collapsed);
        return;
    }

    const auto& Profile = Model->ProfileView();
    const auto ChefStage = ChefApprenticeship::Stage(Profile);
    if (ChefStage == ChefApprenticeship::EStage::NotStarted || ChefStage == ChefApprenticeship::EStage::Complete)
    {
        ChefCoachPosBox->SetVisibility(EVisibility::Collapsed);
        return;
    }

    const ECookingPhase Ph = Cooking->CurrentPhase();
    const FCookingRecipe* R = Cooking->CurrentRecipe();
    const bool bPreview = (Ph == ECookingPhase::Preview || Ph == ECookingPhase::Idle);
    const bool bStirDone = ChefApprenticeship::HasCompletedStirFry(ChefStage);
    const bool bSimmerDone = ChefApprenticeship::HasCompletedSimmer(ChefStage);
    const int32 DoneCount = ChefApprenticeship::CompletedDishCount(ChefStage);

    // Tone: 0 = Normal (cool steel-blue), 1 = Gold highlight, 2 = Warning/Urgent
    int32 Tone = 1;
    FString Badge, Headline, Subline, KeysHint;

    if (ChefStage == ChefApprenticeship::EStage::ReadyToClaim)
    {
        Tone = 1;
        Badge = TEXT("主厨教学 · 考核全部达标（2/2）");
        Headline = TEXT("爆炒与炖煮两门基本功已掌握！");
        Subline = TEXT("现在可离开厨台，回酒馆厨房与主厨巴纳比交谈领取 2×2 随身《主厨手记》。");
        KeysHint = TEXT("[Esc] 离开厨台  ·  与主厨对话进入「学习厨艺」领奖");
    }
    else if (bPreview || Ph == ECookingPhase::Complete)
    {
        if (Ph == ECookingPhase::Complete && Cooking->LastRunFailed())
        {
            Tone = 2;
            Badge = FString::Printf(TEXT("主厨教学 · 失手复盘（进度 %d/2）"), DoneCount);
            Headline = TEXT("本轮出锅失败，调整火候再来一次！");
            Subline = ChefApprenticeship::NeedsRestock(Model)
                ? TEXT("若练手食材不足，可退出厨台找主厨「学习厨艺」免费补领缺口食材。")
                : TEXT("注意按规定刀数切配、按序放料并控制锅温；点击下方【重新挑战】继续。");
            KeysHint = TEXT("点击【重新挑战】或【返回选菜】  ·  缺料可找主厨补领");
        }
        else if (!bStirDone)
        {
            const bool bRightDish = R && R->Method == ECookingMethod::StirFry;
            Tone = 1;
            Badge = FString::Printf(TEXT("主厨教学 · 第一课：爆炒基本功（进度 %d/2）"), DoneCount);
            if (!bRightDish)
            {
                Headline = TEXT("请在右侧选中「西红柿炒鸡蛋」，点击【开始烹饪】");
                Subline = TEXT("爆炒五要素：精准刀数切配 → 中/旺火热锅 → 依序淋油下料 → 颠勺控温 → 装盘出锅。");
                KeysHint = TEXT("右侧选择「西红柿炒鸡蛋」  ·  点击正式【开始烹饪】");
            }
            else if (ChefApprenticeship::NeedsRestock(Model))
            {
                Tone = 2;
                Headline = TEXT("当前新鲜食材不足，先找主厨补领练手包");
                Subline = TEXT("退出厨台与主厨交谈进入「学习厨艺」可免费补齐缺口食材，或自行购买补料。");
                KeysHint = TEXT("[Esc] 离开厨台  ·  找主厨免费补领缺口食材");
            }
            else
            {
                Headline = TEXT("点击右侧【开始烹饪】正式起灶（西红柿炒鸡蛋）");
                Subline = TEXT("主厨已为你备好番茄、鸡蛋与油盐；请用正式模式起锅（试火练习不计入考核）。");
                KeysHint = TEXT("点击【开始烹饪】进入 3D 灶台实操");
            }
        }
        else if (!bSimmerDone)
        {
            const bool bRightDish = R && R->Method == ECookingMethod::SimmerStew;
            Tone = 1;
            Badge = FString::Printf(TEXT("主厨教学 · 第二课：炖煮基本功（进度 %d/2）"), DoneCount);
            if (!bRightDish)
            {
                Headline = TEXT("爆炒已过关！请切换「蔬菜肉汤」并点击【开始烹饪】");
                Subline = TEXT("炖煮四要素：多料按刀数切齐 → 食材与盐全入砂锅 → 文/中火合盖翻转沙漏 → 12–16 秒黄金窗盛汤。");
                KeysHint = TEXT("右侧切换「蔬菜肉汤」  ·  点击正式【开始烹饪】");
            }
            else if (ChefApprenticeship::NeedsRestock(Model))
            {
                Tone = 2;
                Headline = TEXT("当前炖煮食材不足，先找主厨补领练手包");
                Subline = TEXT("退出厨台与主厨交谈进入「学习厨艺」可免费补齐缺口食材。");
                KeysHint = TEXT("[Esc] 离开厨台  ·  找主厨免费补领缺口食材");
            }
            else
            {
                Headline = TEXT("点击右侧【开始烹饪】开启砂锅慢炖（蔬菜肉汤）");
                Subline = TEXT("主厨已备好大生肉排、土豆、番茄与细海盐；请用正式模式起锅完成考核。");
                KeysHint = TEXT("点击【开始烹饪】开始砂锅切配与慢炖");
            }
        }
    }
    else if (R && (Ph == ECookingPhase::ActiveTabletop || Ph == ECookingPhase::PlatingAnim || Ph == ECookingPhase::PendingNetwork))
    {
        const int32 StepIdx = Cooking->CurrentStepIndex();
        const FCookingRecipeStep* Step = R->Steps.IsValidIndex(StepIdx) ? &R->Steps[StepIdx] : nullptr;
        const bool bCutting = Cooking->IsInCuttingBoardMode();
        const bool bPractice = Cooking->IsPracticeMode();
        const float TempC = Cooking->CurrentPanTempC();

        if (R->Method == ECookingMethod::StirFry)
        {
            Badge = bPractice
                ? TEXT("主厨教学 · 爆炒演示（当前为试火模式，不计考核）")
                : FString::Printf(TEXT("主厨教学 · 爆炒基本功（进度 %d/2）"), DoneCount);
            Tone = 0;

            if (Step && Step->Action == TEXT("chop"))
            {
                if (!bCutting)
                {
                    Tone = 1;
                    Headline = TEXT("【爆炒要素 1/5 · 精准切配】点击案板上的【厨刀】进入俯视切菜");
                    Subline = TEXT("1 击 1 刀，按规定刀数切完即停，多切少切均扣分（新鲜鸡蛋免切直接下锅）。");
                    KeysHint = TEXT("左键点击案板上的【厨刀】");
                }
                else
                {
                    const int32 NextIdx = Cooking->NextPendingChopInputIndex();
                    const int32 CutCur = NextIdx != INDEX_NONE ? Cooking->InputCutCount(NextIdx) : 0;
                    const int32 CutTgt = NextIdx != INDEX_NONE ? Cooking->InputTargetCuts(NextIdx) : 0;
                    Headline = FString::Printf(TEXT("【爆炒要素 1/5 · 落刀切配】左键点击食材切满 %d 刀（当前 %d / %d）"), CutTgt, CutCur, CutTgt);
                    Subline = TEXT("刚好切满规定刀数即达标，切勿多砍！全部切齐后返回灶台。");
                    KeysHint = TEXT("左键点击食材落 1 刀  ·  切完按 [右键 / Esc] 返回厨台");
                }
            }
            else if (Step && Step->Action == TEXT("heat"))
            {
                Tone = 1;
                Headline = TEXT("【爆炒要素 2/5 · 调火热锅】拨动 180° 火力开关至【中火 / 旺火】");
                Subline = FString::Printf(TEXT("爆炒目标锅温 %.0f–%.0f°C（当前 %.0f°C · %s），先热锅再淋油更出锅气。"),
                    R->TargetTempMin, R->TargetTempMax, TempC, UColdSteelCookingSystem::HeatLevelName(Cooking->CurrentHeatLevel()));
                KeysHint = TEXT("点击/滚轮拨动火力旋钮，或按数字键 [2] 中火 / [3] 旺火");
            }
            else if (Step && Step->Action == TEXT("add"))
            {
                Headline = FString::Printf(TEXT("【爆炒要素 3/5 · 顺序下料】%s"), *Step->Label);
                Subline = TEXT("爆炒讲究「热锅淋油 → 先下主料滑炒 → 后下配菜与盐」，错序投放会扣分。");
                KeysHint = TEXT("左键单击桌面对应食材或调料碗一次入锅");
            }
            else if (Step && Step->Action == TEXT("toss"))
            {
                const bool bScorchWarn = Cooking->CurrentScorchRatio() > 0.25f || TempC > R->TargetTempMax + 15.f;
                Tone = bScorchWarn ? 2 : 0;
                Headline = FString::Printf(TEXT("【爆炒要素 4/5 · 颠勺控温】连续抖锅翻炒（已颠 %d / %d 次 · %.0f°C）"),
                    Cooking->CurrentTossCount(), R->TargetTosses, TempC);
                Subline = bScorchWarn
                    ? TEXT("锅温偏高有焦糊风险！连续按空格颠勺散热，必要时切回中火 [2]。")
                    : FString::Printf(TEXT("保持锅温 %.0f–%.0f°C 并有节奏颠勺可稳住均匀度、防止粘锅焦糊。"), R->TargetTempMin, R->TargetTempMax);
                KeysHint = TEXT("按 [Space] 或左键点击熟铁炒锅颠勺");
            }
            else
            {
                Tone = 1;
                Headline = TEXT("【爆炒要素 5/5 · 起锅装盘】熟度达标！立即点击前方【素陶盘】出锅");
                Subline = TEXT("趁锅气正旺立刻装盘，不要继续空烧导致焦糊降分。");
                KeysHint = TEXT("左键点击正前方【素陶盘】或按 [F] 起锅装盘");
            }
        }
        else // ECookingMethod::SimmerStew
        {
            Badge = bPractice
                ? TEXT("主厨教学 · 炖煮演示（当前为试火模式，不计考核）")
                : FString::Printf(TEXT("主厨教学 · 炖煮基本功（进度 %d/2）"), DoneCount);
            Tone = 0;

            if (Step && Step->Action == TEXT("chop"))
            {
                if (!bCutting)
                {
                    Tone = 1;
                    Headline = TEXT("【炖煮要素 1/4 · 多料切配】点击案板【厨刀】切齐全部肉菜");
                    Subline = TEXT("炖菜需先按刀数切好大生肉排（4 刀）、土豆（3 刀）、番茄（3 刀），再统一入砂锅。");
                    KeysHint = TEXT("左键点击砧板【厨刀】进入俯视备菜");
                }
                else
                {
                    const int32 NextIdx = Cooking->NextPendingChopInputIndex();
                    const int32 CutCur = NextIdx != INDEX_NONE ? Cooking->InputCutCount(NextIdx) : 0;
                    const int32 CutTgt = NextIdx != INDEX_NONE ? Cooking->InputTargetCuts(NextIdx) : 0;
                    Headline = FString::Printf(TEXT("【炖煮要素 1/4 · 逐项切齐】按规定刀数切配（当前 %d / %d 刀）"), CutCur, CutTgt);
                    Subline = TEXT("切满规定刀数后换下一项，全部达标后返回灶台投入砂锅。");
                    KeysHint = TEXT("左键点击待切食材落刀  ·  全部切完按 [右键 / Esc] 返回厨台");
                }
            }
            else if (Step && Step->Action == TEXT("add"))
            {
                Headline = FString::Printf(TEXT("【炖煮要素 2/4 · 先料后火】%s"), *Step->Label);
                Subline = TEXT("与爆炒不同，砂锅炖煮需先把切好的肉菜与细海盐全部放入锅中，再开火合盖。");
                KeysHint = TEXT("左键单击桌面高亮的食材 / 盐罐投入粗陶砂锅");
            }
            else if (Step && Step->Action == TEXT("heat"))
            {
                Tone = 1;
                Headline = TEXT("【炖煮要素 3/4 · 合盖起炖】拨开关至【文火 / 中火】合盖翻转沙漏");
                Subline = TEXT("全部原料已入锅！开火后砂锅自动合盖上汽，灶旁黄铜沙漏将开始炖煮计时。");
                KeysHint = TEXT("拨动 180° 火力开关，或按 [1] 文火 / [2] 中火");
            }
            else
            {
                const int32 Timing = Cooking->CurrentSimmerTimingState();
                const float Elapsed = Cooking->CurrentSimmerElapsedSeconds();
                if (Timing == 3)
                {
                    Tone = 1;
                    Badge = TEXT("主厨教学 · 黄金出锅窗口！");
                    Headline = FString::Printf(TEXT("【炖煮要素 4/4 · 准点出锅】时机绝佳（%.1f 秒）！立即点击【素陶盘】盛汤！"), Elapsed);
                    Subline = TEXT("沙漏正值 12–16 秒黄金出锅窗，此刻盛汤可获最高计时评分！");
                    KeysHint = TEXT("立刻左键点击正前方【素陶盘】或按 [F] 盛汤出锅");
                }
                else if (Timing == 4)
                {
                    Tone = 2;
                    Badge = TEXT("主厨教学 · 炖煮超时警报！");
                    Headline = FString::Printf(TEXT("【炖煮要素 4/4 · 紧急出锅】已过黄金窗（%.1f 秒）！立刻盛汤防熬干！"), Elapsed);
                    Subline = TEXT("熬煮超过 24 秒将汤汁烧干失败，请立即点击前方素陶盘抢救出锅！");
                    KeysHint = TEXT("立刻左键点击【素陶盘】或按 [F] 盛汤");
                }
                else if (Timing == 2)
                {
                    Tone = 1;
                    Headline = FString::Printf(TEXT("【炖煮要素 4/4 · 即将入窗】已熬 %.1f 秒，再稳守片刻迎 12–16 秒黄金窗"), Elapsed);
                    Subline = FString::Printf(TEXT("保持汤温在 %.0f–%.0f°C（当前 %.0f°C），等沙漏流尽提示黄金窗再盛汤最稳！"),
                        R->TargetTempMin, R->TargetTempMax, TempC);
                    KeysHint = TEXT("按 [1 / 2] 稳温守候 12 秒黄金窗  ·  过热可按 [Space] 开盖散热");
                }
                else
                {
                    const bool bTooHot = TempC > R->TargetTempMax + 8.f;
                    Tone = bTooHot ? 2 : 0;
                    Headline = FString::Printf(TEXT("【炖煮要素 3/4 · 稳守汤温】文/中火熬煮中（%.0f°C · 已计时 %.1f 秒）"), TempC, Elapsed);
                    Subline = bTooHot
                        ? TEXT("砂锅汤温过高！请切回文火 [1] 或按空格开盖放气降温，避免沸溢焦苦。")
                        : FString::Printf(TEXT("稳守 %.0f–%.0f°C 汤温区间，静待灶旁黄铜沙漏流至 12–16 秒黄金出锅窗。"), R->TargetTempMin, R->TargetTempMax);
                    KeysHint = TEXT("按 [1] 文火 / [2] 中火控温  ·  过热按 [Space] 开盖散热");
                }
            }
        }
    }

    if (Headline.IsEmpty())
    {
        ChefCoachPosBox->SetVisibility(EVisibility::Collapsed);
        return;
    }

    const float S = FMath::Max(0.5f, UiScale);
    if (bPreview != bLastChefCoachPreviewLayout || ChefCoachPosBox->GetVisibility() != EVisibility::HitTestInvisible)
    {
        bLastChefCoachPreviewLayout = bPreview;
        if (bPreview)
        {
            // During Preview, right ~60% has Preview Drawer + Backpack -> dock cleanly top-left over 3D stove!
            ChefCoachPosBox->SetHAlign(HAlign_Left);
            ChefCoachPosBox->SetPadding(FMargin(20.f / S, 16.f / S, 0.f, 0.f));
            if (ChefCoachWidthBox) ChefCoachWidthBox->SetMaxDesiredWidth(460.f / S);
        }
        else
        {
            // During ActiveTabletop / Complete, center cleanly between left StepCard (314px) and right TempCard (340px)!
            ChefCoachPosBox->SetHAlign(HAlign_Center);
            ChefCoachPosBox->SetPadding(FMargin(340.f / S, 16.f / S, 364.f / S, 0.f));
            if (ChefCoachWidthBox) ChefCoachWidthBox->SetMaxDesiredWidth(580.f / S);
        }
    }

    if (LastChefCoachTone != Tone)
    {
        LastChefCoachTone = Tone;
        const FLinearColor Fill = (Tone == 2)
            ? FLinearColor::FromSRGBColor(FColor(28, 16, 18, 224))
            : FLinearColor::FromSRGBColor(FColor(14, 19, 25, 220));
        const FLinearColor Border = (Tone == 2)
            ? FLinearColor::FromSRGBColor(FColor(224, 108, 116, 176))
            : (Tone == 1 ? FLinearColor::FromSRGBColor(FColor(222, 184, 114, 172))
                         : FLinearColor::FromSRGBColor(FColor(156, 178, 194, 104)));
        const FLinearColor Accent = (Tone == 2)
            ? FLinearColor::FromSRGBColor(FColor(228, 104, 112, 235))
            : (Tone == 1 ? ColdSteelUI::HUDGoldLight : FLinearColor::FromSRGBColor(FColor(148, 190, 216, 220)));

        ChefCoachCardBrush = ColdSteelUI::RoundedBrush(Fill, 8.f / S, Border, 1.2f / S);
        ChefCoachAccentBrush = ColdSteelUI::RoundedBrush(Accent, 2.f / S, FLinearColor::Transparent, 0.f);
        ChefCoachCard->SetBorderImage(&ChefCoachCardBrush);
        ChefCoachAccent->SetBorderImage(&ChefCoachAccentBrush);
        if (ChefCoachBadgeText) ChefCoachBadgeText->SetColorAndOpacity(Accent);
        if (ChefCoachKeysText) ChefCoachKeysText->SetColorAndOpacity(Tone == 2
            ? FLinearColor::FromSRGBColor(FColor(246, 202, 168, 255))
            : ColdSteelUI::HUDGoldLight);
    }

    if (ChefCoachBadgeText) ChefCoachBadgeText->SetText(FText::FromString(Badge));
    if (ChefCoachHeadlineText) ChefCoachHeadlineText->SetText(FText::FromString(Headline));
    if (ChefCoachSublineText)
    {
        ChefCoachSublineText->SetText(FText::FromString(Subline));
        ChefCoachSublineText->SetVisibility(Subline.IsEmpty() ? EVisibility::Collapsed : EVisibility::HitTestInvisible);
    }
    if (ChefCoachKeysText)
    {
        ChefCoachKeysText->SetText(FText::FromString(KeysHint));
        ChefCoachKeysText->SetVisibility(KeysHint.IsEmpty() ? EVisibility::Collapsed : EVisibility::HitTestInvisible);
    }
    ChefCoachPosBox->SetVisibility(EVisibility::HitTestInvisible);
}

void UColdSteelCookingWidget::UpdateTabletopHover()
{
    if (!Cooking || !TabletopVisual || !HoverPopupBox) return;
    const ECookingPhase Ph = Cooking->CurrentPhase();
    const bool bAllowTrace = (Ph == ECookingPhase::ActiveTabletop || Ph == ECookingPhase::Preview);
    if (!bAllowTrace || IsManualReaderOpen()
        || (FSlateApplication::IsInitialized() && !FSlateApplication::Get().IsActive()))
    {
        TabletopVisual->SetHoverTarget({}, false);
        HoverPopupBox->SetVisibility(EVisibility::Collapsed);
        SetCursor(EMouseCursor::Default);
        return;
    }

    const FCookingTableHit Hit = TraceCurrentPointer();
    const FCookingRecipe* R = Cooking->CurrentRecipe();
    if (!Hit.IsValid() || !R)
    {
        TabletopVisual->SetHoverTarget({}, false);
        HoverPopupBox->SetVisibility(EVisibility::Collapsed);
        SetCursor(EMouseCursor::Default);
        return;
    }

    FString Title, Hint;
    bool bActionable = false;
    switch (Hit.Object)
    {
    case ECookingTableObject::Knife:
    {
        const bool bNeedsChop = !Cooking->AreAllChoppableInputsChopped();
        bActionable = !Cooking->IsTransferBusy();
        Title = bNeedsChop ? TEXT("中式厨刀 · 进入砧板备菜") : TEXT("中式厨刀 · 备菜已完成");
        Hint = bNeedsChop
            ? TEXT("左键点击将镜头垂直对准砧板，逐刀切配生鲜食材（1 击 1 刀，含刀数判定）")
            : TEXT("生鲜食材均已切满规定刀数，仍可点击查看砧板，或直接按步骤开火下料");
        break;
    }
    case ECookingTableObject::Ingredient:
        if (R->Inputs.IsValidIndex(Hit.IngredientIndex))
        {
            const auto& In = R->Inputs[Hit.IngredientIndex];
            const int32 Rem = FMath::Max(0, int32(In.Count) - Cooking->AddedIngredientCount(Hit.IngredientIndex));
            const bool bChoppable = Cooking->IsInputChoppable(Hit.IngredientIndex);
            const int32 Cuts = Cooking->InputCutCount(Hit.IngredientIndex);
            const int32 Req = Cooking->InputTargetCuts(Hit.IngredientIndex);
            const bool bChopped = Cooking->IsInputChopped(Hit.IngredientIndex);

            const FString InName = Cooking->InputDisplayName(Model, In);
            if (Cooking->IsInCuttingBoardMode())
            {
                Title = FString::Printf(TEXT("%s · 已切 %d / %d 刀"), *InName, Cuts, Req);
                bActionable = (Rem > 0) && bChoppable && !bChopped && !Cooking->IsChopBusy();
                if (Rem <= 0)
                {
                    Hint = TEXT("该食材已下锅，按【Esc / 右键】返回主灶台");
                }
                else if (Cuts > Req)
                {
                    Hint = FString::Printf(TEXT("已切过头（超过 %d 刀），切过头会扣分！请按【Esc / 右键】返回厨台"), Req);
                }
                else if (bChopped)
                {
                    Hint = FString::Printf(TEXT("已切满 %d 刀达标！请勿再切（继续切会扣分），按【Esc / 右键】返回厨台下锅"), Req);
                }
                else
                {
                    Hint = FString::Printf(TEXT("左键点击落刀切 1 刀（还需切 %d 刀）· 切完按【Esc / 右键】返回厨台"), Req - Cuts);
                }
            }
            else
            {
                const FString Suffix = (Rem <= 0)
                    ? FString(TEXT(" · 已入锅"))
                    : (!bChoppable
                        ? FString(TEXT(" · 可直接入锅"))
                        : (!bChopped ? FString::Printf(TEXT(" · 待切 %d/%d 刀"), Cuts, Req) : FString(TEXT(" · 已切好"))));
                Title = FString::Printf(TEXT("%s%s"), *InName, *Suffix);
                bActionable = (Rem > 0) && bChopped && !Cooking->IsChopBusy() && !Cooking->IsTransferBusy();
                if (Rem <= 0)
                {
                    Hint = TEXT("该项原料已全部下锅");
                }
                else if (Cooking->IsChopBusy() || Cooking->IsTransferBusy())
                {
                    Hint = TEXT("正在操作中，请稍候…");
                }
                else if (!bChopped)
                {
                    Hint = FString::Printf(TEXT("刀数不足（%d / %d 刀）！请先点击砧板【中式厨刀】进入俯视备菜（直接下锅扣分）"), Cuts, Req);
                }
                else if (!bChoppable && !In.Item.StartsWith(TEXT("seasoning_")))
                {
                    Hint = (In.Item == TEXT("egg"))
                        ? TEXT("免切配处理！左键单击直接整批磕入锅内（请按左上角步骤顺序投放，错序将扣分）")
                        : TEXT("免切配处理！左键单击直接整批倒入锅内（请按左上角步骤顺序投放，错序将扣分）");
                }
                else
                {
                    Hint = TEXT("左键单击一次整批入锅（请严格按左上角步骤顺序投放，错序将扣分）");
                }
            }
        }
        break;
    case ECookingTableObject::Vessel:
        bActionable = !Cooking->IsChopBusy() && !Cooking->IsTransferBusy();
        if (R->Method == ECookingMethod::StirFry)
        {
            Title = FString::Printf(TEXT("熟铁炒锅 · %.0f °C（已颠勺 %d / %d 次）"),
                Cooking->CurrentPanTempC(), Cooking->CurrentTossCount(), FMath::Max(1, R->TargetTosses));
            Hint = TEXT("左键点击锅身/锅铲或按【空格】抖锅颠勺！需在热锅下料后完成规定颠勺次数");
        }
        else
        {
            const bool bSteam = R->MethodLabel.Contains(TEXT("蒸"));
            Title = Cooking->IsSimmerTimerActive()
                ? FString::Printf(TEXT("粗陶砂锅 · %.0f °C（计时 %.1f / %.0f 秒）"),
                    Cooking->CurrentPanTempC(), Cooking->CurrentSimmerElapsedSeconds(), R->CookSeconds)
                : FString::Printf(TEXT("粗陶砂锅 · %.0f °C（待合盖%s）"),
                    Cooking->CurrentPanTempC(), bSteam ? TEXT("起蒸") : TEXT("起炖"));
            Hint = FString::Printf(TEXT("左键点击或按【空格】微掀陶盖放气降温；控稳 %.0f–%.0f °C 并于 %.0f–%.0f 秒黄金窗口%s"),
                R->TargetTempMin, R->TargetTempMax, R->IdealTimeMin, R->IdealTimeMax,
                bSteam ? TEXT("装盘出锅") : TEXT("盛汤出锅"));
        }
        break;
    case ECookingTableObject::HeatLever:
        bActionable = true;
        Title = FString::Printf(TEXT("180° 火力控制开关 · 当前【%s】"), UColdSteelCookingSystem::HeatLevelName(Cooking->CurrentHeatLevel()));
        Hint = TEXT("左键向右升档 · 右键向左降档（从左至右 0关火 → 1文火 → 2中火 → 3旺火，滚轮/0–3 键亦可）");
        break;
    case ECookingTableObject::Plate:
        bActionable = Cooking->CanPlateDish();
        if (R->Method == ECookingMethod::SimmerStew)
        {
            const bool bSteam = R->MethodLabel.Contains(TEXT("蒸"));
            const int32 TS = Cooking->CurrentSimmerTimingState();
            Title = (TS == 3) ? TEXT("出锅素陶盘 · 黄金出锅窗口！")
                : (bActionable ? (bSteam ? TEXT("出锅素陶盘 · 已可装盘出锅") : TEXT("出锅素陶盘 · 已可盛汤出锅")) : TEXT("出锅素陶盘"));
            Hint = bActionable
                ? FString::Printf(TEXT("左键点击或按【F】%s并结算品质（当前 %.1f 秒 · 黄金窗 %.0f–%.0f 秒）"),
                    bSteam ? TEXT("揭盖装盘") : TEXT("盛出热汤"),
                    Cooking->CurrentSimmerElapsedSeconds(), R->IdealTimeMin, R->IdealTimeMax)
                : FString::Printf(TEXT("请先完成切配、放料、调火并计时满 %.0f 秒后再起锅（%.0f–%.0f 秒为满分黄金窗口）"),
                    R->MinPlateTime, R->IdealTimeMin, R->IdealTimeMax);
        }
        else
        {
            Title = bActionable ? TEXT("出锅素陶盘 · 已可装盘！") : TEXT("出锅素陶盘");
            Hint = bActionable
                ? TEXT("左键点击或按【F】起锅装盘并结算菜肴品质")
                : TEXT("请先按顺序完成切配、下料、火候与颠勺次数后再起锅（提前起锅将扣分）");
        }
        break;
    case ECookingTableObject::Manual:
        bActionable = true;
        Title = TEXT("《主厨手记》· 点击翻阅 3D 菜谱手册");
        Hint = TEXT("左键点击摊开全屏 3D 手写体菜谱，可翻页查阅工序、火候与备料并直接起锅");
        break;
    case ECookingTableObject::Hourglass:
    {
        const bool bOn = Cooking->IsSimmerTimerActive();
        const float Sec = Cooking->CurrentSimmerElapsedSeconds();
        const int32 TS = Cooking->CurrentSimmerTimingState();
        bActionable = (TS == 3);
        if (!bOn)
        {
            Title = TEXT("黄铜玻璃沙漏 · 待上汽翻转");
            Hint = FString::Printf(TEXT("全部放料并开火达 76 °C 上汽后自动翻转流沙；上球沙尽（%.0f 秒）即进入黄金出锅窗（%.0f–%.0f 秒）"),
                R->IdealTimeMin, R->IdealTimeMin, R->IdealTimeMax);
        }
        else if (TS == 3)
        {
            const bool bSteam = R->MethodLabel.Contains(TEXT("蒸"));
            Title = FString::Printf(TEXT("黄铜玻璃沙漏 · 沙尽！黄金窗口（%.1f 秒）"), Sec);
            Hint = FString::Printf(TEXT("上球金沙已流尽！当前正处 %.0f–%.0f 秒满分黄金窗口，请立即点击前方素陶盘或按【F】%s！"),
                R->IdealTimeMin, R->IdealTimeMax, bSteam ? TEXT("揭盖装盘") : TEXT("出锅盛汤"));
        }
        else if (TS == 4)
        {
            const bool bSteam = R->MethodLabel.Contains(TEXT("蒸"));
            Title = FString::Printf(TEXT("黄铜玻璃沙漏 · 超时预警（%.1f 秒）"), Sec);
            Hint = bSteam
                ? TEXT("已超过黄金出锅窗口，饺皮正在过软变塌！请立即点击素陶盘或按【F】出锅，避免蒸烂失败！")
                : TEXT("已超过黄金出锅窗口，汤汁正在收干偏老！请立即点击素陶盘或按【F】出锅，避免熬干失败！");
        }
        else
        {
            const float Left = FMath::Max(0.f, R->IdealTimeMin - Sec);
            Title = FString::Printf(TEXT("黄铜玻璃沙漏 · 流沙计时 %.1f / %.0f 秒"), Sec, R->IdealTimeMin);
            Hint = FString::Printf(TEXT("上球金沙正在匀速漏下（距沙尽进入黄金窗口还剩 %.1f 秒），请同时控稳 %.0f–%.0f °C 火候"),
                Left, R->TargetTempMin, R->TargetTempMax);
        }
        break;
    }
    default:
        break;
    }

    TabletopVisual->SetHoverTarget(Hit, bActionable);
    SetCursor(bActionable ? EMouseCursor::Hand : EMouseCursor::Default);
    if (HoverTitleText)
    {
        HoverTitleText->SetText(FText::FromString(Title));
        HoverTitleText->SetColorAndOpacity(bActionable ? ColdSteelUI::HUDGoldLight : ColdSteelUI::TextSecondary);
    }
    if (HoverHintText) HoverHintText->SetText(FText::FromString(Hint));
    HoverPopupBox->SetVisibility(EVisibility::HitTestInvisible);

    const FGeometry Geo = GetCachedGeometry();
    const FVector2D ViewSz = Geo.GetLocalSize();
    if (ViewSz.X > 10.f && ViewSz.Y > 10.f && bHasPointer)
    {
        const float S = FMath::Max(0.5f, UiScale);
        const FVector2D MouseLocal = Geo.AbsoluteToLocal(PointerScreen);
        const FVector2D BoxEst(350.f / S, 96.f / S);
        FVector2D Pos = MouseLocal + FVector2D(18.f / S, 20.f / S);
        if (Pos.X + BoxEst.X > ViewSz.X - 10.f / S) Pos.X = MouseLocal.X - BoxEst.X - 18.f / S;
        if (Pos.Y + BoxEst.Y > ViewSz.Y - 10.f / S) Pos.Y = MouseLocal.Y - BoxEst.Y - 14.f / S;
        Pos.X = FMath::Clamp(Pos.X, 10.f / S, FMath::Max(10.f / S, ViewSz.X - BoxEst.X - 10.f / S));
        Pos.Y = FMath::Clamp(Pos.Y, 10.f / S, FMath::Max(10.f / S, ViewSz.Y - BoxEst.Y - 10.f / S));
        if (!Pos.Equals(HoverPopupOffset, 0.5f))
        {
            HoverPopupOffset = Pos;
            HoverPopupBox->SetRenderTransform(FSlateRenderTransform(FVector2f(float(Pos.X), float(Pos.Y))));
        }
    }
}

void UColdSteelCookingWidget::NativeTick(const FGeometry& MyGeometry, float InDeltaTime)
{
    Super::NativeTick(MyGeometry, InDeltaTime);
    if (bClosed || !Cooking) return;

    // Continuously track live desktop cursor (matching AlchemyWidget) so raycast & tooltip never lag!
    if (FSlateApplication::IsInitialized() && !HasMouseCapture())
    {
        PointerScreen = FSlateApplication::Get().GetCursorPos();
        bHasPointer = true;
    }

    // Smooth per-frame 60/120fps Right->Left / Left->Right drawer slide animation!
    UpdateDrawerAnimation(MyGeometry, InDeltaTime);

    // Sync camera sub-view & update 3D hover highlight every frame for razor-sharp cursor responsiveness!
    if (WorldView)
    {
        WorldView->SetCuttingBoardView(Cooking->CurrentPhase() == ECookingPhase::ActiveTabletop && Cooking->IsInCuttingBoardMode());
    }
    if (Cooking->CurrentPhase() == ECookingPhase::ActiveTabletop || Cooking->CurrentPhase() == ECookingPhase::Preview)
    {
        UpdateTabletopHover();
    }

    RefreshAccum += InDeltaTime;
    if (RefreshAccum >= 0.05f)
    {
        RefreshAccum = 0.f;
        RefreshUI();
    }
}

FReply UColdSteelCookingWidget::NativeOnMouseMove(const FGeometry& InGeometry, const FPointerEvent& InMouseEvent)
{
    PointerScreen = InMouseEvent.GetScreenSpacePosition();
    bHasPointer = true;
    UpdateTabletopHover();
    return FReply::Unhandled();
}

FReply UColdSteelCookingWidget::NativeOnMouseButtonDown(const FGeometry& InGeometry, const FPointerEvent& InMouseEvent)
{
    PointerScreen = InMouseEvent.GetScreenSpacePosition();
    bHasPointer = true;
    if (!Cooking || IsManualReaderOpen()) return FReply::Unhandled();

    const ECookingPhase Ph = Cooking->CurrentPhase();
    const bool bRight = (InMouseEvent.GetEffectingButton() == EKeys::RightMouseButton);
    const bool bLeft = (InMouseEvent.GetEffectingButton() == EKeys::LeftMouseButton);
    if (!bLeft && !bRight) return FReply::Unhandled();

    // Preview phase: clicking the physical 3D leather Cooking Manual on the oak deck opens the fullscreen 3D reader!
    if (Ph == ECookingPhase::Preview)
    {
        if (bLeft)
        {
            const FCookingTableHit Hit = TraceCurrentPointer();
            if (Hit.Object == ECookingTableObject::Manual)
            {
                OpenCookingManual(Cooking->SelectedRecipeId());
                return FReply::Handled();
            }
        }
        return FReply::Unhandled();
    }
    if (Ph != ECookingPhase::ActiveTabletop) return FReply::Unhandled();

    // Vertical Overhead Cutting-Board Prep Mode:
    // - Right-Click ANYWHERE returns smoothly to main stove tabletop view!
    // - Left-Click on a choppable board ingredient delivers 1 single crisp knife chop (cut-count judgment)!
    if (Cooking->IsInCuttingBoardMode())
    {
        if (bRight)
        {
            Cooking->ExitCuttingBoardMode();
            if (WorldView) WorldView->SetCuttingBoardView(false);
            RefreshUI();
            UpdateTabletopHover();
            return FReply::Handled();
        }
        const FCookingTableHit Hit = TraceCurrentPointer();
        if (Hit.Object == ECookingTableObject::Ingredient)
        {
            Cooking->StrikeChopOnIngredient(Hit.IngredientIndex);
            RefreshUI();
            UpdateTabletopHover();
            return FReply::Handled();
        }
        return FReply::Unhandled();
    }

    const FCookingTableHit Hit = TraceCurrentPointer();
    if (!Hit.IsValid()) return FReply::Unhandled();

    switch (Hit.Object)
    {
    case ECookingTableObject::Knife:
        Cooking->EnterCuttingBoardMode();
        if (WorldView) WorldView->SetCuttingBoardView(true);
        RefreshUI();
        UpdateTabletopHover();
        return FReply::Handled();
    case ECookingTableObject::Ingredient:
        Cooking->AddIngredientUnit(Hit.IngredientIndex, true);
        RefreshUI();
        UpdateTabletopHover();
        return FReply::Handled();
    case ECookingTableObject::Vessel:
        Cooking->TriggerWokToss();
        RefreshUI();
        UpdateTabletopHover();
        return FReply::Handled();
    case ECookingTableObject::HeatLever:
        Cooking->AdjustHeat(bLeft ? 1 : -1);
        RefreshUI();
        UpdateTabletopHover();
        return FReply::Handled();
    case ECookingTableObject::Plate:
        Cooking->RequestPlateDish();
        RefreshUI();
        UpdateTabletopHover();
        return FReply::Handled();
    case ECookingTableObject::Manual:
        if (bLeft) OpenCookingManual(Cooking->SelectedRecipeId());
        return FReply::Handled();
    case ECookingTableObject::Hourglass:
        if (TabletopVisual) TabletopVisual->PlayCue(TEXT("Heat"));
        RefreshUI();
        UpdateTabletopHover();
        return FReply::Handled();
    default:
        return FReply::Unhandled();
    }
}

FReply UColdSteelCookingWidget::NativeOnMouseWheel(const FGeometry& InGeometry, const FPointerEvent& InMouseEvent)
{
    if (Cooking && Cooking->CurrentPhase() == ECookingPhase::ActiveTabletop && !Cooking->IsInCuttingBoardMode() && !IsCursorOverHudCard())
    {
        const float Delta = InMouseEvent.GetWheelDelta();
        if (FMath::Abs(Delta) > 0.01f)
        {
            Cooking->AdjustHeat(Delta > 0.f ? 1 : -1);
            RefreshUI();
            return FReply::Handled();
        }
    }
    return FReply::Unhandled();
}

FReply UColdSteelCookingWidget::NativeOnPreviewKeyDown(const FGeometry& InGeometry, const FKeyEvent& InKeyEvent)
{
    if (HandleCookKey(InKeyEvent.GetKey()))
    {
        return FReply::Handled();
    }
    return Super::NativeOnPreviewKeyDown(InGeometry, InKeyEvent);
}

FReply UColdSteelCookingWidget::OnFilterMethod(int32 FilterIdx)
{
    if (!IsDrawerInputReady()) return FReply::Handled();
    MethodFilter = FMath::Clamp(FilterIdx, 0, 2);
    RebuildRecipeList();
    return FReply::Handled();
}

FReply UColdSteelCookingWidget::OnSelectRecipe(FName RecipeId)
{
    if (!IsDrawerInputReady()) return FReply::Handled();
    if (Cooking && Cooking->SelectRecipe(RecipeId))
    {
        bRecipeListDirty = true;
        LastIngredientsRecipeId = NAME_None;
        RebuildRecipeList();
        RebuildIngredientRows();
        RebuildStepChecklist();
        RefreshUI();
    }
    return FReply::Handled();
}

FReply UColdSteelCookingWidget::OnStartClicked(bool bPractice)
{
    if (!Cooking || bClosingDrawer || bStartingTabletop) return FReply::Handled();
    const ECookingPhase Ph = Cooking->CurrentPhase();
    if (Ph == ECookingPhase::Preview && !IsDrawerInputReady()) return FReply::Handled();
    const FCookingRecipe* R = Cooking->CurrentRecipe();
    if (!R) return FReply::Handled();
    const bool bUsePractice = bPractice || (Ph == ECookingPhase::Complete && Cooking->IsPracticeMode());
    if (!bUsePractice && !Cooking->IsRecipeUnlocked(Model, R->Id))
    {
        FString Reason;
        Cooking->RequestUnlockRecipe(R->Id, Reason);
        bRecipeListDirty = true;
        RebuildRecipeList();
        RefreshUI();
        return FReply::Handled();
    }
    if (!bUsePractice)
    {
        FString Reason;
        if (!Cooking->CanCook(Model, R->Id, Reason))
        {
            RefreshUI();
            return FReply::Handled();
        }
    }
    // From Preview phase with paired Backpack open: glide Backpack + Cooking Drawer off-screen together Left->Right!
    if (Ph == ECookingPhase::Preview && GetBagDrawerProgress() > KINDA_SMALL_NUMBER)
    {
        bStartingTabletop = true;
        bPendingPractice = bUsePractice;
        ShowManagementInventory(false);
        return FReply::Handled();
    }
    if (Cooking->StartCooking(bUsePractice))
    {
        LastAppliedHeat = -1;
        RebuildStepChecklist();
    }
    RefreshUI();
    return FReply::Handled();
}

FReply UColdSteelCookingWidget::OnHeatClicked(int32 Level)
{
    if (Cooking) { Cooking->SetHeatLevel(Level); RefreshUI(); }
    return FReply::Handled();
}

FReply UColdSteelCookingWidget::OnEnterCuttingBoardClicked()
{
    if (Cooking)
    {
        Cooking->EnterCuttingBoardMode();
        if (WorldView) WorldView->SetCuttingBoardView(true);
        RefreshUI();
        UpdateTabletopHover();
    }
    return FReply::Handled();
}

FReply UColdSteelCookingWidget::OnExitCuttingBoardClicked()
{
    if (Cooking)
    {
        Cooking->ExitCuttingBoardMode();
        if (WorldView) WorldView->SetCuttingBoardView(false);
        RefreshUI();
        UpdateTabletopHover();
    }
    return FReply::Handled();
}

FReply UColdSteelCookingWidget::OnTossOrStirClicked()
{
    if (Cooking) { Cooking->TriggerWokToss(); RefreshUI(); }
    return FReply::Handled();
}

FReply UColdSteelCookingWidget::OnPlateClicked()
{
    if (Cooking) { Cooking->RequestPlateDish(); RefreshUI(); }
    return FReply::Handled();
}

FReply UColdSteelCookingWidget::OnBackToPreviewClicked()
{
    if (Cooking)
    {
        Cooking->ResetToPreview();
        if (WorldView) WorldView->SetCuttingBoardView(false);
        DrawerMotion = 0.f;
        bStartingTabletop = false;
        bClosingDrawer = false;
        bRecipeListDirty = true;
        LastIngredientsRecipeId = NAME_None;
        ShowManagementInventory(true);
        RebuildRecipeList();
        RebuildIngredientRows();
        RefreshUI();
    }
    return FReply::Handled();
}

FReply UColdSteelCookingWidget::OnCloseClicked()
{
    if (auto* PC = Cast<AFPSGAMEPlayerController>(GetOwningPlayer()))
        PC->CloseCooking();
    return FReply::Handled();
}

bool UColdSteelCookingWidget::IsManualReaderOpen() const
{
    return ManualReader && ManualReader->IsInViewport()
        && ManualReader->GetVisibility() != ESlateVisibility::Collapsed
        && ManualReader->IsReaderOpen();
}

FReply UColdSteelCookingWidget::OnOpenManualClicked()
{
    if (!Cooking || bClosed || bClosingDrawer) return FReply::Handled();
    OpenCookingManual(Cooking->SelectedRecipeId());
    return FReply::Handled();
}

void UColdSteelCookingWidget::OpenCookingManual(FName InitialRecipeId)
{
    if (!Cooking || bClosed || (GetWorld() && GetWorld()->GetNetMode() == NM_DedicatedServer)) return;
    if (!ManualReader)
    {
        APlayerController* PC = GetOwningPlayer();
        if (!PC) return;
        ManualReader = CreateWidget<UColdSteelCookingBookPreviewWidget>(PC);
        if (!ManualReader) return;
        ManualReader->OnCookRecipeRequested.BindUObject(this, &UColdSteelCookingWidget::OnManualCookRecipeRequested);
        ManualReader->OnReaderClosed.BindUObject(this, &UColdSteelCookingWidget::CloseCookingManual);
        ManualReader->AddToViewport(80);
    }
    if (TabletopVisual) TabletopVisual->SetHoverTarget({}, false);
    if (HoverPopupBox) HoverPopupBox->SetVisibility(EVisibility::Collapsed);
    ManualReader->SetVisibility(ESlateVisibility::Visible);
    ManualReader->Configure(Cooking, Model, InitialRecipeId);
    ManualReader->SetKeyboardFocus();
    RefreshChefCoachBanner();
}

void UColdSteelCookingWidget::CloseCookingManual()
{
    if (ManualReader)
    {
        ManualReader->ReleasePreview(false);
        ManualReader->SetVisibility(ESlateVisibility::Collapsed);
    }
    if (!bClosed) SetKeyboardFocus();
    UpdateTabletopHover();
    RefreshChefCoachBanner();
}

void UColdSteelCookingWidget::OnManualCookRecipeRequested(FName RecipeId)
{
    CloseCookingManual();
    if (!Cooking || RecipeId.IsNone()) return;

    const ECookingPhase Ph = Cooking->CurrentPhase();
    const bool bSwitchingMidCook = (Ph == ECookingPhase::ActiveTabletop && Cooking->SelectedRecipeId() != RecipeId);
    if (bSwitchingMidCook)
    {
        Cooking->ResetToPreview();
        if (WorldView) WorldView->SetCuttingBoardView(false);
    }

    Cooking->SelectRecipe(RecipeId);
    bRecipeListDirty = true;
    LastIngredientsRecipeId = NAME_None;
    RebuildRecipeList();
    RebuildIngredientRows();
    RebuildStepChecklist();
    RebuildCuttingRows();
    RefreshUI();

    FString Reason;
    const bool bReadyNow = Cooking->IsRecipeUnlocked(Model, RecipeId) && Cooking->CanCook(Model, RecipeId, Reason);
    if (bReadyNow && (Cooking->CurrentPhase() == ECookingPhase::Preview || Cooking->CurrentPhase() == ECookingPhase::Complete))
    {
        if (bSwitchingMidCook)
        {
            if (Cooking->StartCooking(false))
            {
                LastAppliedHeat = -1;
                RebuildStepChecklist();
            }
            RefreshUI();
        }
        else
        {
            OnStartClicked(false);
        }
    }
    else if (bSwitchingMidCook)
    {
        DrawerMotion = 0.f;
        ShowManagementInventory(true);
        RefreshUI();
    }
}

void UColdSteelCookingWidget::ReleaseSlateResources(bool bReleaseChildren)
{
    Super::ReleaseSlateResources(bReleaseChildren);
    PreviewDrawerHost.Reset();
    PreviewDrawerOuterBox.Reset();
    PreviewDrawerInnerBox.Reset();
    TabletopHudRoot.Reset();
    CompleteCardRoot.Reset();
    StepCardBox.Reset();
    TempCardBox.Reset();
    BottomBarBox.Reset();
    RecipeListBox.Reset();
    IngredientsHeaderText.Reset();
    IngredientsBox.Reset();
    StepListBox.Reset();
    StepRowBorders.Reset();
    StepRowRails.Reset();
    StepRowTexts.Reset();
    CuttingListBox.Reset();
    CuttingRowNameTexts.Reset();
    CuttingRowCountTexts.Reset();
    CuttingRowStateTexts.Reset();
    HoverPopupBox.Reset();
    TempMeter.Reset();
    IconBrushes.Reset();
}
