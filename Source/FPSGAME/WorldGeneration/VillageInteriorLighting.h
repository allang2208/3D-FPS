#pragma once

#include "Components/ActorComponent.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "VillageInteriorLighting.generated.h"

class AActor;
class UPointLightComponent;

UENUM()
enum class EOutpostCompoundKind : uint8
{
    LumberMill,
    QuarryCamp,
    QuarryCavernEntrance,
    WitchHut,
    WitchHutFootpath,
    HunterLodge,
    HunterLodgeTrail,
};

/** Lightweight ~13 Hz organic ember/hearth flicker driver (distance-gated < 28 m, 0 cost on server or far away). */
UCLASS(ClassGroup=WorldGeneration)
class FPSGAME_API UVillageHearthFlickerComponent : public UActorComponent
{
    GENERATED_BODY()

public:
    UVillageHearthFlickerComponent();

    void AddLight(UPointLightComponent* Light, float Amplitude = 0.095f, float FreqHz = 1.65f);
    virtual void TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction) override;

private:
    struct FEntry
    {
        TWeakObjectPtr<UPointLightComponent> Light;
        float BaseIntensity = 6.f;
        FLinearColor BaseColor = FLinearColor(1.f, .54f, .24f);
        float Amplitude = 0.095f;
        float FreqHz = 1.65f;
        float Phase = 0.f;
    };

    TArray<FEntry> Entries;
    double NextRangeCheckAt = -1.;
    bool bNearby = true;
};

UCLASS()
class FPSGAME_API UVillageInteriorLighting : public UBlueprintFunctionLibrary
{
    GENERATED_BODY()

public:
    static constexpr float InteriorFullIntensity = 4.35f;
    static constexpr float InteriorRadiusCm = 1050.f;
    static constexpr float InteriorFalloffExponent = 6.5f;
    static constexpr float InteriorSourceRadiusCm = 22.f;
    static constexpr float InteriorSoftSourceRadiusCm = 40.f;
    static constexpr float InteriorSpecularScale = 0.20f;
    static constexpr float InteriorEmissionStrength = 1.45f;
    static bool IsNaturalFalloffEnabled();
    static const FName AuthoredSoftTag;
    static const FName OutpostCalibratedTag;
    static const FName OutpostExteriorClockTag;
    static const FName OutpostExteriorSconceTag;
    static const FName OutpostOpenCanopyTag;
    static const FName OutpostEnclosedTag;
    static const FName OutpostOutdoorFireTag;
    static const FName OutpostArcaneTag;

    UFUNCTION(BlueprintPure, Category="Lighting|Village Interior")
    static FLinearColor GlowTint();

    UFUNCTION(BlueprintPure, Category="Lighting|Village Interior")
    static float GetEmissionStrength();

    UFUNCTION(BlueprintCallable, Category="Lighting|Village Interior")
    static void Configure(UPointLightComponent* Light, float Level = 1.f);

    static float FullLumens();
    // Preserve custom soft-authored fixtures; upgrade legacy inverse-squared fixtures cleanly.
    static void ApplyAppearance(UPointLightComponent* Light);
    static void ApplyPendantIES(UPointLightComponent* Light);
    static void ApplyLanternCageIES(UPointLightComponent* Light);
    static void ApplySconceIES(UPointLightComponent* Light);
    static void ApplyOutpostCompoundLighting(AActor* CompoundActor, EOutpostCompoundKind Kind);
    static void RegisterHearthLight(UPointLightComponent* Light, float Amplitude = 0.095f, float FreqHz = 1.65f);
    static void ApplyVolumetricBudget(UPointLightComponent* Light);
};
