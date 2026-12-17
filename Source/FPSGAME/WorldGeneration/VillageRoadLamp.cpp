#include "VillageRoadLamp.h"
#include "HillsTavernSite.h"
#include "VillageInteriorLighting.h"
#include "VillageShopTorches.h"
#include "VillagePresentationView.h"
#include "../FPSWeatherManager.h"
#include "Components/SpotLightComponent.h"
#include "Components/ChildActorComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/TextureLightProfile.h"
#include "Engine/World.h"
#include "HAL/IConsoleManager.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "UObject/ConstructorHelpers.h"

namespace
{
const FName FixedSupport(TEXT("VillageRoadLamp.FixedSupport"));
static float GRoadLampShadowDistCm = 1800.f;
static FAutoConsoleVariableRef CVarRoadLampShadowDistCm(
    TEXT("fps.Hills.RoadLampShadowDistCm"),
    GRoadLampShadowDistCm,
    TEXT("Max camera distance (cm, +400 cm hysteresis) for village road lamps to cast dynamic VSM shadows. <= 0 keeps shadows always on."),
    ECVF_Default);
static int32 GRoadLampVolumetric = 0;
static FAutoConsoleVariableRef CVarRoadLampVolumetric(
    TEXT("fps.Hills.RoadLampVolumetric"),
    GRoadLampVolumetric,
    TEXT("0 = subtle volumetric scattering only while casting nearby shadows (default), 1 = always keep 0.03."),
    ECVF_Default);
static int32 GRainWetSpecular = 1;
static FAutoConsoleVariableRef CVarRainWetSpecular(
    TEXT("fps.Hills.RainWetSpecular"),
    GRainWetSpecular,
    TEXT("1 = smoothly lift street-lamp and wall-sconce specular scale with rain surface wetness for wet cobblestone reflections (default), 0 = keep dry baseline."),
    ECVF_Default);
}

AVillageRoadLamp::AVillageRoadLamp(const FObjectInitializer& ObjectInitializer)
    : Super(ObjectInitializer)
{
    static ConstructorHelpers::FObjectFinder<UStaticMesh> LampPostMesh(TEXT("/Game/WorldGeneration/TemperateHills/VillageDivisionV2/Meshes/SM_VDV2_RoadLampPost.SM_VDV2_RoadLampPost"));
    static ConstructorHelpers::FObjectFinder<UStaticMesh> Lamp(TEXT("/Game/UnrealNormandy/StaticMeshes/SM_Props_Lantern_02A.SM_Props_Lantern_02A"));
    static ConstructorHelpers::FObjectFinder<UTextureLightProfile> LanternIES(TEXT("/Game/WorldGeneration/TemperateHills/ShopLighting/IES/IES_LanternCage.IES_LanternCage"));

    // Unified 3A Nanite lamp post (limestone plinth + hewn oak upright/arm/brace + forged-iron collars, S-scroll & forked bail + slate cap)
    // Replaces 5 legacy kitbashed Movable primitives (3x SM_HW_Plank_01A + 2x BasicShapes/Cylinder) with 1 single rigid Nanite component!
    auto* PostComp = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("RoadLampPost3A"));
    PostComp->ComponentTags.Add(FixedSupport);
    PostComp->SetupAttachment(SceneRoot);
    PostComp->SetMobility(EComponentMobility::Movable);
    PostComp->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    PostComp->SetGenerateOverlapEvents(false);
    PostComp->SetCanEverAffectNavigation(false);
    PostComp->SetReceivesDecals(false);
    PostComp->SetVisibleInRayTracing(false);
    PostComp->SetAffectDistanceFieldLighting(false);
    PostComp->ShadowCacheInvalidationBehavior = EShadowCacheInvalidationBehavior::Rigid;
    PostComp->SetCullDistance(9500.f);
    if (LampPostMesh.Object)
    {
        PostComp->SetStaticMesh(LampPostMesh.Object);
    }

    BodyMesh = Lamp.Object;
    BodyMaterial = nullptr;
    TorchBody->SetStaticMesh(BodyMesh);
    TorchBody->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    TorchBody->SetGenerateOverlapEvents(false);
    TorchBody->SetReceivesDecals(false);
    // The globe encloses its light. Preserve shadows from the post and nearby buildings.
    TorchBody->SetCastShadow(false);
    TorchBody->SetVisibleInRayTracing(false);
    TorchBody->SetAffectDistanceFieldLighting(false);
    TorchBody->SetCullDistance(8500.f);
    constexpr double Height = 44.;
    const FVector Cap(78,0,271);
    if (Lamp.Object)
    {
        const FBox Bounds = Lamp.Object->GetBoundingBox();
        const double Scale = Height/Bounds.GetSize().Z;
        const FVector PivotToCap(Bounds.GetCenter().X,Bounds.GetCenter().Y,Bounds.Max.Z);
        TorchBody->SetRelativeTransform(FTransform(FQuat::Identity,Cap-PivotToCap*Scale,FVector(Scale)));
    }
    // The lantern mesh carries a masked wick. Its own flame fits inside the glass.
    bEnableFlame = false;
    FlameSystem = nullptr;
    FlameOffset = Cap-FVector(0,0,Height*.56);
    LightOffset = FlameOffset;
    // Natural near-bright to far-dim radial lantern pool (k=8.0, R=1800 cm -> -70.2% GPU pixel fill area & -83.8% LightGrid overlap vs 3300 cm)
    // while avoiding close-range 1/d^2 glare on the timber post (0.78 m) and adjacent shop stone walls.
    bLightUseInverseSquaredFalloff = false;
    LightFalloffExponent = 8.0f;
    LightLumens = 2.65f;
    LightRadiusCm = 1800.f;
    LightSourceRadius = 28.f;
    LightSoftSourceRadius = 50.f;
    LightInverseExposureBlend = 0.76f;
    LightColor = FLinearColor::White;
    FlickerAmplitude = .012f;
    bLightCastsShadows = true;
    TorchLight->SetUseInverseSquaredFalloff(false);
    TorchLight->SetIntensityUnits(ELightUnits::Unitless);
    TorchLight->SetLightFalloffExponent(LightFalloffExponent);
    TorchLight->SetSourceRadius(LightSourceRadius);
    TorchLight->SetSoftSourceRadius(LightSoftSourceRadius);
    TorchLight->SetUseTemperature(true);
    TorchLight->SetTemperature(3250.f);
    TorchLight->SetMaxDrawDistance(7400.f);
    TorchLight->SetMaxDistanceFadeRange(1600.f);
    if (LanternIES.Object)
    {
        TorchLight->SetIESTexture(LanternIES.Object);
        TorchLight->bUseIESBrightness = false;
        TorchLight->SetRelativeRotation(FRotator(-90.f, 0.f, 0.f));
    }
    PrimaryActorTick.TickInterval = .1f;
    EnableExteriorClockSleep();
}

void AVillageRoadLamp::PreRegisterAllComponents()
{
    // A streamed street is placed before these lamps spawn. Only its rigid hardware
    // follows the mount's mobility; the bulb still changes intensity throughout the night.
    if (const auto* Mount = GetParentComponent())
    {
        const auto Mobility = Mount->Mobility.GetValue();
        SceneRoot->SetMobility(Mobility);
        TInlineComponentArray<UStaticMeshComponent*> Meshes(this);
        for (auto* Mesh : Meshes)
            if (Mesh->ComponentHasTag(FixedSupport)) Mesh->SetMobility(Mobility);
    }
    Super::PreRegisterAllComponents();
}

void AVillageRoadLamp::ApplyFalloffProfile(bool bNatural)
{
    LastNaturalFalloffCvar = bNatural ? 1 : 0;
    bLightUseInverseSquaredFalloff = false;
    if (bNatural)
    {
        LightFalloffExponent = 8.0f;
        LightLumens = 2.65f;
        LightRadiusCm = 1800.f;
        LightSourceRadius = 28.f;
        LightSoftSourceRadius = 50.f;
        LightInverseExposureBlend = 0.76f;
    }
    else
    {
        LightFalloffExponent = 4.0f;
        LightLumens = 1.65f;
        LightRadiusCm = 3300.f;
        LightSourceRadius = 42.f;
        LightSoftSourceRadius = 72.f;
        LightInverseExposureBlend = 0.78f;
    }
    if (TorchLight)
    {
        TorchLight->SetUseInverseSquaredFalloff(false);
        TorchLight->SetIntensityUnits(ELightUnits::Unitless);
        TorchLight->SetLightFalloffExponent(LightFalloffExponent);
        TorchLight->SetAttenuationRadius(LightRadiusCm);
        TorchLight->SetSourceRadius(LightSourceRadius);
        TorchLight->SetSoftSourceRadius(LightSoftSourceRadius);
        TorchLight->SetInverseExposureBlend(LightInverseExposureBlend);
        TorchLight->SetUseTemperature(true);
        TorchLight->SetTemperature(3250.f);
        TorchLight->SetMaxDrawDistance(bNatural ? 7400.f : 9500.f);
        TorchLight->SetMaxDistanceFadeRange(bNatural ? 1600.f : 2000.f);
        if (GetIgnitionAmount() > 0.001f)
        {
            TorchLight->SetIntensity(LightLumens * GetIgnitionAmount());
        }
    }
}

void AVillageRoadLamp::BeginPlay()
{
    if (GetNetMode() == NM_DedicatedServer)
    {
        AActor::BeginPlay();
        SetActorHiddenInGame(true);
        TInlineComponentArray<UStaticMeshComponent*> Meshes(this);
        for (UStaticMeshComponent* Mesh : Meshes)
        {
            if (IsValid(Mesh))
            {
                Mesh->SetVisibility(false);
                Mesh->SetCastShadow(false);
            }
        }
        if (TorchLight)
        {
            TorchLight->SetIntensity(0.f);
            TorchLight->SetVisibility(false);
            TorchLight->SetCastShadows(false);
        }
        SetActorTickEnabled(false);
        return;
    }
    // Upgrade any previously serialized road lamp actor (e.g., placed bridge lamps) that saved a legacy
    // downward SpotLightComponent subobject so every road lamp gets the same calibrated 360-degree lantern pool.
    if (auto* LegacySpot = Cast<USpotLightComponent>(TorchLight))
    {
        LegacySpot->SetIntensity(0.f);
        LegacySpot->SetVisibility(false);
        LegacySpot->SetCastShadows(false);
        auto* Omni = NewObject<UPointLightComponent>(this, TEXT("RoadLampOmniLight"), RF_Transient);
        Omni->SetupAttachment(SceneRoot);
        Omni->SetMobility(EComponentMobility::Movable);
        Omni->SetRelativeLocation(LightOffset);
        Omni->SetVisibility(false);
        Omni->SetIntensity(0.f);
        AddInstanceComponent(Omni);
        Omni->RegisterComponent();
        TorchLight = Omni;
    }
    ApplyFalloffProfile(UVillageInteriorLighting::IsNaturalFalloffEnabled());
    if (TorchLight)
    {
        const auto* UseIES = IConsoleManager::Get().FindConsoleVariable(TEXT("fps.Hills.UseIESProfiles"));
        if (!UseIES || UseIES->GetInt() != 0)
        {
            if (auto* Profile = LoadObject<UTextureLightProfile>(
                nullptr, TEXT("/Game/WorldGeneration/TemperateHills/ShopLighting/IES/IES_LanternCage.IES_LanternCage")))
            {
                TorchLight->SetIESTexture(Profile);
                TorchLight->bUseIESBrightness = false;
                TorchLight->SetWorldRotation(FRotator(-90.f, GetActorRotation().Yaw, 0.f));
            }
        }
        else
        {
            TorchLight->SetIESTexture(nullptr);
        }
    }
    Super::BeginPlay();
    SetSceneSpecularScale(0.12f);
    Wick = TorchBody->CreateDynamicMaterialInstance(0);
    UpdateWick();
    if (TorchLight) TorchLight->SetCastVolumetricShadow(false);
    UpdateShadowBudget(true);
}

void AVillageRoadLamp::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);
    UpdateWick();
    UpdateShadowBudget(false);
}

void AVillageRoadLamp::GetClockStaggerBounds(float& OutDuskMin, float& OutDuskMax, float& OutDawnMin, float& OutDawnMax) const
{
    // Street lamps ignite progressively along the boulevard as twilight deepens (16:45-17:21) and extinguish gently before sunrise.
    OutDuskMin = 0.25f;
    OutDuskMax = 0.85f;
    OutDawnMin = -0.45f;
    OutDawnMax = -0.05f;
}

void AVillageRoadLamp::UpdateShadowBudget(bool bForce)
{
    if (!TorchLight || !bLightCastsShadows || GetNetMode() == NM_DedicatedServer) return;
    UWorld* World = GetWorld();
    if (!World) return;
    const double Now = World->GetTimeSeconds();
    if (!bForce && Now < NextShadowBudgetAt) return;
    NextShadowBudgetAt = Now + 0.5;

    const int32 CurNatural = UVillageInteriorLighting::IsNaturalFalloffEnabled() ? 1 : 0;
    if (CurNatural != LastNaturalFalloffCvar)
    {
        ApplyFalloffProfile(CurNatural != 0);
    }

    // Rain-wet cobblestone reflection lift: matte 0.12 on dry dirt, gentle 0.26 sheen on wet cobbles (no harsh glare).
    const AFPSWeatherManager* WM = GetCachedWeatherManager();
    const float Wetness = (GRainWetSpecular != 0 && WM) ? FMath::Clamp(WM->GetSurfaceWetness(), 0.f, 1.f) : 0.f;
    const float TargetSpec = FMath::Lerp(0.12f, 0.26f, Wetness);
    if (bForce || FMath::Abs(TargetSpec - LastAppliedSpecular) > 0.01f)
    {
        SetSceneSpecularScale(TargetSpec);
        LastAppliedSpecular = TargetSpec;
    }

    bool bWantShadow = false;
    if (GetIgnitionAmount() > 0.001f)
    {
        if (GRoadLampShadowDistCm <= 0.f)
        {
            bWantShadow = true;
        }
        else
        {
            bool bHasView = false;
            const double Dist = VillagePresentationView::BudgetDistance(*World, GetActorLocation(), 0., &bHasView);
            const double Cutoff = bShadowBudgetActive ? (double(GRoadLampShadowDistCm) + 400.) : double(GRoadLampShadowDistCm);
            const bool bSuppressedByTavern = UHillsTavernSite::IsLocalViewerStrictlyInsideTavern(World) && Dist > 1050.0;
            bWantShadow = bHasView && !bSuppressedByTavern && Dist <= Cutoff;
        }
    }

    if (bForce || bWantShadow != bShadowBudgetActive)
    {
        bShadowBudgetActive = bWantShadow;
        TorchLight->SetCastShadows(bWantShadow);
        TorchLight->SetCastVolumetricShadow(false);
        TorchLight->SetVolumetricScatteringIntensity(GRoadLampVolumetric ? 0.015f : (bWantShadow ? 0.008f : 0.0f));
    }
}

void AVillageRoadLamp::UpdateWick()
{
    const float Ignition = GetIgnitionAmount();
    if (Wick && Ignition!=LastIgnition)
    {
        // Warm oil-lantern glass glow without white bloom blowout at night.
        Wick->SetScalarParameterValue(TEXT("TS00_Emissive_Multiplier"),3.2f*Ignition);
        LastIgnition = Ignition;
    }
}
