#include "StaffIlluminationProfile.h"
#include "../../Dungeons/DungeonRoomSubsystem.h"
#include "../../FPSWeatherManager.h"
#include "CollisionQueryParams.h"
#include "Components/PointLightComponent.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/Pawn.h"
#include "HAL/IConsoleManager.h"

namespace
{
int32 GPlayerLightDayOutdoorSoften = 1;
FAutoConsoleVariableRef CVarPlayerLightDayOutdoorSoften(
    TEXT("fps.PlayerLight.DayOutdoorSoften"),
    GPlayerLightDayOutdoorSoften,
    TEXT("1 = gently lower InverseExposureBlend on player handheld torch & staff G-light under open sunny daytime skies (preserves full brightness indoors/dungeons/rain/night), 0 = constant."),
    ECVF_Default);

struct FWorldWeatherCache
{
    TWeakObjectPtr<AFPSWeatherManager> Manager;
    double NextLookupAt = -1.0;
};

TMap<TWeakObjectPtr<UPointLightComponent>, double> GPlayerLightNextSampleAt;
TMap<TWeakObjectPtr<UWorld>, FWorldWeatherCache> GWorldWeatherCaches;

AFPSWeatherManager* ResolveCachedWeather(UWorld* World)
{
    if (!World) return nullptr;
    if (GWorldWeatherCaches.Num() > 8)
    {
        for (auto It = GWorldWeatherCaches.CreateIterator(); It; ++It)
        {
            if (!It.Key().IsValid()) It.RemoveCurrent();
        }
    }
    FWorldWeatherCache& Entry = GWorldWeatherCaches.FindOrAdd(World);
    if (Entry.Manager.IsValid())
    {
        return Entry.Manager.Get();
    }
    const double Now = World->GetTimeSeconds();
    if (Now < Entry.NextLookupAt)
    {
        return nullptr;
    }
    Entry.NextLookupAt = Now + 2.0;
    for (TActorIterator<AFPSWeatherManager> It(World); It; ++It)
    {
        Entry.Manager = *It;
        break;
    }
    return Entry.Manager.Get();
}

bool IsNaturalPlayerLightFalloff()
{
    static const IConsoleVariable* CVar = IConsoleManager::Get().FindConsoleVariable(TEXT("fps.Hills.NaturalLightFalloff"));
    return !CVar || CVar->GetInt() != 0;
}
}

FLinearColor UStaffIlluminationProfile::GlowTint()
{
    return FLinearColor(1.f, .94f, .84f);
}

void UStaffIlluminationProfile::ApplyToPointLight(UPointLightComponent* Light, float Level)
{
    if (!Light) return;
    const bool bNatural = IsNaturalPlayerLightFalloff();
    Light->SetUseInverseSquaredFalloff(false);
    Light->SetIntensityUnits(ELightUnits::Unitless);
    Light->SetLightFalloffExponent(bNatural ? FalloffExponent : 3.6f);
    Light->SetInverseExposureBlend(0.80f);
    Light->SetAttenuationRadius(bNatural ? RadiusCm : 1600.f);
    Light->SetSourceRadius(bNatural ? SourceRadiusCm : 16.f);
    Light->SetSoftSourceRadius(bNatural ? SoftSourceRadiusCm : 30.f);
    Light->SetSourceLength(0.f);
    Light->SetSpecularScale(SpecularScale);
    Light->SetCastShadows(true);
    Light->SetVolumetricScatteringIntensity(.018f);
    Light->SetUseTemperature(false);
    Light->SetLightColor(GlowTint());
    Light->SetMaxDrawDistance(bNatural ? 4400.f : 5600.f);
    Light->SetMaxDistanceFadeRange(bNatural ? 950.f : 1200.f);
    SetLevel(Light, Level);
}

void UStaffIlluminationProfile::SetLevel(UPointLightComponent* Light, float Level)
{
    if (!Light) return;
    const bool bNatural = IsNaturalPlayerLightFalloff();
    const float ActiveIntensity = bNatural ? FullIntensity : 4.4f;
    const float TargetFalloff = bNatural ? FalloffExponent : 3.6f;
    const float TargetRadius = bNatural ? RadiusCm : 1600.f;
    const float TargetMaxDraw = bNatural ? 4400.f : 5600.f;
    if (FMath::Abs(Light->LightFalloffExponent - TargetFalloff) > 0.05f)
    {
        Light->SetLightFalloffExponent(TargetFalloff);
    }
    if (FMath::Abs(Light->AttenuationRadius - TargetRadius) > 5.0f)
    {
        Light->SetAttenuationRadius(TargetRadius);
    }
    if (FMath::Abs(Light->MaxDrawDistance - TargetMaxDraw) > 10.0f)
    {
        Light->SetMaxDrawDistance(TargetMaxDraw);
        Light->SetMaxDistanceFadeRange(bNatural ? 950.f : 1200.f);
    }
    Light->SetIntensity(ActiveIntensity * FMath::Clamp(Level, 0.f, 1.f));
}

void UStaffIlluminationProfile::SyncLiveFalloff(UPointLightComponent* Light, float CurrentLevel)
{
    if (!Light || CurrentLevel <= 0.f) return;
    const bool bNatural = IsNaturalPlayerLightFalloff();
    const float TargetFalloff = bNatural ? FalloffExponent : 3.6f;
    if (FMath::Abs(Light->LightFalloffExponent - TargetFalloff) > 0.05f)
    {
        SetLevel(Light, CurrentLevel);
    }
}

void UStaffIlluminationProfile::UpdateOutdoorDaytimeExposure(
    UPointLightComponent* Light, float NightOrIndoorInvExp, float SunnyOutdoorInvExp)
{
    if (!Light || !Light->IsVisible()) return;
    UWorld* World = Light->GetWorld();
    if (!World || World->GetNetMode() == NM_DedicatedServer) return;

    const double Now = World->GetTimeSeconds();
    if (const double* NextAt = GPlayerLightNextSampleAt.Find(Light))
    {
        if (Now < *NextAt) return;
    }
    if (GPlayerLightNextSampleAt.Num() > 32)
    {
        for (auto It = GPlayerLightNextSampleAt.CreateIterator(); It; ++It)
        {
            if (!It.Key().IsValid()) It.RemoveCurrent();
        }
    }
    GPlayerLightNextSampleAt.Add(Light, Now + 0.5);

    float SunnyOutdoor = 0.0f;
    if (GPlayerLightDayOutdoorSoften != 0)
    {
        const AActor* Owner = Light->GetOwner();
        const bool bDungeon = Owner && (UDungeonRoomSubsystem::IsDungeonPawn(Cast<APawn>(Owner))
            || UDungeonRoomSubsystem::IsDungeonActor(Owner));
        if (!bDungeon)
        {
            if (const AFPSWeatherManager* WM = ResolveCachedWeather(World))
            {
                const float Hour = FMath::Frac(WM->NormalizedDayTime) * 24.0f;
                const float PureDay = FMath::SmoothStep(6.0f, 8.0f, Hour)
                    * (1.0f - FMath::SmoothStep(16.0f, 18.0f, Hour));
                if (PureDay > 0.01f)
                {
                    const float Rain = WM->GetEffectiveRainIntensity();
                    const float Cloudy = (WM->CurrentState == EFPSWeatherState::Cloudy) ? 0.35f : 0.0f;
                    const float ClearSky = 1.0f - FMath::Clamp(FMath::Max(Rain * 0.75f, Cloudy), 0.0f, 0.85f);
                    const FVector Start = Light->GetComponentLocation();
                    FCollisionQueryParams Params(SCENE_QUERY_STAT(PlayerLightSkyCheck), false, Owner);
                    const bool bUnderRoof = World->LineTraceTestByChannel(
                        Start, Start + FVector(0.0, 0.0, 1200.0), ECC_Visibility, Params);
                    if (!bUnderRoof)
                    {
                        SunnyOutdoor = PureDay * ClearSky;
                    }
                }
            }
        }
    }

    const float TargetInvExp = FMath::Lerp(NightOrIndoorInvExp, SunnyOutdoorInvExp, SunnyOutdoor);
    if (FMath::Abs(Light->InverseExposureBlend - TargetInvExp) > 0.02f)
    {
        Light->SetInverseExposureBlend(TargetInvExp);
    }
}
