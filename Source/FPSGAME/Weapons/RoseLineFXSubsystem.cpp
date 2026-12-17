#include "RoseLineFXSubsystem.h"
#include "RoseLineFlight.h"
#include "GameFramework/Actor.h"
#include "GameFramework/Pawn.h"
#include "Engine/GameInstance.h"
#include "Kismet/GameplayStatics.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"
#include "Sound/SoundConcurrency.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Engine/AssetManager.h"
#include "Engine/StaticMesh.h"
#include "Engine/StreamableManager.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"
#include "Materials/MaterialInterface.h"

namespace RoseLineFX
{
    static TAutoConsoleVariable<float> Strength(TEXT("fps.RoseLineFX"),1.f,
        TEXT("RoseLine cosmetic intensity, 0 to 1. Has no effect on hit resolution."));
    constexpr float Afterglow=.32f;
    constexpr float GlintLife=.105f;
    constexpr int32 Pollen=2;
    constexpr float MaxAge=.48f;
    constexpr float BurstSpeed=1.30f;
    constexpr int32 Ribbon=0;
    constexpr int32 Bloom=1;
}

bool URoseLineFXSubsystem::DoesSupportWorldType(EWorldType::Type Type) const
{
    return Type==EWorldType::Game || Type==EWorldType::PIE;
}

TStatId URoseLineFXSubsystem::GetStatId() const
{
    RETURN_QUICK_DECLARE_CYCLE_STAT(RoseLineFX,STATGROUP_Tickables);
}

void URoseLineFXSubsystem::OnWorldBeginPlay(UWorld& World)
{
    Super::OnWorldBeginPlay(World);
    if(World.GetNetMode()==NM_DedicatedServer ||
        (World.GetGameInstance() && World.GetGameInstance()->IsDedicatedServerInstance()))return;
    const TArray<FSoftObjectPath> Paths={Plane.ToSoftObjectPath(),PetalMesh.ToSoftObjectPath(),
        Filament.ToSoftObjectPath(),Velvet.ToSoftObjectPath(),DustMaterial.ToSoftObjectPath(),
        SnapA.ToSoftObjectPath(),SnapB.ToSoftObjectPath(),SnapC.ToSoftObjectPath(),
        Falloff.ToSoftObjectPath(),LocalVoices.ToSoftObjectPath(),WorldVoices.ToSoftObjectPath()};
    // Keep the stream handle alive until world teardown. Audio soft references
    // must survive GC even when the weapon has been holstered for a long time.
    Loading=UAssetManager::GetStreamableManager().RequestAsyncLoad(Paths,
        FStreamableDelegate::CreateWeakLambda(this,[this](){Prepare();}));
}

void URoseLineFXSubsystem::EnsureImpactPool()
{
    if(!Petals.IsEmpty())return;
    Petals.SetNum(PetalCount);
    Motes.SetNum(DustCount);
}

void URoseLineFXSubsystem::Prepare()
{
    if(bReady || !GetWorld())return;
    if(!Plane.Get() || !PetalMesh.Get() || !Filament.Get() || !Velvet.Get() || !DustMaterial.Get())
    {
        UE_LOG(LogTemp,Warning,TEXT("RoseLine FX could not load the ribbon, petal or dust assets."));
        return;
    }
    EnsureImpactPool();
    PetalUnits=FMath::Max(1.f,float(PetalMesh->GetBounds().BoxExtent.GetMax()*2.));
    // Two quads per flight, one shared draw batch for the strip and its bright head.
    const int32 Counts[BatchCount]={2*LineCount,PetalCount,DustCount};
    UMaterialInterface* const Layers[BatchCount]={Filament.Get(),Velvet.Get(),DustMaterial.Get()};
    for(int32 Batch=0;Batch<BatchCount;++Batch)
    {
        const int32 Count=Counts[Batch];
        auto* Instancer=NewObject<UInstancedStaticMeshComponent>(this);
        Instancer->SetMobility(EComponentMobility::Movable);
        Instancer->SetStaticMesh(Batch==RoseLineFX::Bloom?PetalMesh.Get():Plane.Get());
        Instancer->SetMaterial(0,Layers[Batch]);
        Instancer->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Instancer->SetGenerateOverlapEvents(false);
        Instancer->SetCanEverAffectNavigation(false);
        Instancer->SetCastShadow(false);
        Instancer->bReceivesDecals=false;
        Instancer->bAffectDistanceFieldLighting=false;
        Instancer->SetVisibleInRayTracing(false);
        Instancer->SetNumCustomDataFloats(3);
        Transforms[Batch].Init(FTransform(FQuat::Identity,FVector::ZeroVector,FVector::ZeroVector),Count);
        Changed[Batch].Init(false,Count);
        Instancer->PreAllocateInstancesMemory(Count);
        Instancer->AddInstances(Transforms[Batch],false,true,false);
        Instancer->RegisterComponentWithWorld(GetWorld());
        Renderers.Add(Instancer);
    }
    bReady=true;
}

void URoseLineFXSubsystem::Write(int32 Batch,int32 Index,const FTransform& Transform,float Strength,float Phase,float Variety)
{
    Transforms[Batch][Index]=Transform;
    auto* Renderer=Renderers[Batch].Get();
    Renderer->SetCustomDataValue(Index,0,Strength,false);
    Renderer->SetCustomDataValue(Index,1,Phase,false);
    Renderer->SetCustomDataValue(Index,2,Variety,false);
    Changed[Batch][Index]=true;
}

void URoseLineFXSubsystem::Hide(int32 Batch,int32 Index)
{
    if(Transforms[Batch][Index].GetScale3D().IsZero())return;
    Write(Batch,Index,FTransform(FQuat::Identity,FVector::ZeroVector,FVector::ZeroVector),0.f,0.f,0.f);
}

URoseLineFXSubsystem::FLine& URoseLineFXSubsystem::FindOrReserve(UObject* Source,int32 Id,double Now,bool& bExisting)
{
    // Keep a short record after fade-out so reordered packets cannot restart a leg.
    for(auto& Line:Lines)
        if(Line.Id==Id && Line.Source.Get()==Source && Now-Line.Born<2.)
        {
            bExisting=true;
            return Line;
        }
    bExisting=false;
    auto& Line=Lines[NextLine];
    NextLine=(NextLine+1)%LineCount;
    Line=FLine{};
    Line.Source=Source;Line.Id=Id;Line.Born=Now;
    return Line;
}

void URoseLineFXSubsystem::PlayDeparture(const UActorComponent* Source,int32 Id,const FVector& From,uint8 Cue) const
{
    const APawn* Shooter=Cast<APawn>(Source->GetOwner());
    if(!IsValid(Shooter) || !Loading)return;
    const bool bLocal=Shooter->IsLocallyControlled();
    if(!bLocal && !UGameplayStatics::AreAnyListenersWithinRange(this,From,2600.f))return;
    USoundBase* const Takes[]={SnapA.Get(),SnapB.Get(),SnapC.Get()};
    const int32 Index=Cue&3;
    if(Index>=int32(UE_ARRAY_COUNT(Takes)) || !Takes[Index])return;
    // Compensate the spatial master's gain to retain the audition mix.
    const float Level=(bLocal?.47f:.38f)*((Cue&4)?.794328f:1.f);
    const float Pitch=FRandomStream(Id).FRandRange(.988f,1.012f);
    if(bLocal)
    {
        if(LocalVoices.IsValid())
            UGameplayStatics::PlaySound2D(this,Takes[Index],Level,Pitch,0.f,LocalVoices.Get(),Shooter,false);
    }
    else if(Falloff.IsValid() && WorldVoices.IsValid())
        UGameplayStatics::PlaySoundAtLocation(this,Takes[Index],From,Level,Pitch,0.f,Falloff.Get(),WorldVoices.Get());
}

void URoseLineFXSubsystem::BeginFlight(UActorComponent* Source,int32 Id,const FVector& From,const FVector& Aim,AActor* Target,float Transit,uint8 Cue)
{
    if(!Source || !GetWorld() || GetWorld()->GetNetMode()==NM_DedicatedServer)return;
    const float Distance=float((Aim-From).Size());
    const float Speed=RoseLineFlight::Speed(Distance);
    if(Transit>Distance/Speed+.08f)return;
    const double Now=GetWorld()->GetTimeSeconds();
    bool bExisting=false;
    FLine& Line=FindOrReserve(Source,Id,Now,bExisting);
    if(bExisting)return;
    PlayDeparture(Source,Id,From,Cue);
    if(RoseLineFX::Strength.GetValueOnGameThread()<=0.f)return;
    Line.From=Line.Head=From;
    Line.To=Aim;
    Line.Speed=Speed;
    if(IsValid(Target))
    {
        Line.Target=Target;
        Line.TargetOrigin=Target->GetActorLocation();
    }
    // Limit catch-up so a client sees the departure even with moderate latency.
    Line.Born=Line.Updated=Now-FMath::Min(Transit,.25f*Distance/Speed);
    Line.Active=bActive=true;
}

void URoseLineFXSubsystem::Play(UObject* Source,int32 Id,const FVector& From,const FVector& To,
    const FVector& Normal,bool bTargetHit,float Transit)
{
    if(!Source || !GetWorld() || Transit>=RoseLineFX::MaxAge || RoseLineFX::Strength.GetValueOnGameThread()<=0.f)return;
    const double Now=GetWorld()->GetTimeSeconds();
    bool bExisting=false;
    FLine& Line=FindOrReserve(Source,Id,Now,bExisting);
    if(bExisting && Line.Resolved)return;
    // The endpoint is authoritative. A missing start still gets a single impact
    // and a residual line without replaying the flight after damage was dealt.
    Line.From=From;
    Line.To=Line.Head=To;
    Line.Target.Reset();
    Line.Ended=Now-FMath::Min(Transit,.032f);
    Line.Resolved=true;
    Line.Hit=bTargetHit;
    Line.Active=bActive=true;
    if(!bTargetHit)return;
    // Hits may arrive while the render assets are still streaming.
    EnsureImpactPool();

    const FVector N=Normal.GetSafeNormal(SMALL_NUMBER,FVector::UpVector);
    FVector U,V;
    N.FindBestAxisVectors(U,V);
    FRandomStream Stream(Id);
    const float Offset=Stream.FRandRange(0.f,2.f*PI);
    for(int32 I=0;I<FlowersPerHit;++I)
    {
        FPetal& P=Petals[NextPetal];
        NextPetal=(NextPetal+1)%PetalCount;
        P.Active=true;
        P.Born=Line.Ended+Stream.FRandRange(0.f,.008f);
        P.Life=Stream.FRandRange(.46f,.64f);
        P.Size=Stream.FRandRange(3.6f,6.1f);
        P.Shade=Stream.FRand();
        P.Phase=Stream.FRandRange(0.f,2.f*PI);
        const float Angle=Offset+I*(2.f*PI/FlowersPerHit)+Stream.FRandRange(-.16f,.16f);
        const FVector Radial=U*FMath::Cos(Angle)+V*FMath::Sin(Angle);
        P.Origin=To+N*2.3+Radial*Stream.FRandRange(2.f,4.3f);
        P.Drift=FVector::CrossProduct(N,Radial);
        P.Velocity=Radial*(RoseLineFX::BurstSpeed*Stream.FRandRange(107.f,188.f))+N*Stream.FRandRange(32.f,83.f)
            +FVector::UpVector*Stream.FRandRange(20.f,59.f);
        P.Axis=(P.Drift+N*Stream.FRandRange(-.6f,.6f)).GetSafeNormal();
        P.Facing=FRotationMatrix::MakeFromXZ(Radial,N).ToQuat();
        P.Spin=Stream.FRandRange(6.f,13.f)*(I%2?-1.f:1.f);
    }
    // A fast, outward scatter followed by smaller drifting grains. All clients
    // draw from the same hit seed, with no additional RPC or gameplay timers.
    for(int32 I=0;I<DustPerHit;++I)
    {
        FDust& P=Motes[NextDust];
        NextDust=(NextDust+1)%DustCount;
        const bool bFast=I%3==0;
        const float Angle=Offset+I*2.399963f+Stream.FRandRange(-.20f,.20f);
        const FVector Radial=U*FMath::Cos(Angle)+V*FMath::Sin(Angle);
        P.Active=true;
        P.Born=Line.Ended+(bFast?0.f:Stream.FRandRange(.006f,.030f));
        P.Life=bFast?Stream.FRandRange(.36f,.56f):Stream.FRandRange(.68f,1.f);
        P.Size=Stream.FRandRange(8.2f,15.8f);
        P.Shade=Stream.FRand();
        P.Phase=Stream.FRandRange(0.f,2.f*PI);
        P.Lift=bFast?-48.f:Stream.FRandRange(38.f,76.f);
        P.Origin=To+N*Stream.FRandRange(2.f,6.f)+Radial*Stream.FRandRange(2.f,9.f);
        P.Side=FVector::CrossProduct(N,Radial);
        P.Velocity=Radial*(RoseLineFX::BurstSpeed*(bFast?Stream.FRandRange(248.f,360.f):Stream.FRandRange(95.f,209.f)))
            +N*Stream.FRandRange(44.f,116.f)+FVector::UpVector*Stream.FRandRange(8.f,62.f);
    }
}

void URoseLineFXSubsystem::Tick(float DeltaTime)
{
    using namespace RoseLineFX;
    UWorld* World=GetWorld();
    const double Now=World->GetTimeSeconds();
    const float Gain=FMath::Clamp(RoseLineFX::Strength.GetValueOnGameThread(),0.f,1.f);
    FVector Eye=FVector::ZeroVector;
    FRotator View=FRotator::ZeroRotator;
    int32 Width=1920,Height=1080;
    float FOV=90.f;
    if(auto* PC=World->GetFirstPlayerController())
    {
        PC->GetPlayerViewPoint(Eye,View);
        PC->GetViewportSize(Width,Height);
        if(PC->PlayerCameraManager)FOV=PC->PlayerCameraManager->GetFOVAngle();
    }
    const FVector Forward=View.Vector();
    const float PixelFactor=2.f*FMath::Tan(FMath::DegreesToRadians(FMath::Clamp(FOV,10.f,160.f)*.5f))/FMath::Max(1,Width);
    bActive=false;
    for(int32 I=0;I<LineCount;++I)
    {
        FLine& Line=Lines[I];
        if(!Line.Active)continue;
        const int32 Glint=I+LineCount;
        float Phase=0.f;
        float Fade=0.f;
        if(Line.Resolved)
        {
            Fade=FMath::Max(0.f,float(Now-Line.Ended))/Afterglow;
            Phase=1.f+Fade;
        }
        else
        {
            // Integrate at the same speed as the authority. The visible strip
            // stops at the bead instead of pre-lighting the whole route.
            FVector Aim=Line.To;
            if(const auto* Target=Line.Target.Get())Aim+=Target->GetActorLocation()-Line.TargetOrigin;
            const FVector Delta=Aim-Line.Head;
            const float Left=float(Delta.Size());
            const float Step=FMath::Min3(Left,FMath::Max(0.f,float(Now-Line.Updated))*Line.Speed,
                FMath::Max(0.f,RoseLineFlight::RangeCM-Line.Travelled));
            Line.Updated=Now;
            if(Left>SMALL_NUMBER)Line.Head+=Delta*(Step/Left);
            Line.Travelled+=Step;
            Phase=Line.Travelled/FMath::Max(1.f,Line.Travelled+Left-Step);
            // If the unreliable terminal packet never arrives, retire the
            // prediction without inventing a hit, a second hop or petals.
            if(Line.Ended==0. && (Left<=Step+.1f || Line.Travelled>=RoseLineFlight::RangeCM-.1f))
                Line.Ended=Now+.055;
            const double Timeout=Line.Born+RoseLineFlight::RangeCM/Line.Speed+.055;
            const double Stop=Line.Ended>0.?FMath::Min(Timeout,Line.Ended):Timeout;
            Fade=FMath::Max(0.f,float(Now-Stop))/.13f;
        }
        if(Fade>=1.f || Gain<=0.f)
        {
            Line.Active=false;
            Hide(Ribbon,I);Hide(Ribbon,Glint);
            continue;
        }
        bActive=true;
        const float Seed=float((uint32(Line.Id)*2654435761u)>>16)/65535.f;
        const float HeadDepth=FVector::DotProduct(Line.Head-Eye,Forward);
        constexpr float Near=65.f;
        const float Spark=Line.Resolved?(Line.Hit?1.f-FMath::SmoothStep(.12f,1.f,Fade*Afterglow/GlintLife):0.f):1.f-Fade;
        if(Spark>0.f && HeadDepth>Near && HeadDepth<10500.f)
        {
            // The bead stays circular even on nearly end-on trajectories.
            const float Alpha=Gain*Spark*FMath::SmoothStep(Near,185.f,HeadDepth)
                *(1.f-FMath::SmoothStep(7100.f,10500.f,HeadDepth));
            const float Diameter=FMath::Min(69.f,HeadDepth*PixelFactor*(Line.Resolved?35.f:30.f));
            const FVector TowardEye=(Eye-Line.Head).GetSafeNormal();
            const FQuat Face=FRotationMatrix::MakeFromZX(TowardEye,View.RotateVector(FVector::RightVector)).ToQuat();
            Write(Ribbon,Glint,FTransform(Face,Line.Head+TowardEye*1.6,FVector(Diameter/100.f,Diameter/100.f,1.f)),
                Alpha,-1.f-Phase,Seed);
        }
        else Hide(Ribbon,Glint);

        FVector A=Line.From,B=Line.Head;
        const float DepthA=FVector::DotProduct(A-Eye,Forward),DepthB=HeadDepth;
        if(FMath::Max(DepthA,DepthB)<=Near){Hide(Ribbon,I);continue;}
        if(DepthA<Near)A=FMath::Lerp(A,B,(Near-DepthA)/(DepthB-DepthA));
        else if(DepthB<Near)B=FMath::Lerp(B,A,(Near-DepthB)/(DepthA-DepthB));
        const FVector Span=B-A,Center=(A+B)*.5;
        const float Length=Span.Size();
        const float Depth=FVector::DotProduct(Center-Eye,Forward);
        const float NearDepth=FMath::Max(Near,FMath::Min(DepthA,DepthB));
        if(Length<.5f || Depth>10500.f){Hide(Ribbon,I);continue;}
        const float Diameter=FMath::Min(80.f,FMath::Min(FMath::Max(6.f,Depth*PixelFactor*27.f),NearDepth*PixelFactor*31.f));
        const float Alpha=Gain*(1.f-FMath::SmoothStep(.20f,1.f,Fade))*FMath::SmoothStep(Near,195.f,Depth)
            *(1.f-FMath::SmoothStep(7100.f,10500.f,Depth));
        const FQuat Q=FRotationMatrix::MakeFromXZ(Span,Eye-Center).ToQuat();
        Write(Ribbon,I,FTransform(Q,Center,FVector(Length/100.f,Diameter/100.f,1.f)),Alpha,Phase,Seed);
    }
    for(int32 I=0;I<PetalCount;++I)
    {
        FPetal& P=Petals[I];
        if(!P.Active)continue;
        const float Age=Now-P.Born;
        if(Age>=P.Life || Gain<=0.f){P.Active=false;Hide(Bloom,I);continue;}
        bActive=true;
        if(Age<0.f){Hide(Bloom,I);continue;}
        const float T=Age/P.Life;
        const float Drift=(FMath::Sin(Age*19.f+P.Phase)-FMath::Sin(P.Phase))*3.1f*T;
        // Give the burst a faster start but keep the longer tail near the hit.
        const FVector Pos=P.Origin+P.Velocity*((1.f-FMath::Exp(-6.5f*Age))/6.5f)
            +P.Drift*Drift-FVector::UpVector*(90.f*Age*Age);
        const float Depth=FVector::DotProduct(Pos-Eye,Forward);
        if(Depth<84.f || Depth>4600.f){Hide(Bloom,I);continue;}
        const float Alpha=Gain*.90f*FMath::SmoothStep(84.f,235.f,Depth)*(1.f-FMath::SmoothStep(2450.f,4600.f,Depth))
            *FMath::SmoothStep(0.f,.008f,Age)*(1.f-FMath::SmoothStep(.55f,1.f,T));
        const float Size=FMath::Min(P.Size,Depth*PixelFactor*12.f)*(1.f-.40f*T*T)/PetalUnits;
        const FQuat Q=FQuat(P.Axis,Age*P.Spin+.32f*FMath::Sin(P.Phase+Age*18.f))*P.Facing;
        Write(Bloom,I,FTransform(Q,Pos,FVector(Size)),Alpha,T,P.Shade);
    }
    for(int32 I=0;I<DustCount;++I)
    {
        FDust& P=Motes[I];
        if(!P.Active)continue;
        const float Age=Now-P.Born;
        if(Age>=P.Life || Gain<=0.f){P.Active=false;Hide(Pollen,I);continue;}
        bActive=true;
        if(Age<0.f){Hide(Pollen,I);continue;}
        const float T=Age/P.Life;
        const float Flutter=FMath::Sin(P.Phase+Age*14.f)-FMath::Sin(P.Phase);
        const FVector Pos=P.Origin+P.Velocity*((1.f-FMath::Exp(-7.f*Age))/7.f)
            +P.Side*(Flutter*5.5f*T)+FVector::UpVector*(P.Lift*Age*T);
        const float Depth=FVector::DotProduct(Pos-Eye,Forward);
        if(Depth<90.f || Depth>6200.f){Hide(Pollen,I);continue;}
        const float Alpha=Gain*FMath::SmoothStep(90.f,225.f,Depth)*(1.f-FMath::SmoothStep(3200.f,6200.f,Depth))
            *FMath::SmoothStep(0.f,.009f,Age)*(1.f-FMath::SmoothStep(.47f,1.f,T));
        const float Pixel=Depth*PixelFactor;
        const float Size=FMath::Min(29.f,FMath::Clamp(P.Size,Pixel*9.5f,Pixel*19.f))*(1.f-.34f*T)/100.f;
        const float Stretch=1.f+(P.Lift<0.f?1.45f:.18f)*(1.f-FMath::SmoothStep(.03f,.44f,T));
        const FQuat Q=FRotationMatrix::MakeFromZX(Eye-Pos,P.Velocity).ToQuat();
        Write(Pollen,I,FTransform(Q,Pos,FVector(Size*Stretch,Size,1.)),Alpha,T,P.Shade);
    }
    // Send only occupied or newly cleared spans. Coalesce small holes and
    // keep wraparound as two ranges, marking the render state dirty just once.
    for(int32 Batch=0;Batch<BatchCount;++Batch)
    {
        int32 First=INDEX_NONE,Last=INDEX_NONE;
        auto Flush=[&](bool bFinal)
        {
            TArrayView<const FTransform> Span(Transforms[Batch].GetData()+First,Last-First+1);
            Renderers[Batch]->BatchUpdateInstancesTransforms(First,Span,true,bFinal,true);
        };
        for(TConstSetBitIterator<> It(Changed[Batch]);It;++It)
        {
            const int32 Index=It.GetIndex();
            if(First==INDEX_NONE)First=Index;
            else if(Index>Last+8){Flush(false);First=Index;}
            Last=Index;
        }
        if(First!=INDEX_NONE)
        {
            Flush(true);
            Changed[Batch].SetRange(0,Changed[Batch].Num(),false);
        }
    }
}

void URoseLineFXSubsystem::Deinitialize()
{
    bReady=bActive=false;
    if(Loading){Loading->CancelHandle();Loading.Reset();}
    for(const auto& Renderer:Renderers)if(IsValid(Renderer))Renderer->DestroyComponent();
    Renderers.Reset();
    Super::Deinitialize();
}
