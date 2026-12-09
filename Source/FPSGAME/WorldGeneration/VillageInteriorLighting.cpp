#include "VillageInteriorLighting.h"
#include "VillagePresentationView.h"
#include "Components/PointLightComponent.h"
#include "Engine/TextureLightProfile.h"
#include "Engine/World.h"
#include "GameFramework/Actor.h"
#include "HAL/IConsoleManager.h"

const FName UVillageInteriorLighting::AuthoredSoftTag(TEXT("VillageInterior.AuthoredSoft"));
const FName UVillageInteriorLighting::OutpostCalibratedTag(TEXT("VillageOutpost.Calibrated"));
const FName UVillageInteriorLighting::OutpostExteriorClockTag(TEXT("VillageOutpost.ExteriorClock"));
const FName UVillageInteriorLighting::OutpostExteriorSconceTag(TEXT("VillageOutpost.ExteriorSconce"));
const FName UVillageInteriorLighting::OutpostOpenCanopyTag(TEXT("VillageOutpost.OpenCanopy"));
const FName UVillageInteriorLighting::OutpostEnclosedTag(TEXT("VillageOutpost.EnclosedInterior"));
const FName UVillageInteriorLighting::OutpostOutdoorFireTag(TEXT("VillageOutpost.OutdoorFire"));
const FName UVillageInteriorLighting::OutpostArcaneTag(TEXT("VillageOutpost.ArcaneAccent"));

namespace
{
const FName NoIESTag(TEXT("VillageInterior.NoIES"));
int32 GInteriorLightShadows = 0;
int32 GInteriorLightVolumetric = 0;
int32 GUseIESProfiles = 1;
int32 GUnifyOutpostLighting = 1;
int32 GNaturalLightFalloff = 1;

FAutoConsoleVariableRef CVarInteriorLightShadows(
    TEXT("fps.Hills.InteriorLightShadows"),
    GInteriorLightShadows,
    TEXT("0 = disable VSM shadow maps on village interior point lights (default), 1 = enable."),
    ECVF_Default);

FAutoConsoleVariableRef CVarInteriorLightVolumetric(
    TEXT("fps.Hills.InteriorLightVolumetric"),
    GInteriorLightVolumetric,
    TEXT("0 = disable volumetric fog scattering on village interior point lights (default), 1 = enable."),
    ECVF_Default);

FAutoConsoleVariableRef CVarUseIESProfiles(
    TEXT("fps.Hills.UseIESProfiles"),
    GUseIESProfiles,
    TEXT("1 = apply realistic zero-shadow IES angular profiles to village lamps & interior pendants (default), 0 = raw omnidirectional."),
    ECVF_Default);

FAutoConsoleVariableRef CVarUnifyOutpostLighting(
    TEXT("fps.Hills.UnifyOutpostLighting"),
    GUnifyOutpostLighting,
    TEXT("1 = apply the calibrated soft village day/night lighting standard to LumberMill, Quarry, WitchHut & trail lamps (default), 0 = legacy serialized light values."),
    ECVF_Default);

FAutoConsoleVariableRef CVarNaturalLightFalloff(
    TEXT("fps.Hills.NaturalLightFalloff"),
    GNaturalLightFalloff,
    TEXT("1 = use natural near-bright to far-dim distance attenuation (steep zero-glare k=6.5..8.0 falloff + tightened GPU radii eliminating wasted light tails, default), 0 = legacy flat k=2.4..4.0 falloff."),
    ECVF_Default);

UTextureLightProfile* LoadPendantIESProfile()
{
    static TWeakObjectPtr<UTextureLightProfile> Cached;
    if (UTextureLightProfile* Existing = Cached.Get())
    {
        return Existing;
    }
    UTextureLightProfile* Loaded = LoadObject<UTextureLightProfile>(
        nullptr, TEXT("/Game/WorldGeneration/TemperateHills/ShopLighting/IES/IES_PendantCone.IES_PendantCone"));
    Cached = Loaded;
    return Loaded;
}

UTextureLightProfile* LoadLanternCageIESProfile()
{
    static TWeakObjectPtr<UTextureLightProfile> Cached;
    if (UTextureLightProfile* Existing = Cached.Get())
    {
        return Existing;
    }
    UTextureLightProfile* Loaded = LoadObject<UTextureLightProfile>(
        nullptr, TEXT("/Game/WorldGeneration/TemperateHills/ShopLighting/IES/IES_LanternCage.IES_LanternCage"));
    Cached = Loaded;
    return Loaded;
}

UTextureLightProfile* LoadSconceIESProfile()
{
    static TWeakObjectPtr<UTextureLightProfile> Cached;
    if (UTextureLightProfile* Existing = Cached.Get())
    {
        return Existing;
    }
    UTextureLightProfile* Loaded = LoadObject<UTextureLightProfile>(
        nullptr, TEXT("/Game/WorldGeneration/TemperateHills/ShopLighting/IES/IES_SconceWash.IES_SconceWash"));
    Cached = Loaded;
    return Loaded;
}

bool ShouldSkipPendantIES(const UPointLightComponent* Light)
{
    if (!Light || Light->IESTexture != nullptr || Light->ComponentHasTag(NoIESTag))
    {
        return true;
    }
    // Never rotate lights that own child components or elongated tube sources.
    if (!Light->GetAttachChildren().IsEmpty() || Light->SourceLength > 1.f)
    {
        return true;
    }
    const FString Name = Light->GetName();
    if (Name.Contains(TEXT("Bounce")) || Name.Contains(TEXT("Hearth")) || Name.Contains(TEXT("Oven"))
        || Name.Contains(TEXT("Fire")) || Name.Contains(TEXT("Forge")) || Name.Contains(TEXT("Ember"))
        || Name.Contains(TEXT("Coal")) || Name.Contains(TEXT("Carry")) || Name.Contains(TEXT("TownGlow"))
        || Name.Contains(TEXT("Floor")))
    {
        return true;
    }
    // Keep tight warm orange firebox/ember point lights spherical.
    if (Light->AttenuationRadius <= 750.f && Light->LightColor.B < 95)
    {
        return true;
    }
    return false;
}
}

FLinearColor UVillageInteriorLighting::GlowTint()
{
    return FLinearColor(1.f, .84f, .62f);
}

bool UVillageInteriorLighting::IsNaturalFalloffEnabled()
{
    return GNaturalLightFalloff != 0;
}

float UVillageInteriorLighting::FullLumens()
{
    return IsNaturalFalloffEnabled() ? InteriorFullIntensity : 3.6f;
}

float UVillageInteriorLighting::GetEmissionStrength()
{
    return InteriorEmissionStrength;
}

void UVillageInteriorLighting::Configure(UPointLightComponent* Light, float Level)
{
    if (!Light) return;
    if (Light->GetNetMode() == NM_DedicatedServer)
    {
        Light->SetIntensity(0.f);
        Light->SetVisibility(false);
        Light->SetCastShadows(false);
        return;
    }
    const bool bNatural = IsNaturalFalloffEnabled();
    Light->SetUseInverseSquaredFalloff(false);
    Light->SetIntensityUnits(ELightUnits::Unitless);
    Light->SetLightFalloffExponent(bNatural ? InteriorFalloffExponent : 3.6f);
    Light->SetInverseExposureBlend(0.78f);
    Light->SetAttenuationRadius(bNatural ? InteriorRadiusCm : 1450.f);
    Light->SetSourceRadius(bNatural ? InteriorSourceRadiusCm : 28.f);
    Light->SetSoftSourceRadius(bNatural ? InteriorSoftSourceRadiusCm : 48.f);
    Light->SetSourceLength(0.f);
    Light->SetSpecularScale(InteriorSpecularScale);
    Light->SetUseTemperature(false);
    Light->SetLightColor(GlowTint());
    Light->SetIntensity((bNatural ? InteriorFullIntensity : 3.6f) * FMath::Clamp(Level, 0.f, 1.f));
    Light->SetCastShadows(GInteriorLightShadows != 0);
    Light->SetVolumetricScatteringIntensity(GInteriorLightVolumetric != 0 ? .025f : 0.f);
    const float TargetMaxDraw = bNatural ? 4800.f : 5600.f;
    if (Light->MaxDrawDistance <= 0.f || Light->MaxDrawDistance > TargetMaxDraw)
    {
        Light->SetMaxDrawDistance(TargetMaxDraw);
        Light->SetMaxDistanceFadeRange(bNatural ? 800.f : 900.f);
    }
    ApplyPendantIES(Light);
}

void UVillageInteriorLighting::ApplyPendantIES(UPointLightComponent* Light)
{
    if (!Light || GUseIESProfiles == 0 || ShouldSkipPendantIES(Light))
    {
        return;
    }
    if (UTextureLightProfile* Profile = LoadPendantIESProfile())
    {
        Light->SetIESTexture(Profile);
        Light->bUseIESBrightness = false;
        // UE5 IES maps VAngle=0 deg (nadir) to component +X; pitch -90 deg aims nadir straight down (-Z).
        const FRotator Cur = Light->GetComponentRotation();
        Light->SetWorldRotation(FRotator(-90.f, Cur.Yaw, 0.f));
        Light->MarkRenderStateDirty();
    }
}

void UVillageInteriorLighting::ApplyLanternCageIES(UPointLightComponent* Light)
{
    if (!Light || GUseIESProfiles == 0)
    {
        return;
    }
    if (UTextureLightProfile* Profile = LoadLanternCageIESProfile())
    {
        Light->SetIESTexture(Profile);
        Light->bUseIESBrightness = false;
        const FRotator Cur = Light->GetComponentRotation();
        Light->SetWorldRotation(FRotator(-90.f, Cur.Yaw, 0.f));
        Light->MarkRenderStateDirty();
    }
}

void UVillageInteriorLighting::ApplySconceIES(UPointLightComponent* Light)
{
    if (!Light || GUseIESProfiles == 0)
    {
        return;
    }
    if (UTextureLightProfile* Profile = LoadSconceIESProfile())
    {
        Light->SetIESTexture(Profile);
        Light->bUseIESBrightness = false;
        const FRotator Cur = Light->GetComponentRotation();
        Light->SetWorldRotation(FRotator(-90.f, Cur.Yaw, 0.f));
        Light->MarkRenderStateDirty();
    }
}

void UVillageInteriorLighting::ApplyOutpostCompoundLighting(AActor* CompoundActor, EOutpostCompoundKind Kind)
{
    if (!IsValid(CompoundActor) || CompoundActor->GetNetMode() == NM_DedicatedServer || GUnifyOutpostLighting == 0)
    {
        return;
    }

    const bool bNatural = IsNaturalFalloffEnabled();

    auto ApplyCommonSoft = [](UPointLightComponent* Light, float Intensity, float RadiusCm, float FalloffExp,
        float InvExpBlend, float SrcRadius, float SoftSrcRadius, float Specular, float MaxDrawCm, float FadeCm)
    {
        Light->SetUseInverseSquaredFalloff(false);
        Light->SetIntensityUnits(ELightUnits::Unitless);
        Light->SetLightFalloffExponent(FalloffExp);
        Light->SetInverseExposureBlend(InvExpBlend);
        Light->SetAttenuationRadius(RadiusCm);
        Light->SetSourceRadius(SrcRadius);
        Light->SetSoftSourceRadius(SoftSrcRadius);
        Light->SetSourceLength(0.f);
        Light->SetSpecularScale(Specular);
        Light->SetIntensity(Intensity);
        Light->SetCastShadows(false);
        Light->SetCastVolumetricShadow(false);
        Light->SetVolumetricScatteringIntensity(0.f);
        Light->SetMaxDrawDistance(MaxDrawCm);
        Light->SetMaxDistanceFadeRange(FadeCm);
    };

    auto ConfigureOutdoorPost = [&](UPointLightComponent* Light, float LegacyIntensity, float LegacyRadiusCm, bool bUseWarm3250K,
        float NatIntensity, float NatRadiusCm, float NatMaxDrawCm)
    {
        if (bNatural)
        {
            // Zero-glare steep radial falloff (k=8.0) with tight GPU bounds (-58%..-65% pixel fill area) so lanterns create warm rhythmic pools without post blowout.
            ApplyCommonSoft(Light, NatIntensity, NatRadiusCm, 8.0f, 0.76f, 28.f, 50.f, 0.12f, NatMaxDrawCm, 1500.f);
        }
        else
        {
            ApplyCommonSoft(Light, LegacyIntensity, LegacyRadiusCm, 3.7f, 0.76f, 42.f, 72.f, 0.12f, 8500.f, 1800.f);
        }
        if (bUseWarm3250K)
        {
            Light->SetLightColor(FLinearColor::White);
            Light->SetUseTemperature(true);
            Light->SetTemperature(3250.f);
        }
        else
        {
            Light->SetUseTemperature(false);
        }
        Light->ComponentTags.AddUnique(OutpostExteriorClockTag);
        ApplyLanternCageIES(Light);
    };

    auto ConfigureOutdoorSconce = [&](UPointLightComponent* Light, float LegacyIntensity, float LegacyRadiusCm,
        float NatIntensity, float NatRadiusCm)
    {
        if (bNatural)
        {
            ApplyCommonSoft(Light, NatIntensity, NatRadiusCm, 7.5f, 0.76f, 22.f, 40.f, 0.20f, 4000.f, 800.f);
        }
        else
        {
            ApplyCommonSoft(Light, LegacyIntensity, LegacyRadiusCm, 3.7f, 0.76f, 28.f, 48.f, 0.20f, 5400.f, 1000.f);
        }
        Light->SetLightColor(FLinearColor::White);
        Light->SetUseTemperature(true);
        Light->SetTemperature(3250.f);
        Light->ComponentTags.AddUnique(OutpostExteriorSconceTag);
        ApplySconceIES(Light);
    };

    auto ConfigureInteriorFixture = [&](UPointLightComponent* Light, float LegacyIntensity, float LegacyRadiusCm, bool bOpenCanopy, bool bUseIES,
        float NatIntensity, float NatRadiusCm, float NatFalloff = 6.5f)
    {
        if (bNatural)
        {
            ApplyCommonSoft(Light, NatIntensity, NatRadiusCm, NatFalloff, 0.78f,
                InteriorSourceRadiusCm, InteriorSoftSourceRadiusCm, InteriorSpecularScale,
                bOpenCanopy ? 3200.f : 2600.f, bOpenCanopy ? 650.f : 550.f);
        }
        else
        {
            ApplyCommonSoft(Light, LegacyIntensity, LegacyRadiusCm, 3.6f, 0.78f,
                28.f, 48.f, InteriorSpecularScale,
                bOpenCanopy ? 4400.f : 3800.f, bOpenCanopy ? 850.f : 700.f);
        }
        Light->SetUseTemperature(false);
        Light->SetLightColor(GlowTint());
        Light->ComponentTags.AddUnique(bOpenCanopy ? OutpostOpenCanopyTag : OutpostEnclosedTag);
        if (bUseIES)
        {
            ApplyPendantIES(Light);
        }
        else
        {
            Light->ComponentTags.AddUnique(NoIESTag);
            Light->SetIESTexture(nullptr);
        }
    };

    auto ConfigureFirebox = [&](UPointLightComponent* Light, float LegacyIntensity, float LegacyRadiusCm, bool bOutdoorFire, float FlickerAmp, float FlickerHz,
        float NatIntensity, float NatRadiusCm)
    {
        if (bNatural)
        {
            ApplyCommonSoft(Light, NatIntensity, NatRadiusCm, 8.0f, 0.76f,
                20.f, 36.f, 0.22f, bOutdoorFire ? 4400.f : 2500.f, bOutdoorFire ? 850.f : 500.f);
        }
        else
        {
            ApplyCommonSoft(Light, LegacyIntensity, LegacyRadiusCm, bOutdoorFire ? 3.55f : 3.5f, 0.76f,
                24.f, 42.f, 0.22f, bOutdoorFire ? 5600.f : 3600.f, bOutdoorFire ? 1000.f : 700.f);
        }
        Light->SetUseTemperature(false);
        Light->ComponentTags.AddUnique(NoIESTag);
        if (bOutdoorFire)
        {
            Light->ComponentTags.AddUnique(OutpostOutdoorFireTag);
        }
        Light->SetIESTexture(nullptr);
        RegisterHearthLight(Light, FlickerAmp, FlickerHz);
    };

    int32 CalibratedCount = 0;
    TInlineComponentArray<UPointLightComponent*> Lights(CompoundActor);
    for (UPointLightComponent* Light : Lights)
    {
        if (!IsValid(Light) || Light->ComponentHasTag(OutpostCalibratedTag))
        {
            continue;
        }

        const FVector Rel = Light->GetRelativeLocation();
        const float OrigRadius = Light->AttenuationRadius;
        const FColor OrigColor = Light->LightColor;

        switch (Kind)
        {
        case EOutpostCompoundKind::LumberMill:
            if (OrigColor.B <= 135 && OrigRadius <= 500.f)
            {
                // Bunkhouse 1F stone hearth firebox (warm near-core, rapid natural falloff, -59% pixel area)
                ConfigureFirebox(Light, 3.6f, 1150.f, false, 0.095f, 1.65f, 3.55f, 740.f);
            }
            else if (Rel.Y > 800.f)
            {
                // Camp Gate Arch twin hanging chain lanterns (-63% GPU pixel area!)
                ConfigureOutdoorPost(Light, 2.35f, 2800.f, true, 2.55f, 1700.f, 6800.f);
            }
            else if (Rel.Y > -120.f && Rel.Y < 500.f)
            {
                // Courtyard timber yard lamp posts (-61% GPU pixel area!)
                ConfigureOutdoorPost(Light, 2.65f, 2900.f, true, 2.75f, 1800.f, 7200.f);
            }
            else if (Rel.X > 100.f && Rel.X < 600.f && Rel.Y > -220.f && Rel.Y <= -120.f)
            {
                // Open timber sawing canopy pendant
                ConfigureInteriorFixture(Light, 3.3f, 1550.f, true, true, 4.00f, 1100.f, 6.5f);
            }
            else if (OrigRadius <= 530.f && (Rel.Z < 160.f || (Rel.Z > 400.f && Rel.Z < 480.f)))
            {
                // Bunkhouse 1F dining table & 2F desk seated lanterns
                ConfigureInteriorFixture(Light, 2.6f, 1050.f, false, false, 3.15f, 760.f, 7.0f);
            }
            else if (OrigRadius <= 540.f)
            {
                // Tool Room workbench wall bracket
                ConfigureInteriorFixture(Light, 2.7f, 1200.f, false, true, 3.30f, 860.f, 7.0f);
            }
            else
            {
                // Warehouse, Tool Room & Bunkhouse 1F/2F main overhead pendants
                ConfigureInteriorFixture(Light, 3.5f, 1550.f, false, true, 4.30f, 1050.f, 6.5f);
            }
            break;

        case EOutpostCompoundKind::QuarryCamp:
            if (OrigColor.B <= 135 && OrigRadius <= 540.f)
            {
                // Mason Forge & Worker Shelter 1F Hearth
                const bool bForge = (OrigColor.B <= 122);
                ConfigureFirebox(Light, bForge ? 3.8f : 3.6f, 1250.f, false, 0.095f, 1.65f,
                    bForge ? 3.70f : 3.55f, bForge ? 780.f : 740.f);
            }
            else if (Rel.Y < -2200.f)
            {
                // Quarry Gate Arch twin hanging lanterns
                ConfigureOutdoorPost(Light, 2.35f, 2800.f, true, 2.55f, 1700.f, 6800.f);
            }
            else if (Rel.X > -650.f && Rel.X < 450.f && Rel.Y > -2100.f)
            {
                // Courtyard timber yard lamp posts (3x)
                ConfigureOutdoorPost(Light, 2.65f, 2900.f, true, 2.75f, 1800.f, 7200.f);
            }
            else if (Rel.X > -900.f && Rel.X <= -650.f)
            {
                // Mason Workshop open timber canopy pendant
                ConfigureInteriorFixture(Light, 3.3f, 1550.f, true, true, 4.00f, 1100.f, 6.5f);
            }
            else if (OrigRadius <= 510.f)
            {
                // Worker Shelter 1F mess table & 2F desk seated lanterns
                ConfigureInteriorFixture(Light, 2.6f, 1050.f, false, false, 3.15f, 760.f, 7.0f);
            }
            else
            {
                // Mason Workshop & Worker Shelter 1F/2F main ceiling pendants
                ConfigureInteriorFixture(Light, 3.5f, 1550.f, false, true, 4.30f, 1050.f, 6.5f);
            }
            break;

        case EOutpostCompoundKind::QuarryCavernEntrance:
            if (OrigColor.B < 120)
            {
                // Adit entrance warm iron brazier firelight (-60% GPU pixel area)
                ConfigureFirebox(Light, 3.6f, 1550.f, true, 0.10f, 1.75f, 3.65f, 980.f);
            }
            else
            {
                // Twin adit entrance timber portal lanterns
                ConfigureOutdoorSconce(Light, 2.55f, 1850.f, 2.95f, 1150.f);
            }
            break;

        case EOutpostCompoundKind::WitchHut:
            if (OrigColor.G > OrigColor.R)
            {
                // Wild eerie emerald brew & arcane cage seal: vivid core fading cleanly into dark forest (-58% pixel area!)
                const bool bCageSeal = Light->ComponentHasTag(TEXT("WitchHut.CageLocked"));
                if (bNatural)
                {
                    ApplyCommonSoft(Light, bCageSeal ? 3.50f : 3.20f, bCageSeal ? 1080.f : 940.f,
                        8.0f, 0.76f, bCageSeal ? 26.f : 22.f, bCageSeal ? 48.f : 40.f, 0.20f,
                        bCageSeal ? 5000.f : 4400.f, 900.f);
                }
                else
                {
                    ApplyCommonSoft(Light, bCageSeal ? 3.2f : 2.8f, bCageSeal ? 1700.f : 1450.f,
                        3.6f, 0.78f, bCageSeal ? 32.f : 26.f, bCageSeal ? 56.f : 48.f, 0.20f,
                        bCageSeal ? 6500.f : 5800.f, 1100.f);
                }
                Light->SetUseTemperature(false);
                Light->ComponentTags.AddUnique(NoIESTag);
                Light->ComponentTags.AddUnique(OutpostArcaneTag);
                Light->SetIESTexture(nullptr);
                RegisterHearthLight(Light, bCageSeal ? 0.065f : 0.075f, bCageSeal ? 1.15f : 1.35f);
            }
            else if (Light->ComponentHasTag(TEXT("WitchHut.Light.Hearth")) || Rel.Y < -560.f)
            {
                // Cottage interior stone hearth firebox (warm flickering firelight, rapid natural falloff)
                ConfigureFirebox(Light, 3.7f, 1300.f, false, 0.095f, 1.65f, 3.65f, 780.f);
            }
            else if (Light->ComponentHasTag(TEXT("WitchHut.Light.Chandelier")) || (Rel.Y < -340.f && Rel.Z > 180.f))
            {
                // Cottage central wrought-iron wagon-wheel chandelier (village shop interior pendant standard + IES_PendantCone)
                ConfigureInteriorFixture(Light, 3.4f, 1450.f, false, true, 4.15f, 1020.f, 6.5f);
            }
            else if (Light->ComponentHasTag(TEXT("WitchHut.Light.InteriorCandle")) || Rel.Y < -180.f)
            {
                // Cottage interior study desk / bedside warm candle fill
                ConfigureInteriorFixture(Light, 2.5f, 980.f, false, false, 2.85f, 680.f, 7.0f);
            }
            else if (Light->ComponentHasTag(TEXT("WitchHut.Light.CauldronFire"))
                || Light->ComponentHasTag(TEXT("WitchHut.Light.CauldronBrew"))
                || (Rel.X > 150.f && Rel.Y > 150.f && Rel.Y < 480.f))
            {
                // Outdoor cauldron campfire (Z<60) & Occupied warm cauldron brew glow (Z>=60)
                const bool bIsFire = Light->ComponentHasTag(TEXT("WitchHut.Light.CauldronFire"))
                    || (!Light->ComponentHasTag(TEXT("WitchHut.Light.CauldronBrew")) && Rel.Z < 60.f);
                if (bIsFire)
                {
                    ConfigureFirebox(Light, 3.6f, 1600.f, true, 0.10f, 1.70f, 3.65f, 980.f);
                }
                else
                {
                    ConfigureFirebox(Light, 2.4f, 1300.f, true, 0.065f, 1.25f, 2.75f, 800.f);
                }
            }
            else if (Light->ComponentHasTag(TEXT("WitchHut.Light.Porch")) || (Rel.Y > 0.f && Rel.Y <= 220.f))
            {
                // Cottage exterior porch hanging iron lamp (soft zero-glare 3250K sconce)
                ConfigureOutdoorSconce(Light, 2.35f, 1700.f, 2.65f, 1050.f);
            }
            else if (Light->ComponentHasTag(TEXT("WitchHut.Light.Specimen")) || (Rel.X < -180.f && Rel.Y > 200.f && Rel.Y < 480.f))
            {
                // Occupied outdoor specimen table candle/lantern
                ConfigureOutdoorSconce(Light, 2.15f, 1550.f, 2.45f, 940.f);
            }
            else if (Light->ComponentHasTag(TEXT("WitchHut.Light.GatePost")) || Rel.Y > 750.f)
            {
                // Entrance twin masonry GatePost lanterns (exact LumberMill/Quarry Gate Arch zero-glare standard, warm 3050K!)
                ConfigureOutdoorPost(Light, 2.35f, 2800.f, true, 2.35f, 1620.f, 6800.f);
                Light->SetTemperature(3050.f);
            }
            else
            {
                // Clearing perimeter totem lanterns (Wild) & remaining yard posts
                const bool bWild = Light->ComponentHasTag(TEXT("WitchHut.Wild"));
                ConfigureOutdoorPost(Light, 2.35f, 2600.f, !bWild, 2.40f, 1600.f, 6800.f);
                if (!bWild)
                {
                    Light->SetTemperature(3050.f);
                }
            }
            break;

        case EOutpostCompoundKind::WitchHutFootpath:
            // 6 Normandy timber trail lantern posts (~26 m spacing -> warm rhythmic stepping-stone pools, -58% GPU pixel area!)
            ConfigureOutdoorPost(Light, 2.75f, 3000.f, true, 2.90f, 1950.f, 7600.f);
            break;

        case EOutpostCompoundKind::HunterLodge:
            if (Light->ComponentHasTag(TEXT("HunterCamp.Light.Hearth")))
            {
                // Cabin stone fireplace hearth firebox (warm flickering firelight, k=8.0 rapid falloff)
                ConfigureFirebox(Light, 3.6f, 1250.f, false, 0.095f, 1.65f, 3.55f, 760.f);
            }
            else if (Light->ComponentHasTag(TEXT("HunterCamp.Light.Campfire")))
            {
                // Central courtyard stone-ring campfire firebox (outdoor 24/7 flickering focal hearth)
                ConfigureFirebox(Light, 3.7f, 1600.f, true, 0.105f, 1.75f, 3.70f, 1020.f);
            }
            else if (Light->ComponentHasTag(TEXT("HunterCamp.Light.Chandelier")))
            {
                // Cabin interior main wrought-iron chandelier (village shop interior pendant standard + IES_PendantCone)
                ConfigureInteriorFixture(Light, 3.4f, 1450.f, false, true, 4.15f, 1020.f, 6.5f);
            }
            else if (Light->ComponentHasTag(TEXT("HunterCamp.Light.DeskLamp")))
            {
                // Cabin map table / bunk bedside warm brass lantern fill
                ConfigureInteriorFixture(Light, 2.5f, 980.f, false, false, 2.95f, 700.f, 7.0f);
            }
            else if (Light->ComponentHasTag(TEXT("HunterCamp.Light.Canopy")))
            {
                // Smokehouse butcher bay & SE supply dispatch canopy hanging lanterns
                ConfigureInteriorFixture(Light, 3.1f, 1380.f, true, true, 3.65f, 960.f, 6.8f);
            }
            else if (Light->ComponentHasTag(TEXT("HunterCamp.Light.Porch")))
            {
                // Cabin front porch hanging iron sconce beside antler gable
                ConfigureOutdoorSconce(Light, 2.35f, 1700.f, 2.65f, 1050.f);
            }
            else
            {
                // Gate Arch twin hanging chain lanterns & perimeter courtyard timber lamp posts
                ConfigureOutdoorPost(Light, 2.45f, 2800.f, true, 2.50f, 1680.f, 6800.f);
                Light->SetTemperature(3100.f);
            }
            break;

        case EOutpostCompoundKind::HunterLodgeTrail:
            // 3 Normandy timber trail lantern posts along the 90.5 m Lumber Mill -> Hunting Lodge S-curve road
            ConfigureOutdoorPost(Light, 2.75f, 3000.f, true, 2.85f, 1850.f, 7400.f);
            break;
        }

        Light->ComponentTags.AddUnique(AuthoredSoftTag);
        Light->ComponentTags.AddUnique(OutpostCalibratedTag);
        Light->MarkRenderStateDirty();
        ++CalibratedCount;
    }

    if (CalibratedCount > 0)
    {
        UE_LOG(LogTemp, Display, TEXT("OUTPOST_LIGHTING calibrated actor=%s kind=%d lights=%d"),
            *CompoundActor->GetName(), static_cast<int32>(Kind), CalibratedCount);
    }
}

void UVillageInteriorLighting::ApplyVolumetricBudget(UPointLightComponent* Light)
{
    if (!Light) return;
    Light->SetVolumetricScatteringIntensity(GInteriorLightVolumetric != 0 ? .08f : 0.f);
}

void UVillageInteriorLighting::ApplyAppearance(UPointLightComponent* Light)
{
    if (!Light) return;
    if (Light->GetNetMode() == NM_DedicatedServer)
    {
        Light->SetVisibility(false);
        Light->SetCastShadows(false);
        return;
    }
    const bool bAlreadySoft = Light->ComponentHasTag(AuthoredSoftTag)
        || (!Light->bUseInverseSquaredFalloff && Light->IntensityUnits == ELightUnits::Unitless && Light->Intensity <= 30.f);
    if (!bAlreadySoft)
    {
        Configure(Light, 1.f);
        return;
    }
    Light->SetCastShadows(GInteriorLightShadows != 0);
    Light->SetVolumetricScatteringIntensity(GInteriorLightVolumetric != 0 ? .025f : 0.f);
    const bool bNatural = IsNaturalFalloffEnabled();
    const float TargetMaxDraw = bNatural ? 4800.f : 5600.f;
    if (Light->MaxDrawDistance <= 0.f || Light->MaxDrawDistance > TargetMaxDraw)
    {
        Light->SetMaxDrawDistance(TargetMaxDraw);
        Light->SetMaxDistanceFadeRange(bNatural ? 800.f : 900.f);
    }
    const FString Name = Light->GetName();
    const bool bFirebox = Name.Contains(TEXT("Hearth")) || Name.Contains(TEXT("Oven"))
        || Name.Contains(TEXT("Fire")) || Name.Contains(TEXT("Forge"))
        || (Light->AttenuationRadius <= 750.f && Light->LightColor.B < 95);
    if (bFirebox)
    {
        if (bNatural && !Light->bUseInverseSquaredFalloff && Light->LightFalloffExponent < 6.0f)
        {
            Light->SetLightFalloffExponent(7.5f);
            Light->SetAttenuationRadius(FMath::Min(Light->AttenuationRadius, 720.f));
        }
        RegisterHearthLight(Light, 0.095f, 1.65f);
    }
    ApplyPendantIES(Light);
}

void UVillageInteriorLighting::RegisterHearthLight(UPointLightComponent* Light, float Amplitude, float FreqHz)
{
    if (!Light) return;
    AActor* Owner = Light->GetOwner();
    if (!Owner || Owner->GetNetMode() == NM_DedicatedServer) return;
    auto* Comp = Owner->FindComponentByClass<UVillageHearthFlickerComponent>();
    if (!Comp)
    {
        Comp = NewObject<UVillageHearthFlickerComponent>(Owner, TEXT("VillageHearthFlicker"), RF_Transient);
        Owner->AddInstanceComponent(Comp);
        Comp->RegisterComponent();
    }
    Comp->AddLight(Light, Amplitude, FreqHz);
}

UVillageHearthFlickerComponent::UVillageHearthFlickerComponent()
{
    PrimaryComponentTick.bCanEverTick = true;
    PrimaryComponentTick.TickInterval = 0.075f;
    PrimaryComponentTick.bAllowTickOnDedicatedServer = false;
}

void UVillageHearthFlickerComponent::AddLight(UPointLightComponent* Light, float Amplitude, float FreqHz)
{
    if (!Light) return;
    for (const FEntry& Existing : Entries)
    {
        if (Existing.Light.Get() == Light)
        {
            return;
        }
    }
    const FVector Loc = Light->GetComponentLocation();
    const float Seed = FMath::Sin(Loc.X * 0.023f + Loc.Y * 0.041f + Loc.Z * 0.019f) * 43758.5453f;
    FEntry E;
    E.Light = Light;
    E.BaseIntensity = Light->Intensity;
    E.BaseColor = FLinearColor(Light->LightColor);
    E.Amplitude = FMath::Clamp(Amplitude, 0.01f, 0.25f);
    E.FreqHz = FMath::Clamp(FreqHz, 0.4f, 4.0f);
    E.Phase = (Seed - FMath::FloorToFloat(Seed)) * 2.0f * PI;
    Entries.Add(E);
}

void UVillageHearthFlickerComponent::TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction)
{
    Super::TickComponent(DeltaTime, TickType, ThisTickFunction);
    if (Entries.IsEmpty() || GetNetMode() == NM_DedicatedServer) return;
    UWorld* World = GetWorld();
    if (!World) return;

    const double Now = World->GetTimeSeconds();
    if (Now >= NextRangeCheckAt)
    {
        NextRangeCheckAt = Now + 0.5;
        bool bHasView = false;
        const FVector Anchor = GetOwner() ? GetOwner()->GetActorLocation() : FVector::ZeroVector;
        const double Dist = VillagePresentationView::BudgetDistance(*World, Anchor, 0., &bHasView);
        bNearby = !bHasView || Dist <= 2800.0;
    }
    if (!bNearby) return;

    static const auto* CVarFlicker = IConsoleManager::Get().FindConsoleVariable(TEXT("fps.Hills.LivingFireFlicker"));
    const bool bEnabled = !CVarFlicker || CVarFlicker->GetInt() != 0;

    for (int32 I = Entries.Num() - 1; I >= 0; --I)
    {
        FEntry& E = Entries[I];
        UPointLightComponent* Light = E.Light.Get();
        if (!IsValid(Light))
        {
            Entries.RemoveAtSwap(I);
            continue;
        }
        if (!Light->IsVisible()) continue;
        if (!bEnabled)
        {
            Light->SetIntensity(E.BaseIntensity);
            Light->SetLightColor(E.BaseColor);
            continue;
        }
        E.Phase = FMath::Fmod(E.Phase + DeltaTime * E.FreqHz * 2.0f * PI, 2.0f * PI * 100.0f);
        const float Wave = 0.65f * FMath::Sin(E.Phase) + 0.35f * FMath::Sin(1.67f * E.Phase + 1.4f);
        Light->SetIntensity(E.BaseIntensity * (1.0f + E.Amplitude * Wave));
        if (E.BaseColor.R >= E.BaseColor.G)
        {
            const float WarmShift = 0.08f * Wave;
            const FLinearColor Col(
                E.BaseColor.R,
                FMath::Clamp(E.BaseColor.G + WarmShift, 0.15f, 0.95f),
                FMath::Clamp(E.BaseColor.B + WarmShift * 0.7f, 0.03f, 0.75f));
            Light->SetLightColor(Col);
        }
        else
        {
            // Preserve cool emerald/arcane magic hues (e.g. WitchHut wild cauldron & cage seal) with gentle luminance shimmer only.
            const float Pulse = 0.04f * Wave;
            const FLinearColor Col(
                FMath::Clamp(E.BaseColor.R + Pulse * 0.5f, 0.05f, 1.0f),
                FMath::Clamp(E.BaseColor.G + Pulse, 0.15f, 1.0f),
                FMath::Clamp(E.BaseColor.B + Pulse * 0.7f, 0.05f, 1.0f));
            Light->SetLightColor(Col);
        }
    }
}
