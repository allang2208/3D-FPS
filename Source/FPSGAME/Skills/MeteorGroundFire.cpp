#include "FPSMeteorStrike.h"
#include "../WorldGeneration/FluidPresentationSubsystem.h"
#include "../WorldGeneration/VillagePresentationView.h"
#include "../Weapons/ThermalTargetSubsystem.h"
#include "NiagaraComponent.h"
#include "NiagaraSystem.h"
#include "Engine/World.h"

void AFPSMeteorStrike::PrepareGroundFire(UNiagaraSystem* System)
{
    const float Radius=FMath::Max(180.f,CastSnapshot.AuraRadius);
    const FMatrix Frame=FRotationMatrix::MakeFromZ(Normal);
    GroundFlames->SetAsset(System);
    GroundFlames->SetWorldLocation(Destination+Normal*2.f);
    GroundFlames->SetWorldRotation(Frame.Rotator());
    GroundFlames->SetVariableFloat(TEXT("User.Radius"),Radius);
    GroundFlames->SetVariableFloat(TEXT("User.FuelLevel"),0.f);
    GroundFlames->SetVariableFloat(TEXT("User.VisualFade"),1.f);
    GroundFlames->SetVariableFloat(TEXT("User.FieldAge"),0.f);
    GroundFlames->SetVariableFloat(TEXT("User.FieldDuration"),FMath::Max(1.f,EffectiveDuration()));
    GroundFlames->SetVariableVec3(TEXT("User.Wind"),FVector::ZeroVector);
    GroundFlames->SetVariableVec4(TEXT("User.ViewEye"),FVector4(900.f,-1200.f,430.f,.25f));
    GroundFlames->SetCastShadow(false);
    GroundFlames->SetSystemFixedBounds(FBox(FVector(-Radius*1.35f,-Radius*1.35f,-120.f),
        FVector(Radius*1.35f,Radius*1.35f,750.f)));
    GroundFireSourceCount=0;NextGroundFireSample=0;GroundFireWindAge=1.f;
    GroundFireSamples.Reset();
    UThermalTargetSubsystem::RegisterFire(GroundFlames,FVector(Radius,Radius,120.f),FVector(0,0,75.f));
}

void AFPSMeteorStrike::UpdateGroundFire(float FieldAge,float Delta)
{
    if(!bVisualsReady||!GroundFlames||GetNetMode()==NM_DedicatedServer)return;
    UWorld* World=GetWorld();
    auto* Budget=World?World->GetSubsystem<UFluidPresentationSubsystem>():nullptr;
    GroundFireWindAge+=Delta;
    if(GroundFireWindAge>=.2f)
    {
        GroundFireWindAge=0.f;
        const FVector Wind=Budget?Budget->WindAt(Destination).GetClampedToMaxSize(120.f):FVector::ZeroVector;
        GroundFlames->SetVariableVec3(TEXT("User.Wind"),Wind);
        if(World)
        {
            FVector Eye;double FovScale=1.;
            if(VillagePresentationView::ClosestEye(*World,Destination,FMath::Max(180.f,CastSnapshot.AuraRadius),Eye,FovScale))
            {
                const FVector LocalEye=GroundFlames->GetComponentTransform().InverseTransformPosition(Eye);
                GroundFlames->SetVariableVec4(TEXT("User.ViewEye"),FVector4(LocalEye,.25*FovScale));
            }
        }
    }
    const float TotalDuration=FMath::Max(1.f,EffectiveDuration());
    const float Remaining=FMath::Max(0.f,TotalDuration-FieldAge);
    const float Fuel=FMath::SmoothStep(0.f,1.45f,Remaining);
    GroundFlames->SetVariableFloat(TEXT("User.FieldAge"),FieldAge);
    GroundFlames->SetVariableFloat(TEXT("User.FieldDuration"),TotalDuration);
    GroundFlames->SetVariableFloat(TEXT("User.FuelLevel"),bImpacted?Fuel:0.f);
    GroundFlames->SetVariableFloat(TEXT("User.VisualFade"),FMath::Clamp(Remaining/.35f,0.f,1.f));
}
