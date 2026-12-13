#include "STownEnergyRoster.h"
#include "STownEnergyRosterStyle.h"
#include "../NPC/ChapelDialogueComponent.h"
#include "../WorldGeneration/ChapelShrine.h"
#include "../WorldGeneration/TownEnergy.h"
#include "../WorldGeneration/VillageDefenseSection.h"
#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "Rendering/DrawElements.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/SOverlay.h"

namespace TownSurvey
{
    constexpr float Fov = 58.f;
    FBox ModelBounds(const AVillageDefenseSection& Device)
    {
        // Exclude trigger volumes, light attenuation radii and particle bounds.
        FBox Box(ForceInit);
        TInlineComponentArray<UStaticMeshComponent*> Parts;
        Device.GetComponents(Parts);
        for (const auto* Part : Parts)
            if (Part && Part->IsRegistered() && Part->IsVisible() && Part->GetStaticMesh())
                Box += Part->Bounds.GetBox();
        return Box;
    }
    FVector Corner(const FBox& Box, int32 Mask)
    {
        return { Mask & 1 ? Box.Max.X : Box.Min.X, Mask & 2 ? Box.Max.Y : Box.Min.Y, Mask & 4 ? Box.Max.Z : Box.Min.Z };
    }
}

STownEnergyRoster::~STownEnergyRoster()
{
    EndSurvey();
}

bool STownEnergyRoster::BeginSurvey(int32 Index)
{
    if (!Grid.Rows.IsValidIndex(Index) || !Talk.IsValid()) return false;
    auto* PC = Cast<APlayerController>(Talk->GetOwner());
    auto* Core = Talk->EnergySpeaker();
    if (!PC || !PC->IsLocalController() || !PC->PlayerCameraManager || !PC->GetPawn() ||
        !Core || Core->Grid.Revision != Grid.Revision || !PC->GetWorld() || PC->GetWorld()->bIsTearingDown) return false;
    auto* Device = Core->FindPowerDevice(Grid.Rows[Index].Id);
    if (!Device) return false;
    const FBox Box = TownSurvey::ModelBounds(*Device);
    if (!Box.IsValid || Box.GetExtent().IsNearlyZero()) return false;
    if (!SurveyCamera.IsValid())
    {
        // Same local view-target pattern as VillageBuildCamera. The existing
        // conversation retains ownership of the cursor, pawn and input locks.
        FActorSpawnParameters Spawn;
        Spawn.ObjectFlags |= RF_Transient;
        Spawn.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
        auto* Camera = PC->GetWorld()->SpawnActor<ACameraActor>(ACameraActor::StaticClass(), FTransform::Identity, Spawn);
        if (!Camera) return false;
        Camera->GetCameraComponent()->SetFieldOfView(TownSurvey::Fov);
        Camera->GetCameraComponent()->bConstrainAspectRatio = false;
        SurveyController = PC;
        SurveyPawn = PC->GetPawn();
        PriorView = PC->GetViewTarget();
        SurveyCamera = Camera;
    }
    else if (PC != SurveyController.Get() || PC->GetViewTarget() != SurveyCamera.Get()) return false;
    SurveyTarget = Device;
    SurveyBounds = Box;
    SurveyFocus = Box.GetCenter();
    ZoomSteps = 0;
    FrameSurvey();
    return true;
}

bool STownEnergyRoster::SurveyValid() const
{
    const auto* PC = SurveyController.Get();
    const auto* Device = SurveyTarget.Get();
    return PC && PC->PlayerCameraManager && SurveyCamera.IsValid() && PC->GetViewTarget() == SurveyCamera.Get() &&
        SurveyPawn.IsValid() && PC->GetPawn() == SurveyPawn.Get() && Device && Device->GetHealth() > 0.f &&
        !Device->IsActorBeingDestroyed() && !Device->ActorHasTag(TEXT("VoxelDetached")) &&
        Grid.Rows.IsValidIndex(Selected) && TownEnergy::CircuitId(Device) == Grid.Rows[Selected].Id;
}

void STownEnergyRoster::FrameSurvey()
{
    auto* Camera = SurveyCamera.Get();
    auto* PC = SurveyController.Get();
    auto* Device = SurveyTarget.Get();
    const auto* Core = Talk.IsValid() ? Talk->EnergySpeaker() : nullptr;
    if (!Camera || !PC || !PC->PlayerCameraManager || !Device || !Core) return;
    PC->GetViewportSize(SurveyViewport.X, SurveyViewport.Y);
    const double Aspect = SurveyViewport.Y > 0 ? double(SurveyViewport.X) / SurveyViewport.Y : 16. / 9.;
    const double TanX = FMath::Tan(FMath::DegreesToRadians(double(TownSurvey::Fov) * .5));
    const double TanY = TanX / FMath::Max(1., Aspect);
    const double Yaw = (SurveyFocus - Core->GetActorLocation()).Rotation().Yaw;
    // Prefer a steep view looking out from town. Test alternative directions
    // only on a focus or zoom change, never on a per-frame timer.
    const FRotator Views[] = { {-69., Yaw, 0.}, {-74., Yaw + 80., 0.}, {-74., Yaw - 80., 0.}, {-79., Yaw + 180., 0.}, {-89., Yaw, 0.} };
    FCollisionQueryParams SightQuery(SCENE_QUERY_STAT(TownEnergySurvey), false, Device);
    SightQuery.AddIgnoredActor(PC->GetPawn());
    double Best = -1.;
    for (const FRotator& View : Views)
    {
        double Distance = 490.;
        for (int32 I = 0; I < 8; ++I)
        {
            const FVector Local = View.UnrotateVector(TownSurvey::Corner(SurveyBounds, I) - SurveyFocus);
            Distance = FMath::Max(Distance, FMath::Max(FMath::Abs(Local.Y) / (.48 * TanX),
                FMath::Abs(Local.Z) / (.45 * TanY)) - Local.X);
        }
        const double Range = Distance * FMath::Pow(1.18, -ZoomSteps);
        FHitResult Hit;
        const FVector Eye = SurveyFocus - View.Vector() * Range;
        const bool Blocked = PC->GetWorld()->LineTraceSingleByChannel(Hit, Eye, SurveyFocus, ECC_Visibility, SightQuery);
        const double Score = Blocked ? double(Hit.Time) : 2.;
        if (Score > Best) { Best = Score; SurveyAngle = View; SurveyRange = Range; }
        if (!Blocked) break;
    }
    Camera->SetActorLocationAndRotation(SurveyFocus - SurveyAngle.Vector() * SurveyRange, SurveyAngle);
    if (PC->GetViewTarget() != Camera) PC->SetViewTarget(Camera);
    PC->PlayerCameraManager->SetGameCameraCutThisFrame();
    PC->PlayerCameraManager->UpdateCamera(0.f);

    // Cache a normalized screen rectangle from the real camera projection.
    SurveyFrame = FBox2D(ForceInit);
    if (SurveyViewport.X > 0 && SurveyViewport.Y > 0)
    {
        for (int32 I = 0; I < 8; ++I)
        {
            FVector2D Pixel;
            if (PC->ProjectWorldLocationToScreen(TownSurvey::Corner(SurveyBounds, I), Pixel, true))
                SurveyFrame += FVector2D(Pixel.X / SurveyViewport.X, Pixel.Y / SurveyViewport.Y);
        }
    }
    Invalidate(EInvalidateWidgetReason::Paint);
}

void STownEnergyRoster::EndSurvey()
{
    auto* Camera = SurveyCamera.Get();
    auto* PC = SurveyController.Get();
    if (Camera && Camera->GetWorld() && !Camera->GetWorld()->bIsTearingDown)
    {
        // Never override another camera that has already taken over (death,
        // travel or a change of possession).
        if (PC && PC->GetViewTarget() == Camera)
        {
            AActor* View = PriorView.Get();
            if (!View || View->IsActorBeingDestroyed() || PC->GetPawn() != SurveyPawn.Get()) View = PC->GetPawn();
            PC->SetViewTarget(View ? View : PC);
            if (PC->PlayerCameraManager)
            {
                PC->PlayerCameraManager->SetGameCameraCutThisFrame();
                PC->PlayerCameraManager->UpdateCamera(0.f);
            }
        }
        Camera->Destroy();
    }
    SurveyCamera.Reset();
    SurveyController.Reset();
    SurveyPawn.Reset();
    PriorView.Reset();
    SurveyTarget.Reset();
    SurveyFrame = FBox2D(ForceInit);
    if (Popup == EPopup::Survey) Popup = EPopup::None;
}

FReply STownEnergyRoster::OnMouseWheel(const FGeometry& Geometry, const FPointerEvent& Event)
{
    if (Popup != EPopup::Survey) return SCompoundWidget::OnMouseWheel(Geometry, Event);
    const int32 Steps = FMath::Clamp(ZoomSteps + FMath::Sign(FMath::RoundToInt(Event.GetWheelDelta())), -5, 2);
    if (Steps != ZoomSteps && SurveyValid()) { ZoomSteps = Steps; FrameSurvey(); }
    return FReply::Handled();
}

int32 STownEnergyRoster::OnPaint(const FPaintArgs& Args, const FGeometry& Geometry, const FSlateRect& Clip,
    FSlateWindowElementList& Elements, int32 Layer, const FWidgetStyle& Style, bool ParentEnabled) const
{
    const int32 Top = SCompoundWidget::OnPaint(Args, Geometry, Clip, Elements, Layer, Style, ParentEnabled);
    if (Popup != EPopup::Survey || !SurveyFrame.bIsValid || !Grid.Rows.IsValidIndex(Selected)) return Top;
    const FVector2D Size = Geometry.GetLocalSize();
    const FVector2D Low = SurveyFrame.Min * Size - FVector2D(12.0, 12.0);
    const FVector2D High = SurveyFrame.Max * Size + FVector2D(12.0, 12.0);
    const FLinearColor Tone = Tint(Selected);
    for (int32 I = 0; I < 4; ++I)
    {
        const float SX = (I & 1) ? -1.f : 1.f;
        const float SY = (I & 2) ? -1.f : 1.f;
        const FVector2f P(float(I & 1 ? High.X : Low.X), float(I & 2 ? High.Y : Low.Y));
        TArray<FVector2f> Outer = { P + FVector2f(SX * 22.f, 0.f), P, P + FVector2f(0.f, SY * 22.f) };
        FSlateDrawElement::MakeLines(Elements, Top + 1, Geometry.ToPaintGeometry(), Outer,
            ESlateDrawEffect::None, FLinearColor(0.f, 0.f, 0.f, 0.78f), true, 4.5f);
        FSlateDrawElement::MakeLines(Elements, Top + 2, Geometry.ToPaintGeometry(), MoveTemp(Outer),
            ESlateDrawEffect::None, Tone, true, 2.f);
        // Subtle inner secondary corner tick
        const FVector2f Q = P + FVector2f(SX * 5.f, SY * 5.f);
        TArray<FVector2f> Inner = { Q + FVector2f(SX * 8.f, 0.f), Q, Q + FVector2f(0.f, SY * 8.f) };
        FSlateDrawElement::MakeLines(Elements, Top + 2, Geometry.ToPaintGeometry(), MoveTemp(Inner),
            ESlateDrawEffect::None, FLinearColor(Tone.R, Tone.G, Tone.B, 0.55f), true, 1.f);
    }
    return Top + 2;
}

TSharedRef<SWidget> STownEnergyRoster::SurveyControls()
{
    using namespace TownRoster;
    if (!Grid.Rows.IsValidIndex(Selected)) return SNullWidget::NullWidget;
    const auto& Row = Grid.Rows[Selected];
    const int32 Cost = Units[SafeGroup(Row.Group)];
    const int32 Avail = Grid.bOffline ? 0 : Grid.Available();
    const int32 Used = Grid.bOffline ? 0 : FMath::Max(0, Avail - Free);
    const bool bOn = !Grid.bOffline && Draft.Feeds[Selected] == Supplied;
    const FString StateText = Changed(Selected) ? Status(Selected) + TEXT(" · 未应用") : Status(Selected);
    const FSlateBrush* PillBg = Grid.bOffline ? &Paper().DangerPill
        : bOn ? &Paper().OkPill
        : Draft.Feeds[Selected] == Disabled ? &Paper().MutedPill : &Paper().WarnPill;
    const auto ChromeAccent = Grid.bOffline ? ColdSteelNpcDialogueTheme::EDialogueAccent::Crimson
                                            : ColdSteelNpcDialogueTheme::EDialogueAccent::Gold;

    auto TopContent = SNew(SBox).Padding(FMargin(16.f, 9.f, 12.f, 9.f))
    [
        SNew(SHorizontalBox)
        + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0.f, 0.f, 9.f, 0.f)
        [SNew(SBox).WidthOverride(3.f).HeightOverride(18.f)[Rule(Grid.bOffline ? Danger : HUDGold)]]
        + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)[Label(BaseTitle(Row), 16.f, TextPrimary, true)]
        + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(6.f, 0.f, 12.f, 0.f)
        [MonoLabel(SerialText(Row), 14.f, HUDGoldLight, true)]
        + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0.f, 0.f, 10.f, 0.f)
        [
            SNew(SBorder).BorderImage(&Paper().MutedPill).Padding(FMargin(7.f, 2.f))
            [Label(Sides[SafeSide(Row.Side)], 12.f, TextSecondary, true)]
        ]
        + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0.f, 0.f, 12.f, 0.f)
        [MonoLabel(Coords(Row), 13.f, TextSecondary, false)]
        + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0.f, 0.f, 12.f, 0.f)
        [StatusPill(StateText, PillBg, Tint(Selected))]
        + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0.f, 0.f, 12.f, 0.f)[VSep(16.f)]
        + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0.f, 0.f, 16.f, 0.f)
        [MonoLabel(TEXT("可分配 ") + Points(Free), 13.5f, Grid.bOffline ? Danger : HUDGoldLight, true)]
        + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
        [Button(TEXT("返回名册"), [this] { Back(); }, !Busy(), false, TEXT("Esc"), false, 30.f)]
    ];

    const FString RightMeta = Dirty()
        ? FString::Printf(TEXT("本次已调整 %d 台 · 可直接应用"), DeltaCount)
        : TEXT("滚轮缩放 · ←/→ 切换设施 · Space 切换供电");

    auto BottomContent = SNew(SBox).WidthOverride(712.f).Padding(FMargin(16.f, 11.f))
    [
        SNew(SVerticalBox)
        + SVerticalBox::Slot().AutoHeight()
        [
            Pair(
                MonoLabel(FString::Printf(TEXT("单耗 %d 点  ·  城防已用 %d / %d 点"), Cost, Used, Avail),
                    13.f, TextPrimary, true),
                Label(RightMeta, 12.f, Dirty() ? HUDGoldLight : TextSecondary, Dirty()))
        ]
        + SVerticalBox::Slot().AutoHeight().Padding(0.f, 9.f, 0.f, 7.f)
        [
            SNew(SHorizontalBox)
            + SHorizontalBox::Slot().AutoWidth()[Button(TEXT("← 上一台"), [this] { Cycle(-1); }, Order.Num() > 1 && !Busy())]
            + SHorizontalBox::Slot().FillWidth(1.f).Padding(8.f, 0.f)[Action(Selected)]
            + SHorizontalBox::Slot().AutoWidth()[Button(TEXT("下一台 →"), [this] { Cycle(1); }, Order.Num() > 1 && !Busy())]
            + SHorizontalBox::Slot().AutoWidth().Padding(8.f, 0.f, 0.f, 0.f)
            [
                Button(TEXT("应用分配"), [this] { Apply(false); },
                    Editable() && Dirty() && Free >= 0, true, TEXT("Ctrl+Enter"))
            ]
        ]
        + SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center)
        [
            Label(!Notice.IsEmpty() ? Notice : TEXT("可在实景俯视下直接切换供电并点击「应用分配」立即生效"),
                12.f, !Notice.IsEmpty() ? (bWarning ? Danger : HUDGoldLight) : TextTertiary, !Notice.IsEmpty())
        ]
    ];

    return SNew(SOverlay)
        + SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Top).Padding(0.f, 10.f)
        [ColdSteelNpcDialogueTheme::MakeCardChrome(TopContent, ChromeAccent)]
        + SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Bottom).Padding(0.f, 10.f)
        [ColdSteelNpcDialogueTheme::MakeCardChrome(BottomContent, ChromeAccent)];
}
