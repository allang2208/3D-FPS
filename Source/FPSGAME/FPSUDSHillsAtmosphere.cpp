#include "FPSUDSBridgeComponent.h"
#include "WorldGeneration/ForestVillageMap.h"
#include "Components/VolumetricCloudComponent.h"
#include "Components/ExponentialHeightFogComponent.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/PostProcessComponent.h"
#include "Components/SkyAtmosphereComponent.h"
#include "Components/SkyLightComponent.h"
#include "Engine/DirectionalLight.h"
#include "Engine/ExponentialHeightFog.h"
#include "Engine/Level.h"
#include "Engine/PostProcessVolume.h"
#include "Engine/SkyLight.h"
#include "Engine/World.h"
#include "HAL/IConsoleManager.h"
#include "Kismet/GameplayStatics.h"
#include "UObject/UnrealType.h"

namespace HillsAtmosphere
{
static float GHillsVolumetricFogDistanceCm = 18000.f;
static FAutoConsoleVariableRef CVarHillsVolumetricFogDistanceCm(
    TEXT("fps.Hills.VolumetricFogDistanceCm"),
    GHillsVolumetricFogDistanceCm,
    TEXT("Volumetric fog froxel range (cm) on temperate hills main map (default 18000 cm / 180 m, tightened from 600 m for sharper near-field mist and lower GPU froxel cost)."),
    ECVF_Default);
static float GHillsNightExposureBias = -0.32f;
static FAutoConsoleVariableRef CVarHillsNightExposureBias(
    TEXT("fps.Hills.NightExposureBias"),
    GHillsNightExposureBias,
    TEXT("Default UDS Night Exposure Bias on hills/village maps (default -0.32, keeps night skies dark and lamp pools warm & soft without washout)."),
    ECVF_Default);
static int32 GHedgeMazeDarkAtmosphere = 1;
static FAutoConsoleVariableRef CVarHedgeMazeDarkAtmosphere(
    TEXT("fps.HedgeMaze.DarkAtmosphere"),
    GHedgeMazeDarkAtmosphere,
    TEXT("Enable brooding dark overcast gothic horror atmosphere on L_HedgeMaze_Subject while keeping live Temperate Hills UDS sky, day/night cycle and rain weather (1=on, 0=legacy sunny hills)."),
    ECVF_Default);

FNumericProperty* Number(AActor* Sky,const TCHAR* Name)
{
    auto* P=CastField<FNumericProperty>(Sky->GetClass()->FindPropertyByName(Name));
    return P&&P->IsFloatingPoint()?P:nullptr;
}
void SetDefaultNumber(AActor* Sky,const TCHAR* Name,double Value)
{
    if(auto* P=Number(Sky,Name))
    {
        void* Address=P->ContainerPtrToValuePtr<void>(Sky);
        const double Default=P->GetFloatingPointPropertyValue(P->ContainerPtrToValuePtr<void>(Sky->GetClass()->GetDefaultObject()));
        if(FMath::IsNearlyEqual(P->GetFloatingPointPropertyValue(Address),Default,.000001))
            P->SetFloatingPointPropertyValue(Address,Value);
    }
}
void ApplyStudyFog(AActor* Sky, UExponentialHeightFogComponent* Active, const UExponentialHeightFogComponent* Study)
{
    // Set the clear-weather inputs that UDS itself uses for each time/weather update.
    auto SetInput=[Sky](const TCHAR* Name, double Value)
    {
        if(auto* P=Number(Sky,Name))
            P->SetFloatingPointPropertyValue(P->ContainerPtrToValuePtr<void>(Sky),Value);
    };
    // The streaming callback may arrive after the sky has already started. Use the
    // authored R3 values until the source is available, including its voxel range.
    const float Start=Study ? Study->StartDistance : 0.f;
    const float Range=Study ? Study->VolumetricFogDistance : 6000.f;
    const float Extinction=Study ? Study->VolumetricFogExtinctionScale : 1.f;
    SetInput(TEXT("Base Fog Density"),Study ? Study->FogDensity : .02f);
    SetInput(TEXT("Base Height Fog Falloff"),Study ? Study->FogHeightFalloff : .2f);
    SetInput(TEXT("Fog Density Daytime Mutliplier"),1.);
    SetInput(TEXT("Min Fog Start Distance"),Start);
    SetInput(TEXT("Max Fog Start Distance"),Start);
    SetInput(TEXT("Volumetric Fog Distance"),Range);
    SetInput(TEXT("Volumetric Fog Extinction"),Extinction);
    Active->SetStartDistance(Start);
    Active->SetVolumetricFogDistance(Range);
    Active->SetVolumetricFogExtinctionScale(Extinction);
    Active->SetVolumetricFogScatteringDistribution(Study ? Study->VolumetricFogScatteringDistribution : .2f);
    Active->SetVolumetricFogStartDistance(Study ? Study->VolumetricFogStartDistance : 0.f);
}
void SetBool(AActor* Sky,const TCHAR* Name,bool Value)
{
    if(auto* P=CastField<FBoolProperty>(Sky->GetClass()->FindPropertyByName(Name)))P->SetPropertyValue_InContainer(Sky,Value);
}

void ReleaseStudyLighting(AActor* Sky)
{
    // The seed-study map predates UDS. Its fixed sun and captured sky must not
    // continue illuminating midnight alongside UDS's sun/moon pair. Only touch
    // the three persistent actors created by build_temperate_hills.py.
    ULevel* Level=Sky->GetWorld()->PersistentLevel;
    auto Release=[Sky](AActor* Actor,USceneComponent* Component,const TCHAR* CustomField)
    {
        if(!Actor||!Component)return;
        if(CustomField)
            if(auto* Property=CastField<FObjectPropertyBase>(Sky->GetClass()->FindPropertyByName(CustomField)))
                if(Property->GetObjectPropertyValue_InContainer(Sky)==Actor)return;
        Component->SetVisibility(false,true);
        Component->SetHiddenInGame(true,true);
        UE_LOG(LogTemp,Display,TEXT("UDSBridge: retired hills study lighting %s"),*Actor->GetName());
    };
    if(auto* Sun=FindObject<ADirectionalLight>(Level,TEXT("DirectionalLight_0")))
        Release(Sun,Sun->FindComponentByClass<UDirectionalLightComponent>(),TEXT("Custom Sun Light Actor"));
    if(auto* Ambient=FindObject<ASkyLight>(Level,TEXT("SkyLight_0")))
        Release(Ambient,Ambient->GetLightComponent(),TEXT("Custom Sky Light Actor"));
    if(auto* Atmosphere=FindObject<ASkyAtmosphere>(Level,TEXT("SkyAtmosphere_0")))
        Release(Atmosphere,Atmosphere->FindComponentByClass<USkyAtmosphereComponent>(),nullptr);
}
}

void UFPSUDSBridgeComponent::ReleaseForestSampleLighting(ULevel* Level)
{
    if(!Level || !Level->GetOutermost()->GetName().EndsWith(TEXT("L_ForestPathForest"))) return;
    auto* Sky=SkyActor.Get();
    if(!Sky) return;
    const auto* Binding=CastField<FObjectPropertyBase>(Sky->GetClass()->FindPropertyByName(TEXT("Height Fog Component")));
    auto* Active=Binding?Cast<UExponentialHeightFogComponent>(Binding->GetObjectPropertyValue_InContainer(Sky)):nullptr;
    if(!Active) return;
    for(AActor* Actor:Level->Actors)
    {
        if(!IsValid(Actor)) continue;
        if(const auto* Study=Cast<AExponentialHeightFog>(Actor))
        {
            auto* Source=Study->GetComponent();
            if(Source && Actor->GetFName()==TEXT("ExponentialHeightFog_0"))
                HillsAtmosphere::ApplyStudyFog(Sky,Active,Source);
            if(Source==Active) continue;
        }
        if(auto* Post=Cast<APostProcessVolume>(Actor))
        {
            if(Post->GetFName()==TEXT("PostProcessVolume_0")) Post->bEnabled=false;
        }
        else if(Actor->IsA<ADirectionalLight>() || Actor->IsA<ASkyLight>() || Actor->IsA<ASkyAtmosphere>() ||
            Actor->IsA<AVolumetricCloud>() || Actor->IsA<AExponentialHeightFog>())
        {
            Actor->SetActorHiddenInGame(true);
            if(auto* Root=Actor->GetRootComponent()) Root->SetVisibility(false,true);
        }
    }
}

void UFPSUDSBridgeComponent::ConfigureHillsAtmosphere()
{
    if(bHillsAtmosphereConfigured)return;
    auto* Sky=SkyActor.Get();
    if(!Sky||!Sky->HasActorBegunPlay())return;
    const FString Map=UGameplayStatics::GetCurrentLevelName(this,true);
    const bool bDayNightMap=Map==TEXT("DayNight_Lighting");
    const bool bHedgeMazeMap=Map==TEXT("L_HedgeMaze_Subject");
    if(!ForestVillageMap::HasVillage(Map) && !bDayNightMap && !bHedgeMazeMap) { bHillsAtmosphereConfigured=true; return; }
    if(!ForestVillageMap::Is(GetWorld()) && !bDayNightMap && !bHedgeMazeMap) HillsAtmosphere::ReleaseStudyLighting(Sky);

    auto* Custom=CastField<FObjectPropertyBase>(Sky->GetClass()->FindPropertyByName(TEXT("Custom Height Fog Actor")));
    auto* Component=CastField<FObjectPropertyBase>(Sky->GetClass()->FindPropertyByName(TEXT("Height Fog Component")));
    auto* Configure=Sky->FindFunction(TEXT("Configure Height Fog with Feature Toggle"));
    if(!Custom||!Component||!Configure||Configure->NumParms!=0)
    {
        bHillsAtmosphereConfigured=true; // The class has no compatible handoff function.
        UE_LOG(LogTemp,Warning,TEXT("UDSBridge: hills height-fog handoff interface unavailable; retaining native sky settings"));
        return;
    }
    auto* PreviousFog=Cast<UExponentialHeightFogComponent>(Component->GetObjectPropertyValue_InContainer(Sky));
    auto* FogActor=Cast<AExponentialHeightFog>(Custom->GetObjectPropertyValue_InContainer(Sky));
    if(bHedgeMazeMap && HillsAtmosphere::GHedgeMazeDarkAtmosphere != 0)
    {
        // Hedge Maze Dungeon Entry Camp (L_HedgeMaze_Subject): retain live Temperate Hills UDS sky,
        // day/night cycle and rain weather, while suppressing harsh midday sun glare into diffused
        // brooding overcast twilight + low-lying eerie cold courtyard mist and disarming UDS MinEV100=-10
        // auto-exposure washout so HM_Camp_FilmicPPV holds dark horror contrast cleanly!
        if(!FogActor)
        {
            FogActor = FindObject<AExponentialHeightFog>(GetWorld()->PersistentLevel, TEXT("ExponentialHeightFog_0"));
            if(FogActor && FogActor->IsA(Custom->PropertyClass))
            {
                Custom->SetObjectPropertyValue_InContainer(Sky, FogActor);
            }
        }
        HillsAtmosphere::SetDefaultNumber(Sky, TEXT("Sun Light Intensity"), 2.15);
        // The hedge courtyard needs diffuse sky in the 9.6 m cuttings and a separate
        // silver edge on the canopy. UDS still modulates both with cloud and phase.
        HillsAtmosphere::SetDefaultNumber(Sky, TEXT("Sky Light Intensity"), 0.72);
        HillsAtmosphere::SetDefaultNumber(Sky, TEXT("Moon Light Intensity"), 0.43);
        HillsAtmosphere::SetDefaultNumber(Sky, TEXT("Moon Indirect Lighting Intensity"), 1.32);
        HillsAtmosphere::SetDefaultNumber(Sky, TEXT("Moon Source Angle Scale"), 2.30);
        HillsAtmosphere::SetDefaultNumber(Sky, TEXT("Moon Source Angle Softness"), 0.76);
        // Shape the upper veil and soften its shadows without taking cloud cover
        // or the moon phase away from the weather manager.
        HillsAtmosphere::SetDefaultNumber(Sky, TEXT("Cloud Wisps Opacity (Clear)"), .34);
        HillsAtmosphere::SetDefaultNumber(Sky, TEXT("Cloud Wisps Opacity (Cloudy)"), .68);
        HillsAtmosphere::SetDefaultNumber(Sky, TEXT("Cloud Wisps Color Intensity"), 1.21);
        HillsAtmosphere::SetDefaultNumber(Sky, TEXT("Cloud Shadows Softness"), .24);
        HillsAtmosphere::SetDefaultNumber(Sky, TEXT("Cloud Shadows Intensity When Sunny"), .61);
        HillsAtmosphere::SetDefaultNumber(Sky, TEXT("Volumetric Cloud Ambient Light Intensity"), 1.17);
        HillsAtmosphere::SetDefaultNumber(Sky, TEXT("Sun Source Angle Scale"), 2.60);
        HillsAtmosphere::SetDefaultNumber(Sky, TEXT("Sun Source Angle Softness"), 0.92);
        HillsAtmosphere::SetDefaultNumber(Sky, TEXT("Exposure Bias Day"), -0.58);
        HillsAtmosphere::SetDefaultNumber(Sky, TEXT("Exposure Bias Dawn/Dusk"), -0.68);
        HillsAtmosphere::SetDefaultNumber(Sky, TEXT("Exposure Bias Cloudy"), -0.52);
        HillsAtmosphere::SetDefaultNumber(Sky, TEXT("Exposure Bias Night"), -0.60);
        HillsAtmosphere::SetDefaultNumber(Sky, TEXT("Base Fog Density"), 0.026);
        HillsAtmosphere::SetDefaultNumber(Sky, TEXT("Base Height Fog Falloff"), 0.30);
        HillsAtmosphere::SetDefaultNumber(Sky, TEXT("Fog Density Daytime Mutliplier"), 1.05);
        HillsAtmosphere::SetDefaultNumber(Sky, TEXT("Fog Density Nighttime Multiplier"), 1.25);
        HillsAtmosphere::SetDefaultNumber(Sky, TEXT("Min Fog Start Distance"), 120.0);
        HillsAtmosphere::SetDefaultNumber(Sky, TEXT("Max Fog Start Distance"), 160.0);
        HillsAtmosphere::SetDefaultNumber(Sky, TEXT("Volumetric Fog Distance"), 7500.0);
        HillsAtmosphere::SetDefaultNumber(Sky, TEXT("Volumetric Fog Extinction"), 1.48);
        HillsAtmosphere::SetBool(Sky, TEXT("Use Volumetric Fog"), true);

        if(GetNetMode() != NM_DedicatedServer)
        {
            TInlineComponentArray<UPostProcessComponent*> UdsPPComps;
            Sky->GetComponents<UPostProcessComponent>(UdsPPComps);
            for(UPostProcessComponent* PPC : UdsPPComps)
            {
                if(!IsValid(PPC)) continue;
                PPC->Priority = 0.0f;
                PPC->Settings.bOverride_AutoExposureMinBrightness = false;
                PPC->Settings.bOverride_AutoExposureMaxBrightness = false;
                PPC->Settings.bOverride_AutoExposureBias = false;
                PPC->Settings.AutoExposureMinBrightness = -0.55f;
                PPC->Settings.AutoExposureMaxBrightness = 1.35f;
                PPC->Settings.AutoExposureBias = -0.42f;
                PPC->bEnabled = false;
            }
        }

        Sky->ProcessEvent(Configure, nullptr);
        auto* Fog = Cast<UExponentialHeightFogComponent>(Component->GetObjectPropertyValue_InContainer(Sky));
        bHillsAtmosphereConfigured = true;
        if(Fog)
        {
            Fog->SetFogInscatteringColor(FLinearColor(0.032f, 0.049f, 0.068f, 1.0f));
            Fog->SetFogMaxOpacity(0.80f);
            Fog->SetStartDistance(120.f);
            Fog->SetVolumetricFog(true);
            Fog->SetVolumetricFogDistance(7500.f);
            Fog->SetVolumetricFogExtinctionScale(1.48f);
            Fog->SetVolumetricFogScatteringDistribution(0.49f);
            Fog->SetVolumetricFogStartDistance(100.f);
            // Low-lying creeping courtyard & maze ground mist pooling around ankles & corridor entrance!
            FExponentialHeightFogData GroundMist;
            // Denser at the foot of the hedges; fall away faster above the paving.
            GroundMist.FogDensity = 0.058f;
            GroundMist.FogHeightFalloff = 1.65f;
            GroundMist.FogHeightOffset = -12.f;
            Fog->SetSecondFogData(GroundMist);
            const auto* CVar = IConsoleManager::Get().FindConsoleVariable(TEXT("r.VolumetricFog"));
            HillsAtmosphere::SetBool(Sky, TEXT("Volumetric Fog Active"), Fog->IsVisible() && (!CVar || CVar->GetBool()));
        }
        if(auto* Atmosphere = Sky->FindComponentByClass<USkyAtmosphereComponent>())
        {
            if(GetNetMode() != NM_DedicatedServer)
            {
                Atmosphere->SetGroundAlbedo(FColor(22, 30, 28, 255));
                Atmosphere->SetAerialPespectiveViewDistanceScale(0.85f);
            }
        }
        UE_LOG(LogTemp, Display, TEXT("UDSBridge: hedge maze brooding dark overcast Hills atmosphere enabled, fog=%s"),
            Fog ? *Fog->GetPathName() : TEXT("None"));
        return;
    }
    // This is the persistent actor authored by build_temperate_hills.py. Resolve
    // its stable level identity on each peer; do not pick an arbitrary fog actor
    // from streamed levels, local mist effects or iterator order.
    if(!FogActor)
    {
        FogActor=FindObject<AExponentialHeightFog>(GetWorld()->PersistentLevel,TEXT("ExponentialHeightFog_0"));
        if(FogActor&&FogActor->IsA(Custom->PropertyClass))Custom->SetObjectPropertyValue_InContainer(Sky,FogActor);
    }
    // A restrained clear-weather forest baseline. UDS still owns weather and
    // day/night modulation; explicit authored UDS tuning takes precedence.
    HillsAtmosphere::SetDefaultNumber(Sky,TEXT("Sun Light Intensity"),5.6);
    HillsAtmosphere::SetDefaultNumber(Sky,TEXT("Sky Light Intensity"),.85);
    HillsAtmosphere::SetDefaultNumber(Sky,TEXT("Sun Source Angle Scale"),1.15);
    HillsAtmosphere::SetDefaultNumber(Sky,TEXT("Sun Source Angle Softness"),.65);
    HillsAtmosphere::SetDefaultNumber(Sky,TEXT("Exposure Bias Day"),-.12);
    HillsAtmosphere::SetDefaultNumber(Sky,TEXT("Exposure Bias Dawn/Dusk"),-.18);
    HillsAtmosphere::SetDefaultNumber(Sky,TEXT("Exposure Bias Cloudy"),-.05);
    HillsAtmosphere::SetDefaultNumber(Sky,TEXT("Exposure Bias Night"),double(HillsAtmosphere::GHillsNightExposureBias));
    const bool bForestVillage=ForestVillageMap::Is(GetWorld());
    if(!bForestVillage)
    {
        HillsAtmosphere::SetDefaultNumber(Sky,TEXT("Base Fog Density"),.0058);
        HillsAtmosphere::SetDefaultNumber(Sky,TEXT("Base Height Fog Falloff"),.24);
        HillsAtmosphere::SetDefaultNumber(Sky,TEXT("Fog Density Daytime Mutliplier"),.85);
        HillsAtmosphere::SetDefaultNumber(Sky,TEXT("Max Fog Start Distance"),10000.);
        // Tighten froxel depth from 600 m -> 180 m (3.3x sharper near-field mist & lower GPU cost; village lamp cones handled by VolumetricConeISM).
        const double TargetVolDist = FMath::Clamp(double(HillsAtmosphere::GHillsVolumetricFogDistanceCm), 6000., 60000.);
        HillsAtmosphere::SetDefaultNumber(Sky,TEXT("Volumetric Fog Distance"),TargetVolDist);
        HillsAtmosphere::SetDefaultNumber(Sky,TEXT("Volumetric Fog Extinction"),.85);
    }
    HillsAtmosphere::SetDefaultNumber(Sky,TEXT("Fog Density Nighttime Multiplier"),1.10);
    HillsAtmosphere::SetBool(Sky,TEXT("Use Volumetric Fog"),true);

    // Release only the legacy seed-study fixed exposure, leaving custom grades
    // alone. UDS then adapts continuously between clearings and shaded woodland.
    if(auto* Post=FindObject<APostProcessVolume>(GetWorld()->PersistentLevel,TEXT("PostProcessVolume_0")))
    {
        auto& S=Post->Settings;
        if(S.bOverride_AutoExposureMinBrightness&&S.bOverride_AutoExposureMaxBrightness
            &&FMath::IsNearlyEqual(S.AutoExposureMinBrightness,1.f)&&FMath::IsNearlyEqual(S.AutoExposureMaxBrightness,1.f))
        {S.bOverride_AutoExposureMinBrightness=false;S.bOverride_AutoExposureMaxBrightness=false;}
    }

    // The native handoff updates Height Fog Component and hides the built-in fog
    // when using a custom actor. Do not call Static Properties - Height Fog:
    // it also writes global rendering CVars, outside this scene-only migration.
    Sky->ProcessEvent(Configure,nullptr);
    auto* Fog=Cast<UExponentialHeightFogComponent>(Component->GetObjectPropertyValue_InContainer(Sky));
    if(!Fog)return;
    bHillsAtmosphereConfigured=true;
    if(PreviousFog&&PreviousFog!=Fog)
    {
        Fog->SetFogInscatteringColor(PreviousFog->FogInscatteringLuminance);
        Fog->SetDirectionalInscatteringColor(PreviousFog->DirectionalInscatteringLuminance);
    }
    Fog->SetVolumetricFog(true);
    if(auto* P=HillsAtmosphere::Number(Sky,TEXT("Volumetric Fog Distance")))
        Fog->SetVolumetricFogDistance(P->GetFloatingPointPropertyValue(P->ContainerPtrToValuePtr<void>(Sky)));
    if(auto* P=HillsAtmosphere::Number(Sky,TEXT("Volumetric Fog Extinction")))
        Fog->SetVolumetricFogExtinctionScale(P->GetFloatingPointPropertyValue(P->ContainerPtrToValuePtr<void>(Sky)));
    Fog->SetFogCutoffDistance(1000000.f);
    Fog->SetVolumetricFogScatteringDistribution(.45f);
    Fog->SetVolumetricFogStartDistance(300.f);
    if(bForestVillage)
    {
        HillsAtmosphere::ApplyStudyFog(Sky,Fog,nullptr);
        for(ULevel* Level:GetWorld()->GetLevels()) ReleaseForestSampleLighting(Level);
    }
    const auto* CVar=IConsoleManager::Get().FindConsoleVariable(TEXT("r.VolumetricFog"));
    HillsAtmosphere::SetBool(Sky,TEXT("Volumetric Fog Active"),Fog->IsVisible()&&(!CVar||CVar->GetBool()));
    if(auto* Atmosphere=Sky->FindComponentByClass<USkyAtmosphereComponent>())Atmosphere->SetAerialPespectiveViewDistanceScale(.95f);
    UE_LOG(LogTemp,Display,TEXT("UDSBridge: hills atmosphere owned by UDS, fog=%s, volumetric distance=%.0f"),
        *Fog->GetPathName(),Fog->VolumetricFogDistance);
}
