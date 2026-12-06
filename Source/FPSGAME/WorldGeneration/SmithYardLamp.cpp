#include "SmithYardLamp.h"
#include "VillageInteriorLighting.h"
#include "../FPSWeatherManager.h"
#include "../Weapons/Staff/StaffIlluminationProfile.h"
#include "Components/ChildActorComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/PointLightComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/TextureLightProfile.h"
#include "Engine/World.h"
#include "HAL/IConsoleManager.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "UObject/ConstructorHelpers.h"

namespace
{
TAutoConsoleVariable<float> CVarShopWallLampRadiusCm(
    TEXT("fps.Hills.ShopWallLampRadiusCm"),
    780.f,
    TEXT("Exterior shop wall sconce natural attenuation radius in cm (default 780 cm with k=6.5 cuts LightGrid volume ~59% and stops wall bleed into Tavern 1F; set 1050 to restore legacy tail)."),
    ECVF_Default);
}

const FName AVillageShopChainLamp::AlwaysLit(TEXT("VillageShop.ChainLamp.Lit"));
const FName AVillageShopChainLamp::Unlit(TEXT("VillageShop.ChainLamp.Cold"));

AVillageShopChainLamp::AVillageShopChainLamp()
{
    static ConstructorHelpers::FObjectFinder<UStaticMesh> Lantern(TEXT("/Game/UnrealNormandy/StaticMeshes/SM_Props_Lantern_02A"));
    static ConstructorHelpers::FObjectFinder<UStaticMesh> Chain(TEXT("/Game/UndergroundTunnel/Meshes/Props/SM_ChainLink01a"));
    static ConstructorHelpers::FObjectFinder<UStaticMesh> Bar(TEXT("/Engine/BasicShapes/Cylinder"));
    static ConstructorHelpers::FObjectFinder<UMaterialInterface> WickMaterial(TEXT("/Game/WorldGeneration/TemperateHills/ShopLighting/MI_StaffLampWick"));
    static ConstructorHelpers::FObjectFinder<UMaterialInterface> Iron(TEXT("/Game/WorldGeneration/TemperateHills/VillageCarpenter/Props/Surfaces/M_CarpenterIron"));
    static ConstructorHelpers::FObjectFinder<UTextureLightProfile> SconceIES(TEXT("/Game/WorldGeneration/TemperateHills/ShopLighting/IES/IES_SconceWash.IES_SconceWash"));

    auto MakeIronwork=[&](FName Name,UStaticMesh* Mesh)
    {
        auto* Part=CreateDefaultSubobject<UInstancedStaticMeshComponent>(Name);
        Part->SetupAttachment(SceneRoot);
        Part->SetStaticMesh(Mesh);
        Part->SetMaterial(0,Iron.Object);
        Part->SetCollisionProfileName(TEXT("NoCollision"));
        Part->SetGenerateOverlapEvents(false);
        Part->SetCanEverAffectNavigation(false);
        Part->SetReceivesDecals(false);
        Part->SetCastShadow(false);
        Part->SetVisibleInRayTracing(false);
        Part->SetAffectDistanceFieldLighting(false);
        Part->bAffectDynamicIndirectLighting=false;
        Part->SetCullDistances(0,4000);
        return Part;
    };
    auto* Bracket=MakeIronwork(TEXT("RivetedBracket"),Bar.Object);
    auto Rod=[&](FVector A,FVector B,double Diameter)
    {
        const FVector Axis=B-A;
        Bracket->AddInstance(FTransform(FQuat::FindBetweenNormals(FVector::UpVector,Axis.GetSafeNormal()),
            (A+B)*.5,FVector(Diameter,Diameter,Axis.Size())*.01));
    };
    Rod({-2,0,0},{3,0,0},12.);
    Rod({2,0,-4},{4,0,-4},1.7);
    Rod({2,0,4},{4,0,4},1.7);
    Rod({0,0,0},{41,0,0},3.);
    Rod({0,0,-16},{32,0,0},2.4);
    auto* Links=MakeIronwork(TEXT("HangingChain"),Chain.Object);
    if (Chain.Object)
    {
        const FBox Box=Chain.Object->GetBoundingBox();
        const double Scale=13./FMath::Max(1.,Box.GetSize().X);
        const FQuat Plumb=FRotator(90,0,0).Quaternion();
        for (int32 I=0;I<3;++I)
        {
            const FVector Mid(39,0,-6.-I*12.);
            const FQuat Hang=FQuat(FVector::UpVector,(I%2)*HALF_PI)*Plumb;
            Links->AddInstance(FTransform(Hang,Mid-Hang.RotateVector(Box.GetCenter()*Scale),FVector(Scale)));
        }
    }

    BodyMesh=Lantern.Object;
    BodyMaterial=WickMaterial.Object;
    TorchBody->SetStaticMesh(BodyMesh);
    TorchBody->SetMaterial(0,BodyMaterial);
    TorchBody->SetCollisionProfileName(TEXT("NoCollision"));
    TorchBody->SetGenerateOverlapEvents(false);
    TorchBody->SetReceivesDecals(false);
    TorchBody->SetCastShadow(false);
    TorchBody->SetVisibleInRayTracing(false);
    TorchBody->SetAffectDistanceFieldLighting(false);
    TorchBody->SetCullDistance(4800.f);
    if (BodyMesh)
    {
        const FBox Box=BodyMesh->GetBoundingBox();
        const double Scale=32./FMath::Max(1.,Box.GetSize().Z);
        const FVector Top(Box.GetCenter().X,Box.GetCenter().Y,Box.Max.Z);
        TorchBody->SetRelativeTransform(FTransform(FQuat::Identity,FVector(39,0,-36)-Top*Scale,FVector(Scale)));
    }
    FlameSystem=nullptr;
    bEnableFlame=false;
    LightOffset=FVector(39,0,-68.+.46*32.);
    bLightUseInverseSquaredFalloff=false;
    LightFalloffExponent=UVillageInteriorLighting::InteriorFalloffExponent;
    LightSourceRadius=UVillageInteriorLighting::InteriorSourceRadiusCm;
    LightSoftSourceRadius=UVillageInteriorLighting::InteriorSoftSourceRadiusCm;
    LightInverseExposureBlend=0.80f;
    LightLumens=UVillageInteriorLighting::FullLumens();
    LightColor=UVillageInteriorLighting::GlowTint();
    LightRadiusCm=UVillageInteriorLighting::InteriorRadiusCm;
    bLightCastsShadows=false;
    FlickerAmplitude=0.f;
    PrimaryActorTick.TickInterval=.1f;
    TorchLight->SetMaxDrawDistance(3800.f);
    TorchLight->SetMaxDistanceFadeRange(850.f);
    if (SconceIES.Object)
    {
        TorchLight->SetIESTexture(SconceIES.Object);
        TorchLight->bUseIESBrightness=false;
        TorchLight->SetRelativeRotation(FRotator(-90.f,0.f,0.f));
    }
}

void AVillageShopChainLamp::ApplyFalloffProfile(bool bNatural, bool bExteriorSconce)
{
    LastNaturalFalloffCvar = bNatural ? 1 : 0;
    if (bExteriorSconce)
    {
        if (bNatural)
        {
            const float RadiusCm = FMath::Clamp(CVarShopWallLampRadiusCm.GetValueOnGameThread(), 450.f, 1450.f);
            LastShopWallLampRadiusCm = RadiusCm;
            const bool bTightProfile = (RadiusCm < 950.f);
            LightLumens = bTightProfile ? 2.95f : 2.85f;
            LightRadiusCm = RadiusCm;
            LightFalloffExponent = bTightProfile ? 6.5f : 7.5f;
            LightSourceRadius = 22.f;
            LightSoftSourceRadius = 40.f;
            LightInverseExposureBlend = 0.76f;
        }
        else
        {
            LightLumens = 3.6f * 0.62f;
            LightRadiusCm = 1450.f;
            LightFalloffExponent = 3.8f;
            LightSourceRadius = 28.f;
            LightSoftSourceRadius = 48.f;
            LightInverseExposureBlend = 0.78f;
        }
        if (TorchLight)
        {
            TorchLight->SetAttenuationRadius(LightRadiusCm);
            TorchLight->SetLightFalloffExponent(LightFalloffExponent);
            TorchLight->SetSourceRadius(LightSourceRadius);
            TorchLight->SetSoftSourceRadius(LightSoftSourceRadius);
            TorchLight->SetInverseExposureBlend(LightInverseExposureBlend);
            TorchLight->SetMaxDrawDistance(bNatural ? 3800.f : 4800.f);
            TorchLight->SetMaxDistanceFadeRange(bNatural ? 850.f : 1000.f);
            TorchLight->SetIntensity(LightLumens * GetIgnitionAmount());
        }
    }
    else
    {
        LightLumens = UVillageInteriorLighting::FullLumens();
        LightRadiusCm = bNatural ? UVillageInteriorLighting::InteriorRadiusCm : 1450.f;
        LightFalloffExponent = bNatural ? UVillageInteriorLighting::InteriorFalloffExponent : 3.6f;
        LightSourceRadius = bNatural ? UVillageInteriorLighting::InteriorSourceRadiusCm : 28.f;
        LightSoftSourceRadius = bNatural ? UVillageInteriorLighting::InteriorSoftSourceRadiusCm : 48.f;
        LightInverseExposureBlend = 0.78f;
        if (TorchLight)
        {
            UVillageInteriorLighting::Configure(TorchLight, GetIgnitionAmount());
            TorchLight->SetMaxDrawDistance(bNatural ? 2600.f : 3200.f);
            TorchLight->SetMaxDistanceFadeRange(bNatural ? 550.f : 650.f);
        }
    }
}

void AVillageShopChainLamp::BeginPlay()
{
    if (GetNetMode() == NM_DedicatedServer)
    {
        AActor::BeginPlay();
        if (TorchLight)
        {
            TorchLight->SetIntensity(0.f);
            TorchLight->SetVisibility(false);
            TorchLight->SetCastShadows(false);
        }
        SetActorTickEnabled(false);
        return;
    }
    const UChildActorComponent* Mount=GetParentComponent();
    const bool FixedOn=Mount && Mount->ComponentHasTag(AlwaysLit);
    const bool FixedOff=Mount && Mount->ComponentHasTag(Unlit);
    const bool bExteriorSconce = !FixedOn && !FixedOff;
    const bool bNatural = UVillageInteriorLighting::IsNaturalFalloffEnabled();
    if (FixedOn || FixedOff) SetLit(FixedOn);
    else
    {
        EnableExteriorClockSleep();
    }
    ApplyFalloffProfile(bNatural, bExteriorSconce);
    Super::BeginPlay();
    UVillageInteriorLighting::Configure(TorchLight, GetIgnitionAmount());
    ApplyFalloffProfile(bNatural, bExteriorSconce);
    if (TorchLight)
    {
        const auto* UseIES=IConsoleManager::Get().FindConsoleVariable(TEXT("fps.Hills.UseIESProfiles"));
        if (!UseIES || UseIES->GetInt()!=0)
        {
            if (auto* Profile=LoadObject<UTextureLightProfile>(
                nullptr,TEXT("/Game/WorldGeneration/TemperateHills/ShopLighting/IES/IES_SconceWash.IES_SconceWash")))
            {
                TorchLight->SetIESTexture(Profile);
                TorchLight->bUseIESBrightness=false;
                TorchLight->SetWorldRotation(FRotator(-90.f,GetActorRotation().Yaw,0.f));
            }
        }
        else
        {
            TorchLight->SetIESTexture(nullptr);
        }
    }
    Wick=TorchBody->CreateDynamicMaterialInstance(0);
    UpdateWick();
    if (FixedOn || FixedOff) SetActorTickEnabled(false);
    else UpdateWetSpecular(true);
}

void AVillageShopChainLamp::GetClockStaggerBounds(float& OutDuskMin, float& OutDuskMax, float& OutDawnMin, float& OutDawnMax) const
{
    // Exterior shop sconces ignite earliest at dusk (16:30-16:51) so shops welcome travelers first.
    OutDuskMin = 0.00f;
    OutDuskMax = 0.35f;
    OutDawnMin = 0.05f;
    OutDawnMax = 0.30f;
}

void AVillageShopChainLamp::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);
    UpdateWick();
    UpdateWetSpecular(false);
}

void AVillageShopChainLamp::UpdateWetSpecular(bool bForce)
{
    if (!TorchLight || GetNetMode()==NM_DedicatedServer) return;
    UWorld* World=GetWorld();
    if (!World) return;
    const double Now=World->GetTimeSeconds();
    if (!bForce && Now<NextWetSpecularAt) return;
    NextWetSpecularAt=Now+0.5;
    const int32 CurNatural = UVillageInteriorLighting::IsNaturalFalloffEnabled() ? 1 : 0;
    const float CurRadiusCm = FMath::Clamp(CVarShopWallLampRadiusCm.GetValueOnGameThread(), 450.f, 1450.f);
    if (CurNatural != LastNaturalFalloffCvar || (CurNatural != 0 && FMath::Abs(CurRadiusCm - LastShopWallLampRadiusCm) > 1.f))
    {
        ApplyFalloffProfile(CurNatural != 0, true);
    }
    static const auto* CVarWetSpec=IConsoleManager::Get().FindConsoleVariable(TEXT("fps.Hills.RainWetSpecular"));
    const bool bWetEnabled=!CVarWetSpec || CVarWetSpec->GetInt()!=0;
    const AFPSWeatherManager* WM=GetCachedWeatherManager();
    const float Wetness=(bWetEnabled && WM) ? FMath::Clamp(WM->GetSurfaceWetness(),0.f,1.f) : 0.f;
    const float TargetSpec=FMath::Lerp(UVillageInteriorLighting::InteriorSpecularScale,0.32f,Wetness);
    if (bForce || FMath::Abs(TargetSpec-LastWetSpecular)>0.01f)
    {
        SetSceneSpecularScale(TargetSpec);
        LastWetSpecular=TargetSpec;
    }
}

void AVillageShopChainLamp::SetDaytimeWickScale(float Scale)
{
    const float Clamped = FMath::Clamp(Scale, 0.15f, 1.f);
    if (FMath::Abs(Clamped - DaytimeWickScale) > 0.02f)
    {
        DaytimeWickScale = Clamped;
        UpdateWick();
    }
}

void AVillageShopChainLamp::UpdateWick()
{
    const float Level=GetIgnitionAmount();
    const float Effective=Level*DaytimeWickScale;
    if (Wick && (Level!=LastIgnition || FMath::Abs(Effective-LastAppliedWick)>0.015f))
    {
        Wick->SetScalarParameterValue(TEXT("StaffLightAmount"),UVillageInteriorLighting::GetEmissionStrength()*Effective);
        LastIgnition=Level;
        LastAppliedWick=Effective;
    }
}
