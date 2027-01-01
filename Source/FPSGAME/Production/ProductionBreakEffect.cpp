#include "ProductionBreakEffect.h"
#include "../Audio/ColdSteelSpatialAudio.h"
#include "ProductionHarvestAssets.h"
#include "Components/SceneComponent.h"
#include "Components/BoxComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInterface.h"
#include "Particles/ParticleSystem.h"
#include "Particles/ParticleSystemComponent.h"
#include "NiagaraSystem.h"
#include "NiagaraComponent.h"
#include "Sound/SoundBase.h"
#include "Camera/PlayerCameraManager.h"
#include "Math/RotationMatrix.h"

AProductionBreakEffect::AProductionBreakEffect()
{
    PrimaryActorTick.bCanEverTick=true;PrimaryActorTick.TickInterval=.033f;
    RootComponent=CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
}
void AProductionBreakEffect::Start(bool Wood,uint32 Seed,bool Landing)
{
    if (!Wood)
    {
        StartRockShatter(Seed, false);
        return;
    }
    SetLifeSpan(2.4f);
    if(auto* Template=Cast<UParticleSystem>(ProductionHarvestAssets::Destruction(true).ResolveObject()))
    {
        Dust=NewObject<UParticleSystemComponent>(this);AddInstanceComponent(Dust);Dust->SetupAttachment(RootComponent);
        Dust->bAutoActivate=false;Dust->SetTemplate(Template);Dust->SetRelativeScale3D(FVector(.7f));
        Dust->SetCastShadow(false);Dust->SetCullDistance(5000.f);Dust->RegisterComponent();Dust->ActivateSystem(true);
    }
    if(auto* System=Cast<UNiagaraSystem>(ProductionHarvestAssets::Leaves().ResolveObject()))
    {
        Leaves=NewObject<UNiagaraComponent>(this);AddInstanceComponent(Leaves);Leaves->SetupAttachment(RootComponent);
        Leaves->bAutoActivate=false;Leaves->SetAsset(System);Leaves->SetRelativeLocation(FVector(0,0,Landing?90:250));
        Leaves->SetRelativeScale3D(FVector(.35f));Leaves->SetCastShadow(false);Leaves->SetCullDistance(5000.f);
        Leaves->RegisterComponent();Leaves->Activate(true);
    }
}
void AProductionBreakEffect::StartRockShatter(uint32 Seed, bool bMinorChip, FVector ContactOffset, float RadiusCm)
{
    if (GetNetMode() == NM_DedicatedServer)
    {
        Destroy();
        return;
    }

    ShardLifeSeconds = bMinorChip ? .74f : 1.63f;
    ShardShrinkStartAge = bMinorChip ? .43f : .99f;
    SetLifeSpan(bMinorChip?.80f:2.20f);

    StartPowder(Seed,bMinorChip,ContactOffset,RadiusCm);

    // Single lightweight InstancedStaticMeshComponent driving analytic ballistic stone chunks:
    //    Reuses Magic Crystal Vein optimization — ZERO Chaos CCD rigid bodies, ZERO PointLight, ZERO Lumen DF/RT updates!
    auto* DebrisMesh = Cast<UStaticMesh>(ProductionHarvestAssets::Debris().ResolveObject());
    if (!DebrisMesh) return;

    float BaseFloorLocalZ = bMinorChip ? -60.f : 0.f;
    if (const UWorld* World = GetWorld(); World && bMinorChip)
    {
        FHitResult FloorHit;
        FCollisionQueryParams TraceParams(SCENE_QUERY_STAT(RockShardFloorProbe), false, this);
        const FVector Loc = GetActorLocation();
        if (World->LineTraceSingleByChannel(FloorHit, Loc + FVector(0.f, 0.f, 70.f), Loc - FVector(0.f, 0.f, 320.f), ECC_WorldStatic, TraceParams))
        {
            // A side hit can find the unbroken rock's top above the chisel.
            BaseFloorLocalZ = FMath::Min(-3.f,float(FloorHit.ImpactPoint.Z - Loc.Z));
        }
    }

    CrystalShards = NewObject<UInstancedStaticMeshComponent>(this, TEXT("RockShardISM"));
    CrystalShards->ComponentTags.Add(TEXT("StoneFragments"));
    AddInstanceComponent(CrystalShards);
    CrystalShards->SetupAttachment(RootComponent);
    CrystalShards->SetMobility(EComponentMobility::Movable);
    CrystalShards->SetStaticMesh(DebrisMesh);
    if (DebrisMesh->GetNumLODs() > 1)
    {
        CrystalShards->ForcedLodModel = 2;
    }
    CrystalShards->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    CrystalShards->SetCanEverAffectNavigation(false);
    CrystalShards->SetCastShadow(false);
    CrystalShards->bAffectDistanceFieldLighting = false;
    CrystalShards->bAffectDynamicIndirectLighting = false;
    CrystalShards->SetVisibleInRayTracing(false);
    CrystalShards->bReceivesDecals = false;
    CrystalShards->SetCullDistance(4500.f);
    CrystalShards->RegisterComponent();

    const auto Bounds = DebrisMesh->GetBounds();
    const float MaxExtent = FMath::Max(1.f, float(Bounds.BoxExtent.GetMax()));
    const int32 Count = bMinorChip ? 3 : 12;
    const float Spread = FMath::Clamp(RadiusCm,40.f,175.f);
    ShardMotions.Reserve(Count);
    FRandomStream Random(Seed ^ 0x524F434Bu);
    for (int32 N = 0; N < Count; ++N)
    {
        const bool bGravel = bMinorChip || N>=6;
        const float TargetSizeCm = bGravel ? Random.FRandRange(2.4f,5.2f) :
            FMath::Clamp(Spread*.165f,7.f,19.f)*Random.FRandRange(.53f,1.08f);
        const float Scale = TargetSizeCm / MaxExtent;
        const float A = Random.FRandRange(-.30f,.30f)+N*2.39996323f;
        const FVector Out(FMath::Cos(A),FMath::Sin(A),0.);
        FCrystalShardMotion Motion;
        Motion.Shape=FVector(Random.FRandRange(.72f,1.22f),Random.FRandRange(.62f,.98f),Random.FRandRange(.58f,1.04f));
        Motion.LocalPos=bMinorChip ? Out*4.+FVector(0,0,3.) :
            Out*Random.FRandRange(.10f,.43f)*Spread+FVector(0,0,Random.FRandRange(.14f,.68f)*Spread);
        if(!bMinorChip && N>=9)Motion.LocalPos=ContactOffset.GetClampedToMaxSize(Spread*2.2f)+Out*4.;
        Motion.Rotation = FRotator(
            Random.FRandRange(-180.f, 180.f),
            Random.FRandRange(-180.f, 180.f),
            Random.FRandRange(-180.f, 180.f));
        Motion.Velocity=Out*Random.FRandRange(bGravel?105.f:55.f,bGravel?215.f:152.f);
        Motion.Velocity.Z=Random.FRandRange(bGravel?112.f:90.f,bGravel?270.f:216.f);
        Motion.SpinDegPerSec = FRotator(
            Random.FRandRange(-300.f, 300.f),
            Random.FRandRange(-300.f, 300.f),
            Random.FRandRange(-300.f, 300.f));
        Motion.BaseScale = Scale;
        Motion.FloorLocalZ = BaseFloorLocalZ + TargetSizeCm * 0.59f;

        const FVector ShardScale=Motion.Shape*Motion.BaseScale;
        const FVector Pivot=Motion.Rotation.RotateVector(Bounds.Origin*ShardScale);
        CrystalShards->AddInstance(FTransform(Motion.Rotation,Motion.LocalPos-Pivot,ShardScale),false);
        ShardMotions.Add(Motion);
    }
}
void AProductionBreakEffect::StartCrystalShatter(uint32 Seed, bool bMinorChip)
{
    if (GetNetMode() == NM_DedicatedServer)
    {
        Destroy();
        return;
    }

    ShardLifeSeconds = bMinorChip ? 1.15f : 1.95f;
    ShardShrinkStartAge = bMinorChip ? 0.72f : 1.30f;
    SetLifeSpan(ShardLifeSeconds);

    // 1) Crisp 3D blue crystal audio cue (strictly ResolveObject — never synchronous TryLoad on hit frame)
    const FSoftObjectPath SfxPath = bMinorChip
        ? ProductionHarvestAssets::CrystalImpactSound()
        : ProductionHarvestAssets::CrystalShatterSound();
    if (auto* Sound = Cast<USoundBase>(SfxPath.ResolveObject()))
    {
        ColdSteelSpatialAudio::PlayAtLocation(this, Sound, GetActorLocation(), EColdSteelAudioTier::BowAndMelee, bMinorChip ? 0.65f : 0.92f, bMinorChip ? 1.12f : 1.0f);
    }

    // 2) Cold crystalline shatter mist Niagara burst (preloaded per zone & stone LoadSet)
    if (auto* MistSys = Cast<UNiagaraSystem>(ProductionHarvestAssets::CrystalShatterMist().ResolveObject()))
    {
        Leaves = NewObject<UNiagaraComponent>(this);
        AddInstanceComponent(Leaves);
        Leaves->SetupAttachment(RootComponent);
        Leaves->bAutoActivate = false;
        Leaves->SetAsset(MistSys);
        Leaves->SetRelativeLocation(FVector(0.f, 0.f, bMinorChip ? 8.f : 28.f));
        Leaves->SetRelativeScale3D(FVector(bMinorChip ? 0.45f : 1.15f));
        Leaves->SetCastShadow(false);
        Leaves->SetCullDistance(5000.f);
        Leaves->RegisterComponent();
        Leaves->Activate(true);
    }

    // 3) Single LOD-clamped InstancedStaticMeshComponent driving analytic ballistic shards:
    //    ZERO Chaos CCD rigid bodies, ZERO PointLight, ZERO Lumen DistanceField/RayTracing updates!
    auto* DebrisMesh = Cast<UStaticMesh>(ProductionHarvestAssets::CrystalDebrisMesh().ResolveObject());
    if (!DebrisMesh) return;
    auto* DebrisMat = Cast<UMaterialInterface>(ProductionHarvestAssets::CrystalDebrisMaterial().ResolveObject());

    float BaseFloorLocalZ = -60.f;
    if (const UWorld* World = GetWorld())
    {
        FHitResult FloorHit;
        FCollisionQueryParams TraceParams(SCENE_QUERY_STAT(CrystalShardFloorProbe), false, this);
        const FVector Loc = GetActorLocation();
        if (World->LineTraceSingleByChannel(FloorHit, Loc + FVector(0.f, 0.f, 70.f), Loc - FVector(0.f, 0.f, 320.f), ECC_WorldStatic, TraceParams))
        {
            BaseFloorLocalZ = float(FloorHit.ImpactPoint.Z - Loc.Z);
        }
    }

    CrystalShards = NewObject<UInstancedStaticMeshComponent>(this, TEXT("CrystalShardISM"));
    AddInstanceComponent(CrystalShards);
    CrystalShards->SetupAttachment(RootComponent);
    CrystalShards->SetMobility(EComponentMobility::Movable);
    CrystalShards->SetStaticMesh(DebrisMesh);
    // Clamp tiny flying debris shards to LOD1 (ForcedLodModel=2) so each burst stays lightweight (~300-500 tris/inst).
    CrystalShards->ForcedLodModel = 2;
    if (DebrisMat)
    {
        for (int32 Slot = 0; Slot < DebrisMesh->GetStaticMaterials().Num(); ++Slot)
        {
            CrystalShards->SetMaterial(Slot, DebrisMat);
        }
    }
    CrystalShards->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    CrystalShards->SetCanEverAffectNavigation(false);
    CrystalShards->SetCastShadow(false);
    CrystalShards->bAffectDistanceFieldLighting = false;
    CrystalShards->bAffectDynamicIndirectLighting = false;
    CrystalShards->SetVisibleInRayTracing(false);
    CrystalShards->bReceivesDecals = false;
    CrystalShards->SetCullDistance(4500.f);
    CrystalShards->RegisterComponent();

    const auto Bounds = DebrisMesh->GetBounds();
    const float MaxExtent = FMath::Max(1.f, float(Bounds.BoxExtent.GetMax()));
    const int32 Count = bMinorChip ? 3 : 6;
    const float Spread = bMinorChip ? 12.f : 34.f;
    ShardMotions.Reserve(Count);
    FRandomStream Random(Seed ^ 0x43525953u);
    for (int32 N = 0; N < Count; ++N)
    {
        const float TargetSizeCm = bMinorChip ? Random.FRandRange(5.5f, 10.f) : Random.FRandRange(10.f, 19.f);
        const float Scale = TargetSizeCm / MaxExtent;

        FCrystalShardMotion Motion;
        Motion.LocalPos = FVector(
            Random.FRandRange(-Spread, Spread),
            Random.FRandRange(-Spread, Spread),
            (bMinorChip ? 8.f : 20.f) + N * (bMinorChip ? 4.f : 7.f));
        Motion.Rotation = FRotator(
            Random.FRandRange(-180.f, 180.f),
            Random.FRandRange(-180.f, 180.f),
            Random.FRandRange(-180.f, 180.f));
        FVector Dir = Random.VRand();
        Dir.Z = FMath::Abs(Dir.Z) + (bMinorChip ? 0.65f : 0.90f);
        Motion.Velocity = Dir.GetSafeNormal() * Random.FRandRange(bMinorChip ? 140.f : 210.f, bMinorChip ? 240.f : 360.f);
        Motion.SpinDegPerSec = FRotator(
            Random.FRandRange(-320.f, 320.f),
            Random.FRandRange(-320.f, 320.f),
            Random.FRandRange(-320.f, 320.f));
        Motion.BaseScale = Scale;
        Motion.FloorLocalZ = BaseFloorLocalZ + TargetSizeCm * 0.45f;

        CrystalShards->AddInstance(FTransform(Motion.Rotation, Motion.LocalPos, FVector(Motion.BaseScale)), false);
        ShardMotions.Add(Motion);
    }
}
void AProductionBreakEffect::StartPowder(uint32 Seed,bool bChip,FVector Offset,float RadiusCm)
{
    auto* Plane=Cast<UStaticMesh>(FSoftObjectPath(TEXT("/Engine/BasicShapes/Plane.Plane")).ResolveObject());
    auto* Mat=Cast<UMaterialInterface>(ProductionHarvestAssets::RockPowder().ResolveObject());
    if(!Plane||!Mat)return;
    const auto* Camera=UGameplayStatics::GetPlayerCameraManager(this,0);
    const FVector Origin=GetActorLocation();
    const FVector Eye=Camera?Camera->GetCameraLocation():Origin+FVector(-450,0,145);
    const double Distance=FVector::DistSquared(Origin,Eye);
    if(Distance>FMath::Square(bChip?1800.:4500.))return;
    const bool bFar=Distance>FMath::Square(2000.);
    Powder=NewObject<UInstancedStaticMeshComponent>(this,TEXT("StonePowderISM"));
    AddInstanceComponent(Powder);
    Powder->SetupAttachment(RootComponent);
    Powder->SetMobility(EComponentMobility::Movable);
    Powder->SetStaticMesh(Plane);
    Powder->SetMaterial(0,Mat);
    Powder->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    Powder->SetGenerateOverlapEvents(false);
    Powder->SetCanEverAffectNavigation(false);
    Powder->SetCastShadow(false);
    Powder->SetVisibleInRayTracing(false);
    Powder->bAffectDistanceFieldLighting=false;
    Powder->bAffectDynamicIndirectLighting=false;
    Powder->bReceivesDecals=false;
    Powder->SetCullDistance(4500.f);
    Powder->NumCustomDataFloats=3;
    Powder->RegisterComponent();

    FRandomStream R(Seed^0x6aa13d51u);
    const float Radius=FMath::Clamp(RadiusCm,40.f,175.f);
    const float Width=FMath::Clamp(66.f+Radius*1.04f,105.f,225.f);
    auto Puff=[&](FVector At,FVector Velocity,float Delay,float Life,float W,float H,float Opacity)
    {
        Puffs.Add(FPowderPuff{At,Velocity,Delay,Life,W,H,Opacity,R.FRand()});
        Powder->AddInstance(FTransform::Identity);
    };
    if(bChip)
    {
        Puff(FVector(0,0,4),FVector(5,-3,14),-.018f,.44f,50.f,40.f,.33f);
    }
    else
    {
        // A brief curl at contact, followed by a low, irregular apron of mineral dust.
        Puff(Offset.GetClampedToMaxSize(Radius*2.2f),FVector(7,0,23),-.052f,.79f,Width*.97f,Width*.80f,.38f);
        const int32 Count=bFar?3:6;
        const float Phase=R.FRandRange(-PI,PI);
        for(int32 I=0;I<Count;++I)
        {
            const float Angle=Phase+(2.f*PI*I)/Count+R.FRandRange(-.27f,.27f);
            const FVector Radial(FMath::Cos(Angle),FMath::Sin(Angle),0.);
            const float Span=Width*R.FRandRange(.83f,1.18f);
            const FVector At=Radial*Radius*R.FRandRange(.13f,.39f)+FVector(0,0,Span*.10f);
            const FVector Travel=Radial*Radius*R.FRandRange(.42f,.96f)+FVector(0,0,R.FRandRange(12.f,29.f));
            Puff(At,Travel,R.FRandRange(-.08f,.06f),R.FRandRange(1.15f,1.62f),
                Span,Span*R.FRandRange(.46f,.70f),R.FRandRange(.25f,.35f));
        }
        // Light suspended fines outlive the fast ground roll, then fade before the loot is obscured.
        if(!bFar)
        {
            Puff(FVector(0,0,Width*.22f),FVector(22,-10,Width*.39f),-.10f,1.88f,Width*1.19f,Width*.91f,.25f);
            Puff(FVector(8,4,Width*.15f),FVector(-17,10,Width*.27f),.11f,2.04f,Width*1.41f,Width*.75f,.19f);
        }
    }
    UpdatePowder(Eye);
}

void AProductionBreakEffect::UpdatePowder(FVector Eye)
{
    if(!Powder)return;
    const FVector Origin=GetActorLocation();
    for(int32 I=0;I<Puffs.Num();++I)
    {
        const FPowderPuff& P=Puffs[I];
        const float T=FMath::Clamp((Age-P.Delay)/P.Life,0.f,1.f);
        const float Roll=1.f-FMath::Exp(-4.8f*T);
        FVector Position=P.Start+P.Travel*Roll;
        Position.Z=P.Start.Z+P.Travel.Z*(.4f*Roll+.6f*T);
        Position+=FVector(14.,-5.,0.)*T*T*P.Life;
        const FVector View=(Eye-Origin-Position).GetSafeNormal(UE_SMALL_NUMBER,FVector::ForwardVector);
        const FVector Vertical=FMath::Abs(View.Z)>.985?FVector::RightVector:FVector::UpVector;
        const FQuat Facing=FRotationMatrix::MakeFromZY(View,Vertical).ToQuat();
        const float Size=.36f+.65f*Roll+.36f*T;
        const float Fade=FMath::SmoothStep(0.f,.055f,T)*(1.f-FMath::SmoothStep(.21f,.97f,T));
        const float Near=FMath::SmoothStep(20.f,90.f,float(FVector::Distance(Eye,Origin+Position)));
        const FTransform Pose(Facing,Position,FVector(P.Width*Size*.01f,P.Height*Size*.01f,1.));
        Powder->SetCustomDataValue(I,0,P.Opacity*Fade*Near,false);
        Powder->SetCustomDataValue(I,1,P.Seed,false);
        Powder->SetCustomDataValue(I,2,.035f+.57f*T+.10f*T*T,false);
        Powder->UpdateInstanceTransform(I,Pose,false,I+1==Puffs.Num(),true);
    }
}

#if WITH_EDITOR
void AProductionBreakEffect::StepStoneCapture(int32 Seed,bool bChip,FVector Offset,float Radius,FVector Eye,float Seconds)
{
    if(!IsRunningCommandlet() || !GetWorld() || GetWorld()->WorldType!=EWorldType::Editor)return;
    if(!Powder&&!CrystalShards)StartRockShatter(uint32(Seed),bChip,Offset,Radius);
    while(Seconds-Age>.0001f)AdvanceBreak(FMath::Min(Seconds-Age,1.f/30.f),Eye);
    UpdatePowder(Eye);
}
#endif

void AProductionBreakEffect::Tick(float Delta)
{
    Super::Tick(Delta);
    const auto* Camera=Powder?UGameplayStatics::GetPlayerCameraManager(this,0):nullptr;
    AdvanceBreak(Delta,Camera?Camera->GetCameraLocation():GetActorLocation()+FVector(-450,0,145));
}

void AProductionBreakEffect::AdvanceBreak(float Delta,FVector Eye)
{
    Age+=Delta;
    UpdatePowder(Eye);
    if (CrystalShards && !ShardMotions.IsEmpty())
    {
        const float ShrinkSpan = FMath::Max(0.1f, ShardLifeSeconds - ShardShrinkStartAge);
        const float Shrink = (Age > ShardShrinkStartAge)
            ? FMath::Clamp((ShardLifeSeconds - Age) / ShrinkSpan, 0.01f, 1.f)
            : 1.f;
        const int32 LastIdx = ShardMotions.Num() - 1;
        const bool bStone=CrystalShards->ComponentHasTag(TEXT("StoneFragments"));
        const FBoxSphereBounds FragmentBounds=CrystalShards->GetStaticMesh()->GetBounds();
        for (int32 I = 0; I <= LastIdx; ++I)
        {
            FCrystalShardMotion& M = ShardMotions[I];
            if (!M.bSettled)
            {
                M.Velocity.Z -= 980.f * Delta;
                M.LocalPos += M.Velocity * Delta;
                M.Rotation += M.SpinDegPerSec * Delta;
                if (M.LocalPos.Z <= M.FloorLocalZ)
                {
                    M.LocalPos.Z = M.FloorLocalZ;
                    if (FMath::Abs(M.Velocity.Z) < 65.f)
                    {
                        M.Velocity = FVector::ZeroVector;
                        M.SpinDegPerSec = FRotator::ZeroRotator;
                        M.bSettled = true;
                    }
                    else
                    {
                        M.Velocity.Z = FMath::Abs(M.Velocity.Z) * 0.34f;
                        M.Velocity.X *= 0.58f;
                        M.Velocity.Y *= 0.58f;
                        M.SpinDegPerSec *= 0.55f;
                    }
                }
            }
            const FVector Scale=M.Shape*(M.BaseScale*Shrink);
            FVector Location=M.LocalPos;
            if(bStone)
            {
                // Keep the bounds centre on the ballistic path even for an off-centre mesh.
                // Settled fragments collapse towards the ground, not a fixed point in midair.
                if(M.bSettled)
                    Location.Z-=(1.f-Shrink)*M.BaseScale*FragmentBounds.BoxExtent.GetMax()*.59f;
                Location-=M.Rotation.RotateVector(FragmentBounds.Origin*Scale);
            }
            CrystalShards->UpdateInstanceTransform(
                I,
                FTransform(M.Rotation,Location,Scale),
                false,
                I == LastIdx,
                true);
        }
    }
    if(Age>.45f&&Leaves&&Leaves->IsActive())Leaves->Deactivate();
    if(Age>.7f&&Dust&&Dust->IsActive())Dust->DeactivateSystem();
    if(Age>1.45f&&!Stopped)
    {
        Stopped=true;
        for(auto& Body:Bodies){if(Body){Body->SetSimulatePhysics(false);Body->SetCollisionEnabled(ECollisionEnabled::NoCollision);}}
    }
    if(Age>1.7f)for(auto& Body:Bodies)if(Body)Body->SetWorldScale3D(FVector(FMath::Clamp((2.4f-Age)/.7f,.01f,1.f)));
}
