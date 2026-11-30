#include "BuildingDaylight.h"
#include "../FPSWeatherManager.h"
#include "Components/BoxComponent.h"
#include "Components/PostProcessComponent.h"
#include "Components/SceneComponent.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "HAL/IConsoleManager.h"
#include "SceneView.h"

namespace
{
// Applied during view composition, including rooms serialized with the old
// per-building settings. No map reauthoring or extra lights are required.
TAutoConsoleVariable<float> CVarInteriorVisionExposureBoost(
    TEXT("fps.InteriorVision.ExposureBoost"), .4f,
    TEXT("Additional daylight-only exposure compensation inside authored rooms, in stops."));
TAutoConsoleVariable<float> CVarInteriorVisionDarkAdaptationBoost(
    TEXT("fps.InteriorVision.DarkAdaptationBoost"), .5f,
    TEXT("Additional dark-adaptation range inside authored rooms, in stops."));
TAutoConsoleVariable<int32> CVarInteriorVisionNightSmoothTransition(
    TEXT("fps.InteriorVision.NightSmoothTransition"), 1,
    TEXT("1 = smooth eye-adaptation & bilateral local exposure when stepping between lit interiors and dark night streets (default), 0 = disable."));
TAutoConsoleVariable<int32> CVarInteriorVisionDaylightRebalance(
    TEXT("fps.InteriorVision.DaylightRebalance"), 1,
    TEXT("1 = rebalance daytime interior exposure compensation & bilateral highlights so sunlit windows do not blow out alongside lit indoor fixtures (default), 0 = legacy unlit-era boost."));
}

ABuildingDaylight::ABuildingDaylight()
{
    PrimaryActorTick.bCanEverTick = true;
    PrimaryActorTick.TickInterval = .25f;
    PrimaryActorTick.bAllowTickOnDedicatedServer = false;
    SetRootComponent(CreateDefaultSubobject<USceneComponent>(TEXT("Room")));
    RoomBounds = CreateDefaultSubobject<UBoxComponent>(TEXT("InteriorBounds"));
    RoomBounds->SetupAttachment(RootComponent);
    RoomBounds->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    RoomBounds->SetGenerateOverlapEvents(false);
    RoomBounds->SetCanEverAffectNavigation(false);
    Vision = CreateDefaultSubobject<UPostProcessComponent>(TEXT("InteriorVision"));
    Vision->SetupAttachment(RoomBounds);
    // The blendable performs the exact oriented room containment and feathering.
    // Do not depend on a NoCollision box providing a valid Chaos volume query.
    Vision->bUnbound = true;
    Vision->BlendRadius = 0.f;
    Vision->Priority = 100.f;
}

void ABuildingDaylight::UpdateBounds()
{
    RoomBounds->SetRelativeLocation((RoomMinimum + RoomMaximum) * .5);
    RoomBounds->SetBoxExtent((RoomMaximum - RoomMinimum).GetAbs() * .5, false);
}

void ABuildingDaylight::OnConstruction(const FTransform& Transform)
{
    Super::OnConstruction(Transform);
    UpdateBounds();
}

void ABuildingDaylight::BindWeather()
{
    if (Weather.IsValid() || GetWorld()->GetTimeSeconds() < NextWeatherSearch) return;
    NextWeatherSearch = GetWorld()->GetTimeSeconds() + 2.;
    for (TActorIterator<AFPSWeatherManager> It(GetWorld()); It; ++It)
    {
        Weather = *It;
        break;
    }
}

void ABuildingDaylight::BeginPlay()
{
    Super::BeginPlay();
    UpdateBounds();
    if (GetNetMode() == NM_DedicatedServer)
    {
        Vision->bEnabled = false;
        SetActorTickEnabled(false);
        return;
    }
    // Existing serialized house components may still have the old bounded flag.
    Vision->bUnbound = true;
    Vision->Settings.WeightedBlendables.Array.Add(FWeightedBlendable(1.f, this));
    Tick(.25f);
}

void ABuildingDaylight::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);
    if (!bFollowDaylight)
    {
        DaylightStrength = 1.f;
        return;
    }
    BindWeather();
    const float Clock = Weather.IsValid() ? Weather->NormalizedDayTime : .5f;
    DaylightStrength = FMath::SmoothStep(-.11f, .34f, FMath::Sin((Clock - .25f) * 2.f * PI));
}

void ABuildingDaylight::OverrideBlendableSettings(FSceneView& View, float Weight) const
{
    if (View.bIsSceneCapture) return;
    const bool bNightSmooth = CVarInteriorVisionNightSmoothTransition.GetValueOnGameThread() != 0;
    if (DaylightStrength <= 0.f && !bNightSmooth) return;
    const FTransform Placement = GetActorTransform();
    const FVector Eye = Placement.InverseTransformPosition(View.ViewMatrices.GetViewOrigin());
    if (!FBox(RoomMinimum, RoomMaximum).IsInsideOrOn(Eye)) return;
    const FVector Scale = Placement.GetScale3D().GetAbs();
    const double Depth = FMath::Min(
        FMath::Min(Eye.X - RoomMinimum.X, RoomMaximum.X - Eye.X) * Scale.X,
        FMath::Min(Eye.Y - RoomMinimum.Y, RoomMaximum.Y - Eye.Y) * Scale.Y);
    const bool bDayRebalance = CVarInteriorVisionDaylightRebalance.GetValueOnGameThread() != 0;
    const float EffEntranceCm = bDayRebalance ? FMath::Max(EntranceTransitionCm, 125.f) : EntranceTransitionCm;
    const float BaseWeight = FMath::Clamp(Weight, 0.f, 1.f)
        * FMath::SmoothStep(0.f, EffEntranceCm, float(Depth));
    if (BaseWeight <= KINDA_SMALL_NUMBER) return;

    auto& S = View.FinalPostProcessSettings;
    const float DayAlpha = BaseWeight * FMath::Clamp(DaylightStrength, 0.f, 1.f);
    if (DayAlpha > KINDA_SMALL_NUMBER)
    {
        // Compose with the sky/weather's current exposure, independently for each view.
        // Widen dark adaptation only; retain the outdoor bright limit and colour grading.
        const auto* Range = IConsoleManager::Get().FindConsoleVariable(TEXT("r.DefaultFeature.AutoExposure.ExtendDefaultLuminanceRange"));
        const float RawStops = AdditionalDarkAdaptationStops
            + FMath::Clamp(CVarInteriorVisionDarkAdaptationBoost.GetValueOnGameThread(), 0.f, 2.f);
        const float RawComp = ExposureCompensation
            + FMath::Clamp(CVarInteriorVisionExposureBoost.GetValueOnGameThread(), 0.f, 2.f);
        // Illuminated interiors no longer need +1.7..+2.4 EV unlit-era exposure lift; compress into
        // +0.42..+0.98 EV with bilateral highlight protection so deep rooms stay clear & sunlit windows never clip.
        const float Stops = (bDayRebalance ? RawStops * 0.65f : RawStops) * DayAlpha;
        const float Comp = (bDayRebalance ? FMath::Clamp(0.32f + 0.30f * RawComp, 0.42f, 0.98f) : RawComp) * DayAlpha;
        S.AutoExposureMethod = AEM_Histogram;
        S.AutoExposureMinBrightness = Range && Range->GetInt() != 0
            ? FMath::Max(-10.f, S.AutoExposureMinBrightness - Stops)
            : FMath::Max(.0001f, S.AutoExposureMinBrightness / FMath::Exp2(Stops));
        S.AutoExposureBias += Comp;
        // Meter room midtones while letting sunlit windows participate so exterior streets never clip solid white.
        S.AutoExposureLowPercent = FMath::Lerp(S.AutoExposureLowPercent, bDayRebalance ? 40.f : 35.f, DayAlpha);
        S.AutoExposureHighPercent = FMath::Lerp(S.AutoExposureHighPercent, bDayRebalance ? 88.f : 80.f, DayAlpha);
        S.AutoExposureSpeedUp = FMath::Lerp(S.AutoExposureSpeedUp, bDayRebalance ? 4.5f : 6.f, DayAlpha);
        S.AutoExposureSpeedDown = FMath::Lerp(S.AutoExposureSpeedDown, bDayRebalance ? 2.2f : 2.f, DayAlpha);
        S.LocalExposureMethod = ELocalExposureMethod::Bilateral;
        S.LocalExposureShadowContrastScale = FMath::Lerp(S.LocalExposureShadowContrastScale,
            bDayRebalance ? 0.72f : FMath::Clamp(ShadowContrast - .1f, .4f, 1.f), DayAlpha);
        S.LocalExposureHighlightContrastScale = FMath::Lerp(S.LocalExposureHighlightContrastScale,
            bDayRebalance ? 0.65f : FMath::Clamp(HighlightContrast - .1f, .4f, 1.f), DayAlpha);
    }

    const float NightAlpha = bNightSmooth ? BaseWeight * (1.f - FMath::Clamp(DaylightStrength, 0.f, 1.f)) : 0.f;
    if (NightAlpha > KINDA_SMALL_NUMBER)
    {
        // Smooth night interior/exterior adaptation & highlight-preserving bilateral local exposure.
        S.AutoExposureMethod = AEM_Histogram;
        S.AutoExposureSpeedUp = FMath::Lerp(S.AutoExposureSpeedUp, 4.5f, NightAlpha);
        S.AutoExposureSpeedDown = FMath::Lerp(S.AutoExposureSpeedDown, 2.2f, NightAlpha);
        S.LocalExposureMethod = ELocalExposureMethod::Bilateral;
        S.LocalExposureHighlightContrastScale = FMath::Lerp(S.LocalExposureHighlightContrastScale, 0.62f, NightAlpha);
        S.LocalExposureShadowContrastScale = FMath::Lerp(S.LocalExposureShadowContrastScale, 0.88f, NightAlpha);
    }
}

void ABuildingDaylight::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
    Vision->Settings.WeightedBlendables.Array.RemoveAll([this](const FWeightedBlendable& Item)
        { return Item.Object == this; });
    Vision->bEnabled = false;
    Super::EndPlay(EndPlayReason);
}
