#include "ThermalTargetSubsystem.h"
#include "../Building/BronzeTorch.h"
#include "../Monsters/MonsterCombatComponent.h"
#include "Camera/CameraComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/AssetManager.h"
#include "Engine/StreamableManager.h"
#include "Engine/World.h"
#include "Engine/StaticMesh.h"
#include "GameFramework/Character.h"
#include "Materials/MaterialInterface.h"
#include "NiagaraComponent.h"
#include "TimerManager.h"

namespace ThermalTargets
{
const FSoftObjectPath Sphere(TEXT("/Engine/BasicShapes/Sphere.Sphere"));
const FSoftObjectPath Body(TEXT("/Game/Weapons/ThermalScope20261006/Runtime/M_ThermalBody.M_ThermalBody"));
const FSoftObjectPath Fire(TEXT("/Game/Weapons/ThermalScope20261006/Runtime/M_ThermalFire.M_ThermalFire"));
}
void UThermalTargetSubsystem::Initialize(FSubsystemCollectionBase& Collection)
{
    Super::Initialize(Collection);
    if(GetWorld()->GetNetMode()==NM_DedicatedServer)return;
    Resources=UAssetManager::GetStreamableManager().RequestAsyncLoad(
        TArray<FSoftObjectPath>{ThermalTargets::Sphere,ThermalTargets::Body,ThermalTargets::Fire},
        FStreamableDelegate::CreateWeakLambda(this,[this]()
        {
            HeatMesh=Cast<UStaticMesh>(ThermalTargets::Sphere.ResolveObject());
            BodyMaterial=Cast<UMaterialInterface>(ThermalTargets::Body.ResolveObject());
            FireMaterial=Cast<UMaterialInterface>(ThermalTargets::Fire.ResolveObject());
        }));
}
void UThermalTargetSubsystem::Deinitialize()
{
    if(UWorld* World=GetWorld())
    {
        World->GetTimerManager().ClearTimer(RefreshTimer);
        World->GetTimerManager().ClearTimer(IdleCleanupTimer);
    }
    for(auto& Target:Targets)Release(Target);
    Targets.Reset();Viewers.Reset();Resources.Reset();
    bFastCatchupScheduled=false;
    Super::Deinitialize();
}
void UThermalTargetSubsystem::RegisterMonster(UMonsterCombatComponent* Combat)
{
    if(!Combat||GetWorld()->GetNetMode()==NM_DedicatedServer)return;
    const auto* Character=Cast<ACharacter>(Combat->GetOwner());
    auto* Source=Character?Character->GetMesh():nullptr;
    if(!Source)return;
    for(const auto& T:Targets)if(T.Source==Source)return;
    auto& T=Targets.AddDefaulted_GetRef();T.Source=Source;T.Combat=Combat;
}
void UThermalTargetSubsystem::RegisterFire(UPrimitiveComponent* Source,FVector Extent,FVector Offset,float Duration)
{
    if(!Source||!Source->GetWorld()||Source->GetWorld()->GetNetMode()==NM_DedicatedServer)return;
    auto* System=Source->GetWorld()->GetSubsystem<UThermalTargetSubsystem>();if(!System)return;
    // Pooled Niagara components can be reused by the same producer.
    const double Expires=Duration>0?Source->GetWorld()->GetTimeSeconds()+Duration:-1.;
    for(auto& T:System->Targets)if(T.Source==Source){System->Release(T);T.Extent=Extent;T.Offset=Offset;T.Expires=Expires;return;}
    auto& T=System->Targets.AddDefaulted_GetRef();T.Source=Source;T.Extent=Extent;T.Offset=Offset;T.Fire=true;
    T.Expires=Expires;
}
void UThermalTargetSubsystem::SetViewer(UCameraComponent* Camera,bool Active,bool bCaptureOnly)
{
    if(!Camera||!GetWorld()||GetWorld()->GetNetMode()==NM_DedicatedServer)return;
    const bool HadViewers=!Viewers.IsEmpty();
    bool bModeChanged=false;
    if(Active)
    {
        if(bool* Existing=Viewers.Find(Camera))
        {
            bModeChanged=(*Existing!=bCaptureOnly);
            *Existing=bCaptureOnly;
        }
        else Viewers.Add(Camera,bCaptureOnly);
    }
    else Viewers.Remove(Camera);
    if(HadViewers==!Viewers.IsEmpty()&&!bModeChanged)return;
    UWorld* World=GetWorld();
    if(!World)return;
    if(Viewers.IsEmpty())
    {
        World->GetTimerManager().ClearTimer(RefreshTimer);
        bFastCatchupScheduled=false;
        // Hide proxies instead of destroying synchronously so repeated ADS toggling
        // incurs zero component destruction/reconstruction hitch; reclaim after 15 s idle.
        for(auto& T:Targets)SetProxyActive(T,false,true);
        World->GetTimerManager().SetTimer(IdleCleanupTimer,this,&UThermalTargetSubsystem::ReleaseAllProxies,15.f,false);
    }
    else
    {
        World->GetTimerManager().ClearTimer(IdleCleanupTimer);
        Refresh();
        if(!bFastCatchupScheduled)
            World->GetTimerManager().SetTimer(RefreshTimer,this,&UThermalTargetSubsystem::Refresh,.2f,true);
    }
}
void UThermalTargetSubsystem::Release(FTarget& T)
{if(auto* P=T.Proxy.Get())P->DestroyComponent();T.Proxy.Reset();T.bProxyActive=false;}
void UThermalTargetSubsystem::ReleaseAllProxies()
{
    if(!Viewers.IsEmpty())return;
    for(auto& T:Targets)Release(T);
}
void UThermalTargetSubsystem::SetProxyActive(FTarget& T,bool bActive,bool bCaptureOnly)
{
    auto* P=T.Proxy.Get();
    if(!P){T.bProxyActive=false;return;}
    if(P->bVisibleInSceneCaptureOnly!=bCaptureOnly)P->SetVisibleInSceneCaptureOnly(bCaptureOnly);
    if(T.bProxyActive!=bActive||P->bRenderCustomDepth!=bActive||P->IsVisible()!=bActive)
    {
        P->SetRenderCustomDepth(bActive);
        P->SetVisibility(bActive,false);
        T.bProxyActive=bActive;
    }
}
void UThermalTargetSubsystem::CreateProxy(FTarget& T,bool bCaptureOnly)
{
    auto* Source=T.Source.Get();if(!Source||!BodyMaterial||!FireMaterial||!HeatMesh)return;
    UPrimitiveComponent* Proxy=nullptr;
    if(T.Fire)
    {
        auto* Mesh=NewObject<UStaticMeshComponent>(Source->GetOwner());
        Mesh->SetStaticMesh(HeatMesh);Mesh->SetMaterial(0,FireMaterial);Proxy=Mesh;
    }
    else if(auto* Body=Cast<USkeletalMeshComponent>(Source))
    {
        if(!Body->GetSkeletalMeshAsset())return;
        auto* Mesh=NewObject<USkeletalMeshComponent>(Source->GetOwner());
        Mesh->SetSkeletalMeshAsset(Body->GetSkeletalMeshAsset());
        Mesh->SetLeaderPoseComponent(Body);Mesh->bUseBoundsFromLeaderPoseComponent=true;
        Mesh->VisibilityBasedAnimTickOption=EVisibilityBasedAnimTickOption::OnlyTickPoseWhenRendered;
        Mesh->PrimaryComponentTick.bStartWithTickEnabled=false;
        Mesh->SetComponentTickEnabled(false);
        for(int32 I=0;I<Mesh->GetNumMaterials();++I)Mesh->SetMaterial(I,BodyMaterial);
        Proxy=Mesh;
    }
    if(!Proxy)return;
    Proxy->SetupAttachment(Source);Proxy->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    Proxy->SetGenerateOverlapEvents(false);Proxy->SetCanEverAffectNavigation(false);
    Proxy->SetCastShadow(false);Proxy->bReceivesDecals=false;
    Proxy->SetVisibleInRayTracing(false);
    Proxy->SetAffectDynamicIndirectLighting(false);
    Proxy->SetAffectDistanceFieldLighting(false);
    // In physical PiP scope mode, thermal post-process runs ONLY inside the scope SceneCapture;
    // skipping the main view's CustomDepth pass eliminates up to 96 redundant skinned draws.
    Proxy->SetVisibleInSceneCaptureOnly(bCaptureOnly);
    Proxy->SetRenderInMainPass(false);Proxy->SetRenderInDepthPass(false);
    Proxy->SetRenderCustomDepth(true);Proxy->SetCustomDepthStencilValue(T.Fire?241:240);
    Proxy->SetCustomDepthStencilWriteMask(ERendererStencilMask::ERSM_Default);
    if(T.Fire)
    {
        // Physical heat envelope, independently sized from Niagara's spawn scale.
        Proxy->SetAbsolute(false,false,true);Proxy->SetRelativeLocation(T.Offset/Source->GetComponentScale().GetAbs().ComponentMax(FVector(.001f)));
        Proxy->SetWorldScale3D(T.Extent/50.f);
    }
    Source->GetOwner()->AddInstanceComponent(Proxy);Proxy->RegisterComponent();
    T.Proxy=Proxy;T.bProxyActive=true;
}
void UThermalTargetSubsystem::Refresh()
{
    for(auto It=Viewers.CreateIterator();It;++It)if(!It.Key().IsValid())It.RemoveCurrent();
    UWorld* World=GetWorld();
    if(!World)return;
    if(Viewers.IsEmpty())
    {
        World->GetTimerManager().ClearTimer(RefreshTimer);
        bFastCatchupScheduled=false;
        for(auto& T:Targets)SetProxyActive(T,false,true);
        return;
    }
    bool bCaptureOnly=true;
    for(const auto& Pair:Viewers)if(!Pair.Value){bCaptureOnly=false;break;}
    struct FCandidate {int32 Index;bool bInFront;double Distance;};
    TArray<FCandidate> Candidates;
    const double Now=World->GetTimeSeconds();
    for(int32 I=Targets.Num()-1;I>=0;--I)
    {
        auto& T=Targets[I];auto* Source=T.Source.Get();
        if(!Source||(!T.Fire&&!T.Combat.IsValid())||(T.Expires>0&&Now>=T.Expires)){Release(T);Targets.RemoveAtSwap(I);continue;}
    }
    for(int32 I=0;I<Targets.Num();++I)
    {
        auto& T=Targets[I];auto* Source=T.Source.Get();
        const auto* Torch = T.Fire ? Cast<ABronzeTorch>(Source->GetOwner()) : nullptr;
        // The flame emitter can sleep while the physical torch is still burning.
        const bool Alive = T.Fire ? Source->IsVisible() && (Torch ? Torch->HasBurningFlame() : Source->IsActive())
                                  : !T.Combat->IsDead();
        if(!Alive||Source->GetOwner()->IsHidden()){Release(T);continue;}
        double Distance=DBL_MAX;
        bool bInFront=false;
        bool bInHemisphere=false;
        const FVector TargetLoc=Source->GetComponentLocation();
        for(const auto& Pair:Viewers)if(const auto* Camera=Pair.Key.Get())
        {
            const FVector Offset=TargetLoc-Camera->GetComponentLocation();
            const double DistSq=Offset.SizeSquared();
            if(DistSq<Distance)Distance=DistSq;
            if(DistSq<=FMath::Square(2500.))
            {
                bInFront=true;bInHemisphere=true;
            }
            else if(DistSq<=FMath::Square(25000.))
            {
                const double InvDist=FMath::InvSqrt(DistSq);
                const double CosAngle=FVector::DotProduct(Camera->GetForwardVector(),Offset)*InvDist;
                if(CosAngle>=0.25)bInFront=true;
                if(CosAngle>=-0.10)bInHemisphere=true;
            }
        }
        if(Distance>FMath::Square(25000.)||!bInHemisphere){SetProxyActive(T,false,bCaptureOnly);continue;}
        Candidates.Add({I,bInFront,Distance});
    }
    // Prioritize targets inside the forward sight cone first so visible enemies light up on frame 0.
    Candidates.Sort([](const FCandidate& A,const FCandidate& B)
    {
        if(A.bInFront!=B.bInFront)return A.bInFront;
        return A.Distance<B.Distance;
    });
    constexpr int32 MaxNewProxiesPerRefresh=12;
    int32 Bodies=0,Fires=0,CreatedThisRefresh=0;
    bool bDeferredCreation=false;
    for(const auto& C:Candidates)
    {
        auto& T=Targets[C.Index];
        bool Selected=T.Fire?Fires<32:Bodies<96;
        if(Selected&&T.Fire)
        {
            // A broad heat envelope must not leak around a wall that separates
            // its source from the observer. Pixel depth still clips its contour.
            Selected=false;
            for(const auto& Pair:Viewers)if(const auto* Camera=Pair.Key.Get())
            {
                FCollisionQueryParams Query(SCENE_QUERY_STAT(ThermalFireOcclusion),false,Camera->GetOwner());
                Query.AddIgnoredActor(T.Source->GetOwner());FHitResult Hit;
                const FVector Center=T.Source->GetComponentLocation()+T.Source->GetComponentQuat().RotateVector(T.Offset);
                if(!World->LineTraceSingleByChannel(Hit,Camera->GetComponentLocation(),Center,ECC_Visibility,Query)){Selected=true;break;}
            }
        }
        if(!Selected){SetProxyActive(T,false,bCaptureOnly);continue;}
        if(T.Fire)++Fires;else ++Bodies;
        if(!T.Proxy.IsValid())
        {
            if(CreatedThisRefresh<MaxNewProxiesPerRefresh)
            {
                CreateProxy(T,bCaptureOnly);
                ++CreatedThisRefresh;
            }
            else bDeferredCreation=true;
        }
        else SetProxyActive(T,true,bCaptureOnly);
    }
    // If initial proxy population hit the per-frame cap, finish the remaining off-axis
    // targets quickly on 0.05 s ticks before settling back to the 0.20 s cadence.
    if(bDeferredCreation!=bFastCatchupScheduled)
    {
        bFastCatchupScheduled=bDeferredCreation;
        World->GetTimerManager().SetTimer(RefreshTimer,this,&UThermalTargetSubsystem::Refresh,bDeferredCreation?.05f:.2f,true);
    }
}
