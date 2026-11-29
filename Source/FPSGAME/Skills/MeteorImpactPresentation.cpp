#include "FPSMeteorStrike.h"
#include "Components/DecalComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Materials/MaterialInstanceDynamic.h"

void AFPSMeteorStrike::PrepareScorch()
{
    if(!ScorchMaterial||ScorchDecal||bWaterContact)return;
    ScorchDecal=NewObject<UDecalComponent>(this,TEXT("MeteorScorch"));
    AddInstanceComponent(ScorchDecal);
    // Cover the full AuraRadius burning crater footprint without clamping to 420 cm.
    const float Radius=FMath::Max(260.f,FMath::Max(CastSnapshot.AuraRadius*1.08f,CastSnapshot.Radius*.88f));
    ScorchDecal->DecalSize=FVector(72.f,Radius,Radius);
    ScorchDecal->SetDecalMaterial(ScorchMaterial);
    ScorchDecal->SetWorldLocation(Destination+Normal*4.f);
    ScorchDecal->SetWorldRotation(FRotationMatrix::MakeFromX(-Normal).Rotator());
    ScorchDecal->SetFadeScreenSize(.0015f);
    ScorchDecal->RegisterComponent();
    ScorchMID=ScorchDecal->CreateDynamicMaterialInstance();
    if(ScorchMID)
    {
        ScorchMID->SetVectorParameterValue(TEXT("ImpactCenter"),FLinearColor(Destination));
        ScorchMID->SetVectorParameterValue(TEXT("SurfaceNormal"),FLinearColor(Normal));
        ScorchMID->SetScalarParameterValue(TEXT("ImpactSeed"),float(FMath::Fmod(FMath::Max(0.,NetStartedAt)*.1237,1.)));
        ScorchMID->SetScalarParameterValue(TEXT("ImpactHeat"),1.f);
        ScorchMID->SetScalarParameterValue(TEXT("ScarFade"),1.f);
    }
}

void AFPSMeteorStrike::UpdateImpactPresentation()
{
    if(bImpactBreakPending&&LavaAge>=.035f)
    {
        bImpactBreakPending=false;Rock->SetVisibility(false);BreakRock();
    }
    if(ScorchMID)
    {
        const float TotalDuration=FMath::Max(1.f,EffectiveDuration());
        const float Remaining=FMath::Max(0.f,TotalDuration-LavaAge);
        const float LifeFrac=FMath::Clamp(LavaAge/TotalDuration,0.f,1.f);
        // Keep central lava pool & magma fissures vividly incandescent across the full burning duration.
        const float Heat=FMath::Lerp(1.0f,.52f,LifeFrac)*FMath::SmoothStep(0.f,1.1f,Remaining);
        ScorchMID->SetScalarParameterValue(TEXT("ImpactHeat"),Heat);
        ScorchMID->SetScalarParameterValue(TEXT("ScarFade"),FMath::Clamp(Remaining/.75f,0.f,1.f));
    }
}
