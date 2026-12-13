#include "ProductionBreakEffect.h"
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

AProductionBreakEffect::AProductionBreakEffect()
{
    PrimaryActorTick.bCanEverTick=true;PrimaryActorTick.TickInterval=.033f;
    RootComponent=CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
}
void AProductionBreakEffect::Start(bool Wood,uint32 Seed,bool Landing)
{
    SetLifeSpan(2.4f);
    if(auto* Template=Cast<UParticleSystem>(ProductionHarvestAssets::Destruction(Wood).ResolveObject()))
    {
        Dust=NewObject<UParticleSystemComponent>(this);AddInstanceComponent(Dust);Dust->SetupAttachment(RootComponent);
        Dust->bAutoActivate=false;Dust->SetTemplate(Template);Dust->SetRelativeScale3D(FVector(Wood?.7f:1.f));
        Dust->SetCastShadow(false);Dust->SetCullDistance(5000.f);Dust->RegisterComponent();Dust->ActivateSystem(true);
    }
    if(Wood)
    {
        if(auto* System=Cast<UNiagaraSystem>(ProductionHarvestAssets::Leaves().ResolveObject()))
        {
            Leaves=NewObject<UNiagaraComponent>(this);AddInstanceComponent(Leaves);Leaves->SetupAttachment(RootComponent);
            Leaves->bAutoActivate=false;Leaves->SetAsset(System);Leaves->SetRelativeLocation(FVector(0,0,Landing?90:250));
            Leaves->SetRelativeScale3D(FVector(.35f));Leaves->SetCastShadow(false);Leaves->SetCullDistance(5000.f);
            Leaves->RegisterComponent();Leaves->Activate(true);
        }
        return;
    }
    auto* Mesh=Cast<UStaticMesh>(ProductionHarvestAssets::Debris().ResolveObject());if(!Mesh)return;
    const auto Bounds=Mesh->GetBounds();FRandomStream Random(Seed);
    for(int32 N=0;N<6;++N)
    {
        const float Scale=Random.FRandRange(9,18)/FMath::Max(1.f,float(Bounds.BoxExtent.GetMax()));
        auto* Body=NewObject<UBoxComponent>(this);AddInstanceComponent(Body);Body->SetupAttachment(RootComponent);
        Body->SetRelativeLocation(FVector(Random.FRandRange(-18,18),Random.FRandRange(-18,18),25+N*7));
        Body->SetBoxExtent((Bounds.BoxExtent*Scale).ComponentMax(FVector(3)));
        Body->SetCollisionEnabled(ECollisionEnabled::PhysicsOnly);Body->SetCollisionObjectType(ECC_PhysicsBody);
        Body->SetCollisionResponseToAllChannels(ECR_Ignore);Body->SetCollisionResponseToChannel(ECC_WorldStatic,ECR_Block);
        Body->SetCanEverAffectNavigation(false);Body->SetLinearDamping(.8f);Body->SetAngularDamping(2.f);Body->SetUseCCD(true);
        Body->RegisterComponent();Bodies.Add(Body);
        auto* Piece=NewObject<UStaticMeshComponent>(this);AddInstanceComponent(Piece);Piece->SetupAttachment(Body);
        Piece->SetStaticMesh(Mesh);Piece->SetRelativeScale3D(FVector(Scale));Piece->SetRelativeLocation(-Bounds.Origin*Scale);
        Piece->SetCollisionEnabled(ECollisionEnabled::NoCollision);Piece->SetCastShadow(false);
        Piece->bAffectDistanceFieldLighting=false;Piece->bAffectDynamicIndirectLighting=false;Piece->SetVisibleInRayTracing(false);
        Piece->SetCullDistance(4000.f);Piece->RegisterComponent();
        Body->SetSimulatePhysics(true);Body->SetMassOverrideInKg(NAME_None,.2f);
        FVector Velocity=Random.VRand();Velocity.Z=FMath::Abs(Velocity.Z)+.8f;
        Body->SetPhysicsLinearVelocity(Velocity*Random.FRandRange(150,230));Body->SetPhysicsAngularVelocityInDegrees(Random.VRand()*220);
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
        UGameplayStatics::PlaySoundAtLocation(this, Sound, GetActorLocation(), bMinorChip ? 0.65f : 0.92f, bMinorChip ? 1.12f : 1.0f);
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
void AProductionBreakEffect::Tick(float Delta)
{
    Super::Tick(Delta);Age+=Delta;
    if (CrystalShards && !ShardMotions.IsEmpty())
    {
        const float ShrinkSpan = FMath::Max(0.1f, ShardLifeSeconds - ShardShrinkStartAge);
        const float Shrink = (Age > ShardShrinkStartAge)
            ? FMath::Clamp((ShardLifeSeconds - Age) / ShrinkSpan, 0.01f, 1.f)
            : 1.f;
        const int32 LastIdx = ShardMotions.Num() - 1;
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
            CrystalShards->UpdateInstanceTransform(
                I,
                FTransform(M.Rotation, M.LocalPos, FVector(M.BaseScale * Shrink)),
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
