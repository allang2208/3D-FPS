#include "ElementalArrowVisual.h"
#include "../FPSGAMECharacter.h"
#include "../Weapons/FPSImpactFXSubsystem.h"
#include "../Weapons/Staff/StaffIlluminationProfile.h"
#include "../WorldGeneration/FluidPresentationSubsystem.h"
#include "Camera/CameraComponent.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/PointLightComponent.h"
#include "Components/SceneComponent.h"
#include "Components/SplineComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/AssetManager.h"
#include "Engine/StaticMesh.h"
#include "Engine/StreamableManager.h"
#include "Engine/World.h"
#include "GameFramework/Actor.h"
#include "GameFramework/PlayerController.h"
#include "NiagaraComponent.h"
#include "NiagaraSystem.h"

namespace
{
// First-person arrows retain full detail; teammate and flying arrows share a world budget.
TArray<TWeakObjectPtr<UElementalArrowVisual>> FlyingVisuals;
constexpr int32 MaxFlyingVisuals=12,ArcPoints=17;

void ResolveArrowShaftEndpoints(USceneComponent* ArrowSource,const FVector& InTail,const FVector& InTip,FVector& OutTail,FVector& OutTip)
{
    OutTail=InTail;OutTip=InTip;
    if(const auto* Rod=Cast<UStaticMeshComponent>(ArrowSource);Rod&&Rod->GetStaticMesh())
    {
        // Use the rendered shaft, excluding the asymmetric fletching's lateral offset.
        const auto Bounds=Rod->GetStaticMesh()->GetBounds();
        const FVector Axis=Bounds.BoxExtent.X>Bounds.BoxExtent.Z?FVector::XAxisVector:FVector::ZAxisVector;
        const FVector Centre=Axis*FVector::DotProduct(Bounds.Origin,Axis);
        const FVector Extent=Axis*FVector::DotProduct(Bounds.BoxExtent,Axis);
        OutTail=ArrowSource->GetComponentTransform().TransformPosition(Centre-Extent);
        OutTip=ArrowSource->GetComponentTransform().TransformPosition(Centre+Extent);
    }
}
}

void UElementalArrowVisual::Clear()
{
    if(Load)Load->CancelHandle();Load.Reset();
    if(FireVolume){FireVolume->DestroyComponent();FireVolume=nullptr;}
    if(FireCollarVolume){FireCollarVolume->DestroyComponent();FireCollarVolume=nullptr;}
    if(FireTrailFX){FireTrailFX->DeactivateImmediate();FireTrailFX->DestroyComponent();FireTrailFX=nullptr;}
    if(FireLight){FireLight->DestroyComponent();FireLight=nullptr;}
    if(ColdMistFX){ColdMistFX->DeactivateImmediate();ColdMistFX->DestroyComponent();ColdMistFX=nullptr;}
    for(const auto& FX:Effects)if(FX)FX->DestroyComponent();Effects.Reset();
    for(const auto& Path:Paths)if(Path)Path->DestroyComponent();Paths.Reset();
    Assets.Reset();
    FlyingVisuals.RemoveAll([this](const auto& V){return !V.IsValid()||V.Get()==this;});
    Current=EArrowElement::None;bFused=false;bReady=bBuilt=false;
    Age=EnvironmentAge=0;FluidDetail=1;Wind=FVector::ZeroVector;
    bFireHistory=bFireTrailInit=false;
    FireTip=FireAmbientWind=FireAirLeanWorld=FireDragWorld=FirePrevLocalTip=FVector::ZeroVector;
    FireTrackSource.Reset();FireNextWindAt=FireNextShedAt=0.;FireFlickerPhase=0.f;
}

void UElementalArrowVisual::EndPlay(const EEndPlayReason::Type Reason){Clear();Super::EndPlay(Reason);}
void UElementalArrowVisual::OnComponentDestroyed(bool bDestroyingHierarchy){Clear();Super::OnComponentDestroyed(bDestroyingHierarchy);}

void UElementalArrowVisual::Build(const FVector& Tail,const FVector& Tip,bool bFlying,bool bWorldPresentation)
{
    auto AddFX=[&](const TCHAR* Asset)->UNiagaraComponent*
    {
        auto* System=Cast<UNiagaraSystem>(FSoftObjectPath(Asset).ResolveObject());if(!System)return nullptr;
        auto* FX=NewObject<UNiagaraComponent>(GetOwner(),NAME_None,RF_Transient);GetOwner()->AddInstanceComponent(FX);
        FX->SetAutoActivate(false);FX->SetAsset(System);FX->SetCastShadow(false);FX->SetVisibleInRayTracing(false);
        FX->RegisterComponent();FX->SetWorldLocation(Tip);FX->AddTickPrerequisiteActor(GetOwner());
        FX->SetTickBehavior(ENiagaraTickBehavior::UsePrereqs);return FX;
    };
    const bool bWantFire=bFused||Current==EArrowElement::Fire;
    const bool bWantIce=bFused||Current==EArrowElement::Ice;
    const bool bWantLightning=bFused||Current==EArrowElement::Lightning;
    const bool bFirstPersonHeld=!bFlying&&!bWorldPresentation;

    if(bWantFire)
    {
        if(auto* VolumeMesh=Cast<UStaticMesh>(FSoftObjectPath(ElementalArrow::FireVolumeMesh).ResolveObject()))
        {
            const float SeedPhase=FMath::Fmod(float(GetUniqueID()&0x3ff)*.71f,17.f);
            auto MakeVol=[&](float PhaseOffset)->UStaticMeshComponent*
            {
                auto* V=NewObject<UStaticMeshComponent>(GetOwner(),NAME_None,RF_Transient);
                GetOwner()->AddInstanceComponent(V);
                V->SetStaticMesh(VolumeMesh);
                V->SetCollisionEnabled(ECollisionEnabled::NoCollision);
                V->SetGenerateOverlapEvents(false);
                V->SetCastShadow(false);
                V->SetReceivesDecals(false);
                V->SetVisibleInRayTracing(false);
                V->SetCanEverAffectNavigation(false);
                V->SetCustomPrimitiveDataFloat(0,FMath::Fmod(SeedPhase+PhaseOffset,17.f));
                V->SetCustomPrimitiveDataVector2(1,FVector2D::ZeroVector);
                V->SetWorldLocation(Tip);
                V->RegisterComponent();
                return V;
            };
            FireVolume=MakeVol(0.f);
            // Pure held Fire Arrow layers a tapered secondary flame along the broadhead collar;
            // flying arrows rely on FireVolume + NS_FireballTorchTrail (cuts raymarch overdraw in half),
            // and Tri-Elemental Fusion keeps the collar clear so Ice mist and Lightning arcs read crisply.
            if(!bFused&&!bFlying)FireCollarVolume=MakeVol(7.13f);
        }
        // Close-range warm firelight only for local 1P held arrows (zero point lights on flying or remote 3P arrows).
        if(bFirstPersonHeld)
        {
            FireLight=NewObject<UPointLightComponent>(GetOwner(),NAME_None,RF_Transient);
            GetOwner()->AddInstanceComponent(FireLight);
            FireLight->SetMobility(EComponentMobility::Movable);
            FireLight->SetCastShadows(false);
            FireLight->SetUseInverseSquaredFalloff(false);
            FireLight->SetIntensityUnits(ELightUnits::Unitless);
            FireLight->SetLightFalloffExponent(7.5f);
            FireLight->SetInverseExposureBlend(0.72f);
            FireLight->SetIntensity(bFused?.68f:.92f);
            FireLight->SetLightColor(FLinearColor(1.f,.56f,.22f));
            FireLight->SetAttenuationRadius(185.f);
            FireLight->SetSourceRadius(4.f);
            FireLight->SetSoftSourceRadius(10.f);
            FireLight->SetSpecularScale(.16f);
            FireLight->SetVolumetricScatteringIntensity(.01f);
            FireLight->SetMaxDrawDistance(2400.f);
            FireLight->SetMaxDistanceFadeRange(600.f);
            FireLight->SetWorldLocation(Tip);
            FireLight->RegisterComponent();
        }
    }
    if(bWantIce)
    {
        if(auto* FX=AddFX(ElementalArrow::Mist))
        {
            FX->SetAbsolute(false,false,true);FX->SetAutoDestroy(false);
            FX->PrimaryComponentTick.TickGroup=TG_LastDemotable;
            FX->SetTickBehavior(ENiagaraTickBehavior::UseComponentTickGroup);
            ColdMistFX=FX;
        }
    }
    if(bWantLightning)
    {
        const int32 ArcCount=bFused?2:3;
        for(int32 I=0;I<ArcCount;++I)
        {
            auto* Path=NewObject<USplineComponent>(GetOwner(),NAME_None,RF_Transient);GetOwner()->AddInstanceComponent(Path);
            Path->SetCollisionEnabled(ECollisionEnabled::NoCollision);Path->RegisterComponent();
            Path->ClearSplinePoints(false);
            for(int32 J=0;J<ArcPoints;++J)
            {
                Path->AddSplinePoint(FVector::ZeroVector,ESplineCoordinateSpace::Local,false);
                Path->SetSplinePointType(J,ESplinePointType::Linear,false);
            }
            Path->UpdateSpline();Paths.Add(Path);
            if(auto* FX=AddFX(ElementalArrow::Blade))
            {
                FX->SetVariableObject(TEXT("User.BladeSpline"),Path);
                FX->SetVariableFloat(TEXT("User.Progress"),1);FX->SetVariableFloat(TEXT("User.Jitter"),0);
                FX->SetVariableFloat(TEXT("User._DetailSpeed"),.0013f);FX->SetVariableFloat(TEXT("User.MainPowerSpeed"),8);
                FX->SetVariableFloat(TEXT("User._DetailSpeedOffset"),6);
                FX->SetVariableBool(TEXT("User.AddDetail"),false);FX->SetVariableBool(TEXT("User.AddMainPower"),true);
                Effects.Add(FX);
            }
        }
    }
    Previous=Tip;bBuilt=true;
}

void UElementalArrowVisual::UpdateWarmFire(const FVector& Tail,const FVector& Tip,float Delta,bool bFlying,bool bWorldPresentation,float Detail,USceneComponent* ArrowSource)
{
    if(!FireVolume)return;
    if(!ArrowSource&&GetOwner())ArrowSource=GetOwner()->GetRootComponent();
    FVector ActualTail=Tail,ActualTip=Tip;
    if(IsValid(ArrowSource))ResolveArrowShaftEndpoints(ArrowSource,Tail,Tip,ActualTail,ActualTip);
    const FVector Direction=(ActualTip-ActualTail).GetSafeNormal(UE_SMALL_NUMBER,FVector::ForwardVector);
    const float Step=FMath::Max(0.f,Delta);
    UWorld* World=GetWorld();
    const double Now=World?World->GetTimeSeconds():0.;

    const bool FirstPerson=!bFlying&&!bWorldPresentation;
    const auto* Primitive=Cast<UPrimitiveComponent>(ArrowSource);
    const auto PrimitiveType=FirstPerson&&Primitive?Primitive->FirstPersonPrimitiveType:EFirstPersonPrimitiveType::None;
    auto ConfigureVolume=[&](UStaticMeshComponent* Vol)
    {
        if(!Vol)return;
        if(Vol->FirstPersonPrimitiveType!=PrimitiveType)Vol->SetFirstPersonPrimitiveType(PrimitiveType);
        if(Vol->bOnlyOwnerSee!=FirstPerson)Vol->SetOnlyOwnerSee(FirstPerson);
        if(IsValid(ArrowSource)&&FireTrackSource.Get()!=ArrowSource)Vol->AddTickPrerequisiteComponent(ArrowSource);
    };
    ConfigureVolume(FireVolume);
    ConfigureVolume(FireCollarVolume);

    if(bFlying)
    {
        // High-speed aerodynamic flame sleeve streaming backward from the broadhead along the shaft.
        const FQuat FlightFrame=FRotationMatrix::MakeFromZ(-Direction).ToQuat();
        FireVolume->SetWorldLocationAndRotation(ActualTip+Direction*1.4f,FlightFrame);
        FireVolume->SetWorldScale3D(bFused?FVector(.27f,.27f,.68f):FVector(.33f,.33f,.86f));
        const FVector2D Flutter(.18f*FMath::Sin(Age*34.f),.16f*FMath::Cos(Age*29.f+1.1f));
        FireVolume->SetCustomPrimitiveDataVector2(1,Flutter);
        if(FireCollarVolume)
        {
            FireCollarVolume->SetVisibility(true);
            FireCollarVolume->SetWorldLocationAndRotation(ActualTip-Direction*9.5f,FlightFrame);
            FireCollarVolume->SetWorldScale3D(FVector(.24f,.24f,.62f));
            FireCollarVolume->SetCustomPrimitiveDataVector2(1,-Flutter*.8f);
        }
        if(FireLight&&FireLight->IsVisible())FireLight->SetVisibility(false);

        if(!FireTrailFX)
        {
            if(auto* TrailSys=Cast<UNiagaraSystem>(FSoftObjectPath(ElementalArrow::FireTrail).ResolveObject()))
            {
                FireTrailFX=NewObject<UNiagaraComponent>(GetOwner(),NAME_None,RF_Transient);
                GetOwner()->AddInstanceComponent(FireTrailFX);
                FireTrailFX->SetAutoActivate(false);
                FireTrailFX->SetAsset(TrailSys);
                FireTrailFX->SetCastShadow(false);
                FireTrailFX->SetVisibleInRayTracing(false);
                FireTrailFX->SetWorldScale3D(FVector(bFused?.28f:.38f));
                FireTrailFX->RegisterComponent();
                FireTrailFX->AddTickPrerequisiteActor(GetOwner());
                bFireTrailInit=false;
            }
        }
        if(FireTrailFX)
        {
            const FVector PrevPos=bFireTrailInit?FireTip:ActualTip;
            const float FlightSpeed=(Step>SMALL_NUMBER&&bFireTrailInit)?FMath::Clamp(float(FVector::Distance(ActualTip,PrevPos)/Step),600.f,9000.f):3400.f;
            FireTrailFX->SetWorldLocationAndRotation(ActualTip-Direction*4.f,Direction.Rotation());
            FireTrailFX->SetVariablePosition(TEXT("User.PreviousPosition"),PrevPos);
            FireTrailFX->SetVariablePosition(TEXT("User.CurrentPosition"),ActualTip);
            FireTrailFX->SetVariableVec3(TEXT("User.FlightDirection"),Direction);
            FireTrailFX->SetVariableFloat(TEXT("User.FlightSpeed"),FlightSpeed);
            FireTrailFX->SetVariableFloat(TEXT("User.Flare"),bFused?.45f:.68f);
            FireTrailFX->SetVariableFloat(TEXT("User.Smoke"),.12f);
            if(!FireTrailFX->IsActive())FireTrailFX->Activate(true);
            bFireTrailInit=true;
        }
    }
    else
    {
        // Held on bowstring: real thermal buoyancy keeps the 3D raymarched flame rising naturally upward,
        // bending fluidly with wind, player locomotion, and bow-draw / aim-sway inertia.
        if(FireTrailFX&&FireTrailFX->IsActive())FireTrailFX->DeactivateImmediate();
        bFireTrailInit=false;

        FVector FlatFwd(Direction.X,Direction.Y,0.f);
        if(!FlatFwd.Normalize())FlatFwd=FVector::ForwardVector;
        const FQuat UprightFrame=FRotationMatrix::MakeFromZX(FVector::UpVector,FlatFwd).ToQuat();

        if(World&&Now>=FireNextWindAt)
        {
            auto* Fluid=World->GetSubsystem<UFluidPresentationSubsystem>();
            FireAmbientWind=Fluid?Fluid->WindWithGustAt(ActualTip):FVector::ZeroVector;
            FireNextWindAt=Now+.16;
        }
        const FVector OwnerVel=GetOwner()?GetOwner()->GetVelocity():FVector::ZeroVector;
        FVector RelativeAir=FireAmbientWind-OwnerVel;
        RelativeAir.Z=0.;
        const FVector WindTarget=(RelativeAir/780.).GetClampedToMaxSize(.92);
        if(Step>SMALL_NUMBER)
            FireAirLeanWorld=FMath::Lerp(FireAirLeanWorld,WindTarget,1.-FMath::Exp(-double(Step)/.14));

        // Measure bow-draw & aim-sway motion relative to camera/pawn so pulling the string sweeps the flame naturally.
        const auto* Character=Cast<AFPSGAMECharacter>(GetOwner());
        const FTransform Basis=(FirstPerson&&Character&&Character->FirstPersonCamera)
            ?Character->FirstPersonCamera->GetComponentTransform()
            :(GetOwner()?GetOwner()->GetActorTransform():FTransform::Identity);
        const FVector LocalTip=Basis.InverseTransformPositionNoScale(ActualTip);
        const FVector LocalStep=LocalTip-FirePrevLocalTip;
        if(bFireHistory&&FireTrackSource.Get()==ArrowSource&&Step>UE_SMALL_NUMBER&&Step<.25f
            &&LocalStep.SizeSquared()<FMath::Square(45.+1850.*Step))
        {
            const FVector TipVelWorld=Basis.TransformVectorNoScale(LocalStep)/Step;
            const double Speed=TipVelWorld.Size();
            const FVector Drag=-TipVelWorld.GetSafeNormal()*FMath::Clamp((Speed-10.)/420.,0.,.95);
            const double Response=Drag.SizeSquared()>FireDragWorld.SizeSquared()?.045:.12;
            FireDragWorld=FMath::Lerp(FireDragWorld,Drag,1.-FMath::Exp(-double(Step)/Response));
        }
        else FireDragWorld=FVector::ZeroVector;
        FirePrevLocalTip=LocalTip;

        const FVector AirLocal=UprightFrame.UnrotateVector(FireAirLeanWorld+FireDragWorld);
        // Subtle backward kiss along the steel broadhead shoulder + organic airflow & draw shear.
        FVector2D Slope(AirLocal.X-.10f,AirLocal.Y);
        Slope=Slope.GetClampedToMaxSize(.95f);

        const FVector HeadPos=ActualTip-Direction*3.6f-FVector::UpVector*1.15f;
        FireVolume->SetWorldLocationAndRotation(HeadPos,UprightFrame);
        FireVolume->SetWorldScale3D(bFused?FVector(.25f,.25f,.28f):FVector(.30f,.30f,.34f));
        FireVolume->SetCustomPrimitiveDataVector2(1,Slope);
        if(FireCollarVolume)
        {
            FireCollarVolume->SetVisibility(true);
            FireCollarVolume->SetWorldLocationAndRotation(ActualTip-Direction*8.8f-FVector::UpVector*.75f,UprightFrame);
            FireCollarVolume->SetWorldScale3D(FVector(.20f,.20f,.23f));
            FireCollarVolume->SetCustomPrimitiveDataVector2(1,Slope*.85f);
        }

        // Shed live rising sparks & glowing micro-embers from the burning broadhead crown (full 1P, <=12 m for teammates).
        if(World&&Detail>.5f&&Now>=FireNextShedAt)
        {
            if(FireNextShedAt>0.)
            {
                UCameraComponent* ViewCam=(Character&&Character->IsLocallyControlled())?Character->FirstPersonCamera.Get():nullptr;
                if(!ViewCam)
                    if(const auto* PC=World->GetFirstPlayerController();PC&&PC->GetPawn())
                        ViewCam=PC->GetPawn()->FindComponentByClass<UCameraComponent>();
                if(ViewCam&&(FirstPerson||FVector::DistSquared(ViewCam->GetComponentLocation(),ActualTip)<=FMath::Square(1200.f)))
                {
                    const FVector SlopeWorld=UprightFrame.RotateVector(FVector(Slope.X,Slope.Y,0.f));
                    const FVector Crown=HeadPos+SlopeWorld*3.5f+FVector::UpVector*4.2f;
                    if(auto* FX=World->GetSubsystem<UFPSImpactFXSubsystem>())
                        FX->ShedTorchEmbers(Crown,FireAmbientWind*.42+FireDragWorld*48.,ViewCam);
                }
            }
            FireNextShedAt=Now+FMath::FRandRange(.11f,.25f);
        }

        // Soft breathing close-range warm firelight on the bow riser & broadhead (zero shadows, k=7.5).
        if(FireLight)
        {
            const bool bShowLight=Detail>.4f;
            if(FireLight->IsVisible()!=bShowLight)FireLight->SetVisibility(bShowLight);
            if(bShowLight)
            {
                const float AirStrength=FMath::Clamp(float(Slope.Size()),0.f,1.f);
                FireFlickerPhase=FMath::Fmod(FireFlickerPhase+Step*(5.6f+4.2f*AirStrength),2.f*PI*100.f);
                const float P=FireFlickerPhase;
                const float Wave=.62f*FMath::Sin(P)+.28f*FMath::Sin(1.73f*P+1.1f)+.10f*FMath::Sin(3.11f*P+2.4f);
                const float BaseInt=bFused?.65f:.90f;
                const float Amp=.07f+.07f*AirStrength;
                FireLight->SetWorldLocation(HeadPos+FVector::UpVector*4.8f);
                FireLight->SetIntensity(BaseInt*(1.f+Amp*Wave));
                FireLight->SetLightColor(FMath::Lerp(FLinearColor(1.f,.48f,.16f),FLinearColor(1.f,.64f,.30f),FMath::Clamp(.5f+.5f*Wave,0.f,1.f)));
                UStaffIlluminationProfile::UpdateOutdoorDaytimeExposure(FireLight,.72f,.36f);
            }
        }
    }
    FireTip=ActualTip;FireTrackSource=ArrowSource;bFireHistory=true;
}

void UElementalArrowVisual::UpdateColdMist(const FVector& Tail,const FVector& Tip,float Delta,bool bFlying,bool bWorldPresentation,float Detail,USceneComponent* ArrowSource)
{
    if(!ColdMistFX)return;
    auto* FX=ColdMistFX.Get();
    if(!ArrowSource&&GetOwner())ArrowSource=GetOwner()->GetRootComponent();
    FVector ActualTail=Tail,ActualTip=Tip;
    if(IsValid(ArrowSource))ResolveArrowShaftEndpoints(ArrowSource,Tail,Tip,ActualTail,ActualTip);
    const FVector Base=FMath::Lerp(ActualTail,ActualTip,bFused?.20f:.28f);
    const FVector Direction=(ActualTip-Base).GetSafeNormal(UE_SMALL_NUMBER,FVector::ForwardVector);
    const FQuat Frame=IsValid(ArrowSource)?ArrowSource->GetComponentQuat():Direction.ToOrientationQuat();
    const bool Reattach=IsValid(ArrowSource)&&FX->GetAttachParent()!=ArrowSource;
    if(Reattach)
    {
        if(auto* Old=FX->GetAttachParent())FX->RemoveTickPrerequisiteComponent(Old);
        FX->AttachToComponent(ArrowSource,FAttachmentTransformRules::KeepWorldTransform);
        FX->AddTickPrerequisiteComponent(ArrowSource);
    }
    const bool FirstPerson=!bFlying&&!bWorldPresentation;
    const auto* Primitive=Cast<UPrimitiveComponent>(ArrowSource);
    const auto PrimitiveType=FirstPerson&&Primitive?Primitive->FirstPersonPrimitiveType:EFirstPersonPrimitiveType::None;
    if(FX->FirstPersonPrimitiveType!=PrimitiveType)FX->SetFirstPersonPrimitiveType(PrimitiveType);
    if(FX->bOnlyOwnerSee!=FirstPerson)FX->SetOnlyOwnerSee(FirstPerson);
    FX->SetForceSolo(FirstPerson);
    FX->SetWorldLocationAndRotation(Base,Frame);FX->SetWorldScale3D(FVector::OneVector);
    EnvironmentAge-=FMath::Max(0.f,Delta);
    if(EnvironmentAge<=0.f)
    {
        EnvironmentAge=.12f;FluidDetail=1;Wind=FVector::ZeroVector;
        if(auto* Fluid=GetWorld()->GetSubsystem<UFluidPresentationSubsystem>())
        {
            constexpr int32 Wanted=12;
            FluidDetail=FMath::Max(.35f,float(Fluid->AllocateDetail(ActualTip,Wanted,FirstPerson))/Wanted);
            Wind=(Fluid->WindAt(ActualTip)*.10f).GetClampedToMaxSize(10.f);
        }
    }
    FVector Side=FVector::VectorPlaneProject(Frame.GetAxisY(),Direction).GetSafeNormal();
    if(Side.IsNearlyZero())Side=FVector::VectorPlaneProject(Frame.GetAxisZ(),Direction).GetSafeNormal();
    FX->SetVariableVec3(TEXT("User.ArrowEnd"),Frame.UnrotateVector(ActualTip-Base));
    FX->SetVariableVec3(TEXT("User.Side"),Frame.UnrotateVector(Side));
    FX->SetVariableVec3(TEXT("User.Up"),Frame.UnrotateVector(FVector::CrossProduct(Direction,Side).GetSafeNormal()));
    FX->SetVariableVec3(TEXT("User.Lift"),Frame.UnrotateVector(FVector::UpVector));
    FX->SetVariableVec3(TEXT("User.Wind"),Frame.UnrotateVector(Wind));
    FX->SetVariableFloat(TEXT("User.Flight"),bFlying?1.f:0.f);
    FX->SetVariableFloat(TEXT("User.Detail"),Detail*FluidDetail*(bFused?.78f:1.f));
    FX->SetVariableFloat(TEXT("User.VariationSeed"),float(GetUniqueID()&0xffff)*.015625f);
    if(Reattach)FX->ReinitializeSystem();else if(!FX->IsActive())FX->Activate(true);
}

void UElementalArrowVisual::UpdateLightningArcs(const FVector& Tail,const FVector& Tip,float Step,float PreviousAge,bool bFlying)
{
    if(Effects.IsEmpty())return;
    const FVector Direction=(Tip-Tail).GetSafeNormal(UE_SMALL_NUMBER,FVector::ForwardVector);
    FVector Side,Up;Direction.FindBestAxisVectors(Side,Up);
    for(int32 I=0;I<Effects.Num();++I)
    {
        auto* FX=Effects[I].Get();if(!FX||!Paths.IsValidIndex(I))continue;
        auto* Path=Paths[I].Get();
        const float Period=.16f+I*.017f,Offset=I/float(FMath::Max(1,Effects.Num()));
        const int32 Pulse=FMath::FloorToInt(Age/Period+Offset);
        const bool Restart=Pulse!=FMath::FloorToInt(PreviousAge/Period+Offset);
        const FVector Start=bFlying?Tail-Direction*(I==0?48.f:22.f):FMath::Lerp(Tail,Tip,I==0?.24f:.34f);
        const FVector End=FMath::Lerp(Tail,Tip,I==0?1.f:.95f);
        Path->SetWorldLocation(Start);
        for(int32 J=0;J<ArcPoints;++J)
        {
            const float T=float(J)/(ArcPoints-1),Envelope=FMath::Sin(T*PI);
            const float Phase=T*(I==0?16.f:25.f)+I*2.1f+Pulse*1.73f;
            const float Radius=Envelope*(I==0?3.8f:6.5f)*(bFlying?1.25f:1.f)*(bFused?.88f:1.f);
            const FVector Point=(End-Start)*T+(Side*FMath::Sin(Phase)+Up*FMath::Cos(Phase*1.37f))*Radius;
            Path->SetLocationAtSplinePoint(J,Point,ESplineCoordinateSpace::Local,false);
        }
        Path->UpdateSpline();
        FX->SetWorldLocation(Start);FX->SetSystemFixedBounds(Path->CalcBounds(FTransform::Identity).GetBox().ExpandBy(18));
        const float Width=(I==0?.72f:I==1?.44f:.34f)*(bFused?.82f:1.f);
        FX->SetVariableFloat(TEXT("User._Width"),Width*(bFlying?1.3f:1.f));
        FX->SetVariableFloat(TEXT("User._Brightness"),(I==0?65.f:46.f)*(1.f+.08f*FMath::Sin(Age*18.f+I)));
        if(Restart||!FX->IsActive())FX->Activate(true);
    }
}

void UElementalArrowVisual::Update(EArrowElement Element,const FVector& Tail,const FVector& Tip,float Delta,bool bFlying,bool bWorldPresentation,USceneComponent* ArrowSource,bool bTriElementFused)
{
    if(GetNetMode()==NM_DedicatedServer)return;
    const bool WorldPresentation=bFlying||bWorldPresentation;
    float DistanceDetail=1.f;
    if(WorldPresentation)if(const auto* PC=GetWorld()->GetFirstPlayerController();PC&&PC->PlayerCameraManager)
    {
        const double Distance=FVector::DistSquared(PC->PlayerCameraManager->GetCameraLocation(),Tip);
        if(Distance>FMath::Square(6000.f)){if(Current!=EArrowElement::None)Clear();return;}
        if(Distance>FMath::Square(2200.f))DistanceDetail=.55f;
    }
    const bool WantFused=bTriElementFused&&ElementalArrow::IsElement(Element);
    if(Element!=Current||WantFused!=bFused)
    {
        Clear();if(!ElementalArrow::IsElement(Element))return;
        if(WorldPresentation)
        {
            int32 Count=0;for(const auto& V:FlyingVisuals)if(V.IsValid()&&V->GetWorld()==GetWorld())++Count;
            if(Count>=MaxFlyingVisuals)return;
            FlyingVisuals.Add(this);
        }
        Current=Element;bFused=WantFused;
        TArray<FSoftObjectPath> AssetPaths;
        if(bFused||Element==EArrowElement::Fire)
        {
            AssetPaths.Emplace(ElementalArrow::FireVolumeMesh);
            AssetPaths.Emplace(ElementalArrow::FireTrail);
        }
        if(bFused||Element==EArrowElement::Ice)AssetPaths.Emplace(ElementalArrow::Mist);
        if(bFused||Element==EArrowElement::Lightning)AssetPaths.Emplace(ElementalArrow::Blade);
        bool Ready=true;for(const auto& P:AssetPaths)Ready&=P.ResolveObject()!=nullptr;
        auto Retain=[this,AssetPaths]{for(const auto& P:AssetPaths)if(auto* A=P.ResolveObject())Assets.Add(A);bReady=true;};
        if(Ready)Retain();else Load=UAssetManager::GetStreamableManager().RequestAsyncLoad(AssetPaths,FStreamableDelegate::CreateWeakLambda(this,Retain));
    }
    if(!bReady||Element==EArrowElement::None)return;
    if(!bBuilt)Build(Tail,Tip,bFlying,bWorldPresentation);
    const float Step=FMath::Max(0.f,Delta),PreviousAge=Age;Age+=Step;
    if(bFused||Current==EArrowElement::Fire)UpdateWarmFire(Tail,Tip,Step,bFlying,bWorldPresentation,DistanceDetail,ArrowSource);
    if(bFused||Current==EArrowElement::Ice)UpdateColdMist(Tail,Tip,Step,bFlying,bWorldPresentation,DistanceDetail,ArrowSource);
    if(bFused||Current==EArrowElement::Lightning)UpdateLightningArcs(Tail,Tip,Step,PreviousAge,bFlying);
    Previous=Tip;
}
