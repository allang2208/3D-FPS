#pragma once

#include "Kismet/BlueprintFunctionLibrary.h"
#include "StaffIlluminationProfile.generated.h"

class UPointLightComponent;

/** The apprentice staff's G light: natural distance-attenuated 1250 cm illumination shared by 1P and 3P/MP. */
UCLASS()
class FPSGAME_API UStaffIlluminationProfile : public UBlueprintFunctionLibrary
{
    GENERATED_BODY()

public:
    static constexpr float FullIntensity = 4.85f;
    static constexpr float FullLumens = FullIntensity;
    static constexpr float RadiusCm = 1250.f;
    static constexpr float FalloffExponent = 7.0f;
    static constexpr float SourceRadiusCm = 14.f;
    static constexpr float SoftSourceRadiusCm = 26.f;
    static constexpr float SpecularScale = 0.24f;
    static constexpr float EmissionStrength = 1.9f;
    UFUNCTION(BlueprintPure, Category="Lighting|Staff")
    static FLinearColor GlowTint();
    UFUNCTION(BlueprintPure, Category="Lighting|Staff")
    static float GetEmissionStrength() { return EmissionStrength; }
    UFUNCTION(BlueprintCallable, Category="Lighting|Staff")
    static void ApplyToPointLight(UPointLightComponent* Light, float Level = 1.f);
    UFUNCTION(BlueprintCallable, Category="Lighting|Staff")
    static void SetLevel(UPointLightComponent* Light, float Level);
    /** Throttled (0.5 s) outdoor sunny-daytime convergence for player torch & staff lights; preserves full exposure indoors/dungeons/night. */
    static void UpdateOutdoorDaytimeExposure(UPointLightComponent* Light, float NightOrIndoorInvExp, float SunnyOutdoorInvExp);
    /** Syncs live staff light falloff/radius/intensity when fps.Hills.NaturalLightFalloff is toggled while already lit. */
    static void SyncLiveFalloff(UPointLightComponent* Light, float CurrentLevel);
};
