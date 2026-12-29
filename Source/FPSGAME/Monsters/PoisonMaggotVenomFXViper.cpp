#include "PoisonMaggotVenomFX.h"
#include "../Water/WaterLocalView.h"
#include "../WorldGeneration/FluidPresentationSubsystem.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Materials/MaterialInstanceDynamic.h"

void UPoisonMaggotVenomFX::InitializeViper(UWorld& World)
{
    if(IsRunningDedicatedServer() || World.GetNetMode()==NM_DedicatedServer || !SphereMesh)return;
    auto* Batch=NewObject<UInstancedStaticMeshComponent>(this);
    ViperRenderer=Batch;
    Batch->SetMobility(EComponentMobility::Movable);
    Batch->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    Batch->SetGenerateOverlapEvents(false);
    Batch->SetCanEverAffectNavigation(false);
    Batch->SetCastShadow(false);
    Batch->SetVisibleInRayTracing(false);
    Batch->bAffectDistanceFieldLighting=false;
    Batch->bReceivesDecals=false;
    Batch->SetStaticMesh(SphereMesh);
    Batch->SetMaterial(0,DropMaterial);
    if(ViperPigment)
    {
        if(auto* Dye=UMaterialInstanceDynamic::Create(ViperPigment,Batch))
        {
            Dye->SetVectorParameterValue(TEXT("PotionColor"),FLinearColor(.06f,1.f,.013f));
            Batch->SetMaterial(0,Dye);
        }
    }
    ViperDrops.Reserve(ViperLimit);
    ViperTransforms.Reserve(ViperLimit);
    Batch->PreAllocateInstancesMemory(ViperLimit);
    Batch->RegisterComponentWithWorld(&World);
}

bool UPoisonMaggotVenomFX::AddViperImpact(const FVector& Point,const FVector& Normal,const FVector& Travel,bool bBody)
{
    if(!bReady || !ViperRenderer || ViperDrops.Num()>=ViperLimit || Point.ContainsNaN())return false;
    UWorld* World=GetWorld();
    auto* PC=WaterLocalView::Controller(World);
    if(!PC)return false;
    FVector Eye;FRotator Look;
    PC->GetPlayerViewPoint(Eye,Look);
    const FVector Offset=Point-Eye;
    const double RangeSq=Offset.SizeSquared();
    if(RangeSq>FMath::Square(7200.) || FVector::DotProduct(Offset,Look.Vector())<-25.)return false;
    const double Now=World->GetTimeSeconds();
    for(const auto& Last:ViperRecent)
        if(Now-Last.Time<.035 && FVector::DistSquared(Last.Point,Point)<64.)return false;
    ViperTokens=FMath::Min(24.f,ViperTokens+float(FMath::Max(0.,Now-ViperBudgetAt))*96.f);
    ViperBudgetAt=Now;
    const int32 Room=FMath::Min(FMath::FloorToInt(ViperTokens),ViperLimit-ViperDrops.Num());
    if(Room<1)return false;
    const float Fov=PC->PlayerCameraManager?PC->PlayerCameraManager->GetFOVAngle():90.f;
    const float Apparent=float(FMath::Sqrt(RangeSq))*FMath::Clamp(FMath::Tan(FMath::DegreesToRadians(.5f*Fov)),.38f,1.f);
    const bool Close=Apparent<1750.f;
    const bool Far=Apparent>3600.f;
    const int32 Wanted=Close?11:(Far?3:6);
    auto* Budget=World->GetSubsystem<UFluidPresentationSubsystem>();
    const int32 Count=Budget?Budget->AllocateDetail(Point,FMath::Min(Wanted,Room),false):0;
    if(Count<=0)return false;
    ViperTokens-=Count;
    ViperRecent[ViperCursor]={Point,Now};
    ViperCursor=(ViperCursor+1)%UE_ARRAY_COUNT(ViperRecent);

    const FVector In=Travel.GetSafeNormal(SMALL_NUMBER,-FVector::UpVector);
    FVector N=Normal.GetSafeNormal(SMALL_NUMBER,-In);
    if(FVector::DotProduct(In,N)>0.)N=-N;
    const FVector Glance=FVector::VectorPlaneProject(In,N);
    FVector U,V;
    if(Glance.SizeSquared()>.001)
    {
        U=Glance.GetSafeNormal();
        V=FVector::CrossProduct(N,U);
    }
    else N.FindBestAxisVectors(U,V);
    auto& R=ViperRandom;
    // Spend one of the near-detail tokens on a rapidly spreading film, only on a solid.
    // Never evict a live M14 mark. No decal on a moving monster or pawn capsule.
    int32 Droplets=Count;
    if(!bBody && Close && Count>=7 && M14FilmRenderer)
    {
        for(int32 J=0;J<M14FilmCount;++J)
        {
            auto& Film=M14Films[(M14FilmCursor+J)%M14FilmCount];
            if(Film.Life>0.f)continue;
            Film.Position=Point+N*.72f;
            Film.Rotation=FRotationMatrix::MakeFromZX(N,U).ToQuat();
            Film.Age=0.f;Film.Life=.24f;Film.Size=R.FRandRange(19.f,27.f);Film.Seed=R.FRand();
            ++ActiveParticles;--Droplets;
            break;
        }
    }
    // Separate cosmetic stream. Fan the liquid out along the wall or back out of flesh.
    // Short fast ribbons precede round beads, then contract into beads as the jet loses speed.
    const float Spin=R.FRandRange(0.f,2.f*PI);
    const float Scale=Far?1.72f:(Close?1.f:1.28f);
    const FVector Drift=Glance*(bBody? -54.f : 112.f);
    for(int32 I=0;I<Droplets;++I)
    {
        const bool Thread=I==0 || (I==3 && !Far);
        const bool Fine=I>=6;
        const float Angle=Spin+float(I)*2.3999632f+R.FRandRange(-.23f,.23f);
        float SinA,CosA;
        FMath::SinCos(&SinA,&CosA,Angle);
        const FVector Side=U*CosA+V*SinA;
        const float Out=bBody?R.FRandRange(104.f,216.f):R.FRandRange(52.f,124.f);
        const float Radial=bBody?R.FRandRange(42.f,116.f):R.FRandRange(112.f,207.f);
        FViperDrop& Drop=ViperDrops.AddDefaulted_GetRef();
        Drop.Normal=N;
        Drop.Origin=Point+N*1.85f+Side*R.FRandRange(.2f,1.55f);
        Drop.Velocity=(N*Out+Side*Radial+Drift)*(Thread?1.32f:(Fine?1.05f:.88f));
        Drop.Life=Thread?.205f:R.FRandRange(.145f,.325f);
        Drop.Age=0.f;
        Drop.Width=Scale*(Thread?1.7f:Fine?R.FRandRange(.57f,1.03f):R.FRandRange(1.25f,2.32f));
        Drop.Elongation=Thread?5.6f:(Fine?1.65f:.66f);
        Drop.Drag=Fine?6.5f:3.5f;
    }
    ActiveParticles+=Droplets;
    return true;
}

void UPoisonMaggotVenomFX::TickViper(float DeltaTime)
{
    ViperTransforms.Reset();
    // Analytic drag plus gravity. The actual contact plane clips the return arc without sweeps.
    for(int32 I=0;I<ViperDrops.Num();)
    {
        auto& P=ViperDrops[I];
        P.Age+=DeltaTime;
        const float T=P.Age,Age=T/P.Life;
        const float Damping=FMath::Exp(-P.Drag*T);
        const FVector Delta=P.Velocity*((1.f-Damping)/P.Drag)-FVector(0,0,352.f*T*T);
        const float Clearance=float(FVector::DotProduct(Delta,P.Normal))+1.85f;
        if(Age>=1.f || Clearance<.35f)
        {
            ViperDrops.RemoveAtSwap(I,1,EAllowShrinking::No);--ActiveParticles;
            continue;
        }
        const FVector Axis=(P.Velocity*Damping-FVector(0,0,704.f*T)).GetSafeNormal(SMALL_NUMBER,P.Normal);
        const float Neck=1.f-FMath::SmoothStep(.045f,.63f,Age);
        const float Width=P.Width*(1.f-FMath::SmoothStep(.50f,1.f,Age));
        const float Length=Width*(1.f+P.Elongation*Neck*Damping);
        const float Depth=.5f*(Width+(Length-Width)*FMath::Abs(float(FVector::DotProduct(Axis,P.Normal))));
        const FVector Center=P.Origin+Delta+P.Normal*FMath::Max(0.f,Depth-Clearance);
        ViperTransforms.Emplace(FRotationMatrix::MakeFromX(Axis).ToQuat(),Center,FVector(Length,Width,Width)*.01);
        ++I;
    }
    const int32 Visible=ViperTransforms.Num();
    if(!Visible)
    {
        ViperRenderer->SetVisibility(false);
        return;
    }
    // Fixed high-water capacity; never resize individual instances during a burst.
    if(!ViperRenderer->GetInstanceCount())
    {
        ViperTransforms.SetNum(ViperLimit);
        for(int32 I=Visible;I<ViperLimit;++I)ViperTransforms[I]=FTransform(FQuat::Identity,ViperTransforms[0].GetLocation(),FVector::ZeroVector);
        ViperRenderer->AddInstances(ViperTransforms,false,true,false);
    }
    else
    {
        while(ViperTransforms.Num()<ViperLimit)
            ViperTransforms.Emplace(FQuat::Identity,ViperTransforms[0].GetLocation(),FVector::ZeroVector);
        ViperRenderer->BatchUpdateInstancesTransforms(0,ViperTransforms,true,true,true);
    }
    if(!ViperRenderer->IsVisible())ViperRenderer->SetVisibility(true);
}
