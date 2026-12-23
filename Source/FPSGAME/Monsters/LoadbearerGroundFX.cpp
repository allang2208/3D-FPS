#include "LoadbearerLord.h"
#include "LoadbearerResonator.h"
#include "../Production/ProductionHarvestAssets.h"
#include "../Weapons/FPSImpactFXSubsystem.h"
#include "../Weapons/Throwables/ThrowableTypes.h"
#include "../WorldGeneration/FluidPresentationSubsystem.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/CapsuleComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "Materials/MaterialInterface.h"
#include "NiagaraComponent.h"
#include "NiagaraFunctionLibrary.h"
#include "NiagaraSystem.h"

namespace LoadbearerGround
{
    constexpr int32 MaxStones=28;
    constexpr int32 MaxPuffs=14;
    constexpr double Range=3600.;
    constexpr const TCHAR* PlanePath=TEXT("/Engine/BasicShapes/Plane.Plane");

    struct FStone
    {
        FVector Origin,Normal,Drift,Scale;
        FRotator Rotation,Spin;
        double Born;
        float Launch,Radius,Life;
    };

    struct FPuff
    {
        FVector Origin,Normal,Travel,Wind;
        double Born;
        float Width,Height,Opacity,Seed,Life;
        bool bLeapDust=false;
    };

    // Fixed slots, lazy registration. The origin is world anchored, even on a moving character.
    UInstancedStaticMeshComponent* Layer(AActor* Owner,UStaticMesh* Mesh,UMaterialInterface* Material)
    {
        if(!Mesh) return nullptr;
        auto* C=NewObject<UInstancedStaticMeshComponent>(Owner);
        Owner->AddInstanceComponent(C);
        C->SetMobility(EComponentMobility::Movable);
        C->SetAbsolute(true,true,true);
        C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        C->SetGenerateOverlapEvents(false);
        C->SetCanEverAffectNavigation(false);
        C->SetCastShadow(false);
        C->SetVisibleInRayTracing(false);
        C->bReceivesDecals=false;
        C->bAffectDistanceFieldLighting=false;
        C->bAffectDynamicIndirectLighting=false;
        C->SetCullDistance(float(Range+250.));
        C->SetStaticMesh(Mesh);
        if(Material)
        {
            C->NumCustomDataFloats=3;
            C->SetMaterial(0,Material);
        }
        else if(Mesh->GetNumLODs()>1) C->ForcedLodModel=2;
        return C;
    }

    void BeginLayer(UInstancedStaticMeshComponent* C,TArray<FTransform>& Poses,int32 Count,const FVector& Origin)
    {
        if(!C->IsRegistered())
        {
            C->SetWorldLocation(Origin);
            Poses.Init(FTransform(FQuat::Identity,FVector::ZeroVector,FVector::ZeroVector),Count);
            C->AddInstances(Poses,false,false,false);
            C->RegisterComponent();
        }
        else if(!C->IsVisible())
        {
            C->SetWorldLocation(Origin);
            C->SetVisibility(true);
        }
    }
}

struct FLoadbearerGroundFX
{
    TArray<LoadbearerGround::FStone> Stones;
    TArray<LoadbearerGround::FPuff> Puffs;
    TArray<FTransform> Rocks,Smoke;
    TWeakObjectPtr<APlayerCameraManager> Camera;
};

void ALoadbearerLord::GatherGroundAssets(TArray<FSoftObjectPath>& Out)
{
    Out.AddUnique(ProductionHarvestAssets::Debris());
    Out.AddUnique(ProductionHarvestAssets::RockPowder());
    Out.AddUnique(FSoftObjectPath(LoadbearerGround::PlanePath));
    Out.AddUnique(FSoftObjectPath(ThrowableAssets::NiagaraSparkBurst));
}

void ALoadbearerLord::PrepareGroundFX()
{
    if(GetNetMode()==NM_DedicatedServer || !Axe || GroundFX) return;
    GroundFX=MakeShared<FLoadbearerGroundFX>();
    AxeSparkBurst=Cast<UNiagaraSystem>(FSoftObjectPath(ThrowableAssets::NiagaraSparkBurst).TryLoad());
    StoneFragments=LoadbearerGround::Layer(this,Cast<UStaticMesh>(ProductionHarvestAssets::Debris().TryLoad()),nullptr);
    // M_StonePowder uses the approved 8x8 Mantaflow V14 density and RollingSmoke shader.
    auto* DustMaterial=Cast<UMaterialInterface>(ProductionHarvestAssets::RockPowder().TryLoad());
    if(DustMaterial)
        MineralSmoke=LoadbearerGround::Layer(this,Cast<UStaticMesh>(FSoftObjectPath(LoadbearerGround::PlanePath).TryLoad()),DustMaterial);
}

void ALoadbearerLord::EmitAxeContact(FVector Edge,FVector Travel,bool bTrail,int32 Ordinal,float Late,bool bThrown,bool bStoneHit)
{
    using namespace LoadbearerGround;
    UWorld* World=GetWorld();
    if(!World || World->bIsTearingDown || !GroundFX || GetNetMode()==NM_DedicatedServer || IsHidden()) return;
    // A valid impact behind the listener is still audible when sparks are culled.
    if(Audio)GroundAudio(Edge,bTrail,bThrown,bStoneHit);
    FLoadbearerGroundFX& State=*GroundFX;
    double Nearest=Range*Range;
    APlayerCameraManager* Local=nullptr;
    for(auto It=World->GetPlayerControllerIterator(); It; ++It)
    {
        const auto* PC=It->Get();
        if(!PC || !PC->IsLocalController() || !PC->PlayerCameraManager) continue;
        const FVector ToEdge=Edge-PC->PlayerCameraManager->GetCameraLocation();
        const double D=ToEdge.SizeSquared();
        if(D<Nearest && (ToEdge|PC->PlayerCameraManager->GetCameraRotation().Vector())>-130.)
        {
            Local=PC->PlayerCameraManager;
            Nearest=D;
        }
    }
    if(!Local) return;
    const bool bFar=Nearest>FMath::Square(1800.);
    if(bFar && bTrail && Ordinal%2!=0) return;
    auto* Budget=World->GetSubsystem<UFluidPresentationSubsystem>();
    if(Budget && !Budget->ReserveGeometryQueries(2)) return;

    // Project the moving hook onto the floor. Reject ledges, walls across the
    // stroke, steep faces and objects well above/below the nominal foot plane.
    const FVector Up=FVector::UpVector;
    const FVector Feet=GetActorLocation()-Up*GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
    const FVector Base(Edge.X,Edge.Y,(bThrown || bStoneHit) ? Edge.Z : Feet.Z);
    FCollisionQueryParams Query(SCENE_QUERY_STAT(LoadbearerAxeFloor),false,this);
    if(bStoneHit && IsValid(Resonator))Query.AddIgnoredActor(Resonator);
    FCollisionObjectQueryParams Objects;
    Objects.AddObjectTypesToQuery(ECC_WorldStatic);
    Objects.AddObjectTypesToQuery(ECC_WorldDynamic);
    FHitResult Ground;
    if(!World->LineTraceSingleByObjectType(Ground,Base+Up*55.,Base-Up*55.,Objects,Query) ||
        !Ground.bBlockingHit || Ground.bStartPenetrating || Ground.ImpactNormal.Z<.62 ||
        (Ground.GetActor() && Ground.GetActor()->IsA<APawn>())) return;
    const FVector Point=Ground.ImpactPoint;
    const FVector N=Ground.ImpactNormal.GetSafeNormal(UE_SMALL_NUMBER,Up);
    const double Gap=(Edge-Point)|N;
    if(Gap < -38. || Gap>(bTrail ? 76. : 38.)) return;
    if(!bThrown && World->LineTraceTestByObjectType(Feet+Up*96.,Point+N*24.,Objects,Query)) return;
    const FVector Axis=FVector::VectorPlaneProject(Travel,N).GetSafeNormal(UE_SMALL_NUMBER,GetActorForwardVector());
    const FVector Side=(N^Axis).GetSafeNormal();
    const bool bStoneCast=bStoneHit && !bTrail;
    const bool bPlant=bStoneCast && Motion.Pose==ELoadbearerPose::Resonance;
    const bool bLeap=(bThrown || bStoneCast || Motion.Pose==ELoadbearerPose::Leap || Motion.Pose==ELoadbearerPose::Sling) && !bTrail;
    const bool bHeavy=Motion.Pose==ELoadbearerPose::Reach || bLeap;
    // Pay only for the detail we can display. The landing shares the two
    // existing fixed-size layers, without stealing extra slots at range.
    const bool bCrown=bStoneCast || bThrown;
    const int32 Requested=bLeap ? (bFar ? 10 : (bCrown ? 40 : 36)) : (bTrail ? 4 : (bHeavy ? 21 : 18));
    const int32 Count=Budget ? Budget->AllocateDetail(Point,Requested,!bTrail) : Requested;
    if(Count<=0) return;
    const bool bRich=!bFar && Count>=Requested/2;
    State.Camera=Local;
    const double Born=World->GetTimeSeconds()-Late;
    const float Force=FMath::Sqrt(BodyScale)*(bTrail ? (1.f-.09f*Ordinal) : (bHeavy ? 1.f : .90f));
    FRandomStream R(uint32(Motion.Serial)*196613u+uint32(Ordinal)*433u+0x381au);

    // Only a planted impact gets the short, pooled spark crown. Pullback uses
    // the same bounded, surface-aware ember slots as the walking axe.
    if(!bTrail && bRich && AxeSparkBurst && Late<.10f)
    {
        if(auto* Burst=UNiagaraFunctionLibrary::SpawnSystemAtLocation(World,AxeSparkBurst,Point+N*5.,
            FRotationMatrix::MakeFromZ(N).Rotator(),FVector(bThrown ? 1.42f : (bPlant ? 1.12f : (bStoneCast ? .78f : (bLeap ? 1.03f : .62f*Force)))),true,true,ENCPoolMethod::AutoRelease))
            Burst->SetCastShadow(false);
    }
    if(auto* Impacts=World->GetSubsystem<UFPSImpactFXSubsystem>())
    {
        if(bTrail) Impacts->SpawnGrindingSparks(Point,N,Axis,125.f*Force);
        else
        {
            Impacts->SpawnGrindingSparks(Point,N,Side,120.f);
            Impacts->SpawnGrindingSparks(Point,N,-Side,120.f);
            if(!bFar) Impacts->SpawnGrindingSparks(Point,N,-Axis,110.f);
            // The grinding pool caps speed. Widen the fan instead of multiplying
            // already saturated velocities. Skip short-lived accents on late packets.
            if(bLeap && bRich && Late<.10f)
            {
                Impacts->SpawnGrindingSparks(Point,N,-Axis+Side,120.f);
                Impacts->SpawnGrindingSparks(Point,N,-Axis-Side,120.f);
                if(bThrown || bPlant)
                {
                    Impacts->SpawnGrindingSparks(Point,N,Axis+Side,120.f);
                    Impacts->SpawnGrindingSparks(Point,N,Axis-Side,120.f);
                }
            }
        }
    }

    const int32 DustLimit=bTrail ? 1 : (bFar ? 3 : (bCrown ? 12 : (bLeap ? 10 : 7)));
    const int32 StoneLimit=bLeap ? (bFar ? 7 : (bCrown ? MaxStones : 26)) : (bTrail ? (Ordinal<2 ? 3 : 2) : (bFar ? 5 : 14));
    const int32 DustCount=FMath::Min(DustLimit,FMath::Max(1,Count/3));
    const int32 StoneCount=FMath::Min(StoneLimit,Count-DustCount);
    if(StoneFragments && StoneCount>0)
    {
        BeginLayer(StoneFragments,State.Rocks,MaxStones,Point);
        State.Stones.Reserve(MaxStones);
        const double Extent=FMath::Max(1.,double(StoneFragments->GetStaticMesh()->GetBounds().BoxExtent.GetMax()));
        for(int32 I=0; I<StoneCount && State.Stones.Num()<MaxStones; ++I)
        {
            const double Angle=I*2.39996+R.FRandRange(-.35f,.35f);
            const FVector Radial=Axis*FMath::Cos(Angle)+Side*FMath::Sin(Angle);
            FStone& S=State.Stones.AddDefaulted_GetRef();
            S.Born=Born;
            S.Normal=N;
            if(bLeap)
            {
                // Alternate heavier fragments with faster chips even at low quality.
                const bool bChunk=I%3==0;
                S.Origin=Point+Radial*R.FRandRange(4.f,22.f);
                S.Drift=Radial*(bChunk ? R.FRandRange(138.f,282.f) : R.FRandRange(215.f,422.f))+Axis*48.;
                S.Launch=bChunk ? R.FRandRange(354.f,506.f) : R.FRandRange(263.f,555.f);
                S.Radius=bChunk ? R.FRandRange(8.5f,13.5f) : R.FRandRange(3.2f,6.6f);
                if(bThrown)
                {
                    S.Drift+=Axis*(bChunk ? 61. : 135.)+Radial*74.;
                    S.Launch*=bChunk ? 1.18f : 1.1f;
                    S.Radius*=bChunk ? 1.27f : 1.08f;
                }
                else if(bStoneCast)
                {
                    S.Drift+=Axis*(bChunk ? 36. : 97.);
                    S.Launch*=bChunk ? 1.04f : .91f;
                    S.Radius*=bChunk ? 1.23f : 1.06f;
                }
            }
            else
            {
                S.Origin=Point+Radial*R.FRandRange(3.f,bTrail ? 8.f : 17.f);
                S.Drift=bTrail ? Axis*R.FRandRange(100.f,240.f)+Side*R.FRandRange(-155.f,155.f) :
                    Radial*R.FRandRange(100.f,310.f)*Force;
                S.Launch=R.FRandRange(bTrail ? 100.f : 190.f,bTrail ? 255.f : 390.f)*Force;
                S.Radius=R.FRandRange(2.1f,(bTrail || I>=6) ? 4.2f : 8.5f)*Force;
            }
            S.Scale=FVector(R.FRandRange(.72f,1.1f),R.FRandRange(.55f,.88f),R.FRandRange(.52f,1.f))*(S.Radius/Extent);
            S.Rotation=FRotator(R.FRandRange(-180.f,180.f),R.FRandRange(-180.f,180.f),R.FRandRange(-180.f,180.f));
            S.Spin=FRotator(R.FRandRange(-730.f,730.f),R.FRandRange(-720.f,720.f),R.FRandRange(-600.f,600.f));
            S.Life=2.f*S.Launch/980.f+(bLeap ? .52f : .32f);
        }
    }
    if(MineralSmoke)
    {
        BeginLayer(MineralSmoke,State.Smoke,MaxPuffs,Point);
        State.Puffs.Reserve(MaxPuffs);
        const FVector Wind=Budget ? Budget->WindAt(Point) : FVector::ZeroVector;
        for(int32 I=0; I<DustCount && State.Puffs.Num()<MaxPuffs; ++I)
        {
            const double Angle=(I-1)*2.39996+R.FRandRange(-.42f,.42f);
            const FVector Outward=Axis*FMath::Cos(Angle)+Side*FMath::Sin(Angle);
            FPuff& P=State.Puffs.AddDefaulted_GetRef();
            if(bLeap)
            {
                // A high central plume comes first. A delayed, wider skirt hugs
                // the ground so the axe and the recovery silhouette remain legible.
                const bool bCore=I==0;
                const bool bLow=I>=3;
                P.Born=Born+(bCore ? -.052f : (bLow ? R.FRandRange(.035f,.115f) : 0.f));
                P.Normal=N;
                P.bLeapDust=true;
                P.Width=bCore ? 213.f : R.FRandRange(154.f,209.f);
                P.Height=P.Width*(bCore ? .78f : (bLow ? R.FRandRange(.42f,.62f) : .68f));
                P.Origin=Point+N*(P.Height*.14)+Outward*(bCore ? 0. : 15.);
                P.Travel=Outward*(bCore ? 16.f : (bLow ? R.FRandRange(90.f,157.f) : R.FRandRange(65.f,103.f)));
                P.Wind=Wind*.48;
                P.Opacity=bCore ? .57f : (bLow ? .39f : .45f);
                P.Seed=R.FRand();
                P.Life=bCore ? 1.14f : R.FRandRange(1.06f,1.46f);
                if(bThrown)
                {
                    // A short vertical column, then a low expanding dust front.
                    // Leave a gap around the embedded handle as the dust parts.
                    P.Width*=bLow ? 1.26f : 1.12f;
                    P.Height*=bLow ? .8f : 1.28f;
                    P.Travel=bCore ? Axis*30. : (Outward*(bLow ? 214. : 105.)+Axis*62.);
                    P.Opacity*=bCore ? 1.05f : .96f;
                    P.Life*=bLow ? 1.14f : 1.f;
                }
                else if(bStoneCast)
                {
                    // Twin lateral fans catch the downward blow, followed by a low
                    // forward roll. Leave the grip and the rising tip readable.
                    P.Width*=bLow ? 1.16f : 1.04f;
                    P.Height*=bCore ? 1.14f : .91f;
                    P.Opacity*=bCore ? 1.03f : .94f;
                    if(!bLow && !bCore) P.Travel=Side*(I==1 ? -124. : 124.)+Axis*24.;
                    if(bLow) P.Travel+=Axis*46.;
                }
                continue;
            }
            P.Born=Born-(I==0 ? .045f : R.FRandRange(-.055f,.035f));
            P.Normal=N;
            P.Width=(bTrail ? R.FRandRange(85.f,118.f) : R.FRandRange(116.f,171.f))*Force;
            P.Height=P.Width*R.FRandRange(.49f,.67f);
            P.Origin=Point+N*(P.Height*.14)+(bTrail || !I ? FVector::ZeroVector : Outward*16.);
            P.Travel=bTrail ? Axis*R.FRandRange(28.f,49.f)+Side*R.FRandRange(-19.f,19.f) :
                Outward*(I==0 ? 7.f : R.FRandRange(52.f,95.f))*Force;
            P.Wind=Wind*.48;
            P.Opacity=(bTrail ? .27f : (I==0 ? .43f : .32f))*Force;
            P.Seed=R.FRand();
            P.Life=bTrail ? R.FRandRange(.48f,.76f) : R.FRandRange(.84f,1.27f);
        }
    }
}

void ALoadbearerLord::UpdateGroundFX()
{
    FLoadbearerGroundFX& State=*GroundFX;
    if(State.Stones.IsEmpty() && State.Puffs.IsEmpty()) return;
    const double Now=GetWorld()->GetTimeSeconds();
    const auto* View=State.Camera.Get();
    if(StoneFragments && !State.Stones.IsEmpty())
    {
        const FVector Center=StoneFragments->GetStaticMesh()->GetBounds().Origin;
        const FVector Base=StoneFragments->GetComponentLocation();
        int32 Active=0;
        for(int32 I=State.Stones.Num()-1; I>=0; --I)
        {
            const auto& S=State.Stones[I];
            const float T=FMath::Max(0.f,float(Now-S.Born));
            if(T>=S.Life || !View)
            {
                State.Stones.RemoveAtSwap(I,1,EAllowShrinking::No);
                continue;
            }
            const float Airtime=2.f*S.Launch/980.f;
            const float Bounce=FMath::Clamp(T-Airtime,0.f,Airtime*.30f);
            const float Air=FMath::Min(T,Airtime);
            const float Z=Air*(S.Launch-490.f*Air)+Bounce*(.30f*S.Launch-490.f*Bounce);
            const float Shrink=FMath::SmoothStep(0.f,.20f,S.Life-T);
            const FQuat Rot=(S.Rotation+S.Spin*(Air+.48f*Bounce)).Quaternion();
            const FVector Scale=S.Scale*Shrink;
            const FVector At=S.Origin+S.Drift*(Air+.44f*Bounce)+S.Normal*(Z+.55f*S.Radius*Shrink);
            State.Rocks[Active++]=FTransform(Rot,At-Base-Rot.RotateVector(Center*Scale),Scale);
        }
        for(int32 I=Active; I<State.Rocks.Num(); ++I) State.Rocks[I].SetScale3D(FVector::ZeroVector);
        if(Active) StoneFragments->BatchUpdateInstancesTransforms(0,State.Rocks,false,true,true);
        else StoneFragments->SetVisibility(false);
    }
    if(MineralSmoke && !State.Puffs.IsEmpty())
    {
        const FVector Base=MineralSmoke->GetComponentLocation();
        int32 Active=0;
        for(int32 I=State.Puffs.Num()-1; I>=0; --I)
        {
            const auto& P=State.Puffs[I];
            const float Age=float(Now-P.Born);
            if(Age>=P.Life || !View)
            {
                State.Puffs.RemoveAtSwap(I,1,EAllowShrinking::No);
                continue;
            }
            if(Age<0.f) continue;
            const float T=Age/P.Life;
            const float Roll=1.f-FMath::Exp(-4.8f*T);
            const FVector At=P.Origin+P.Travel*Roll+P.Normal*(P.Height*(.16*Roll+.30*T))+P.Wind*(Age*T);
            const FVector ToEye=View->GetCameraLocation()-At;
            const FVector Look=ToEye.GetSafeNormal(UE_SMALL_NUMBER,FVector::ForwardVector);
            const FQuat Facing=FRotationMatrix::MakeFromZY(Look,FMath::Abs(Look.Z)>.98 ? FVector::RightVector : FVector::UpVector).ToQuat();
            const float Fade=FMath::SmoothStep(0.f,.065f,T)*(1.f-FMath::SmoothStep(.22f,.98f,T))*
                FMath::SmoothStep(28.f,108.f,float(ToEye.Size()));
            const float Scale=(.38f+.63f*Roll+.35f*T)*.01f;
            State.Smoke[Active]=FTransform(Facing,At-Base,FVector(P.Width*Scale,P.Height*Scale,1.));
            MineralSmoke->SetCustomDataValue(Active,0,P.Opacity*Fade,false);
            MineralSmoke->SetCustomDataValue(Active,1,P.Seed,false);
            // Stagger the jump's tiles past the dense initial cap. Avoid stamping
            // ten identical disc silhouettes into the same patch of floor.
            const float AtlasTime=P.bLeapDust ? .16f+.13f*P.Seed+.68f*T : .035f+.57f*T+.1f*T*T;
            MineralSmoke->SetCustomDataValue(Active,2,AtlasTime,false);
            ++Active;
        }
        for(int32 I=Active; I<State.Smoke.Num(); ++I) State.Smoke[I].SetScale3D(FVector::ZeroVector);
        if(Active || !State.Puffs.IsEmpty()) MineralSmoke->BatchUpdateInstancesTransforms(0,State.Smoke,false,true,true);
        else MineralSmoke->SetVisibility(false);
    }
}
