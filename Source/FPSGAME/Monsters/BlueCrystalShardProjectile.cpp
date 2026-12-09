#include "BlueCrystalShardProjectile.h"
#include "BellowSacCameraShake.h"
#include "DemolisherBombProjectile.h"
#include "MonsterTargeting.h"
#include "../Combat/RangedAttackQuery.h"
#include "../Skills/FPSIceWall.h"
#include "../WorldGeneration/FluidPresentationSubsystem.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/DynamicMeshComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/SceneComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/Controller.h"
#include "GameFramework/GameStateBase.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "Net/UnrealNetwork.h"
#include "NiagaraComponent.h"
#include "NiagaraFunctionLibrary.h"
#include "NiagaraSystem.h"
#include "Particles/ParticleSystem.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"

namespace
{
constexpr TCHAR CrystalShardMeshPath[]      = TEXT("/Game/Monsters/MineZombies/BlueCrystalOreSpider/Props/SM_BlueCrystalSpider_Shard.SM_BlueCrystalSpider_Shard");
constexpr TCHAR CrystalDebrisMeshPath[]     = TEXT("/Game/Monsters/MineZombies/BlueCrystalOreSpider/Props/SM_BlueCrystalSpider_Debris.SM_BlueCrystalSpider_Debris");
constexpr TCHAR CrystalMaterialPath[]       = TEXT("/Game/Monsters/MineZombies/BlueCrystalOreSpider/Materials/M_BlueCrystalSpider_Crystal.M_BlueCrystalSpider_Crystal");
constexpr TCHAR ShockwaveMaterialPath[]     = TEXT("/Game/Monsters/MineZombies/BlueCrystalOreSpider/Materials/M_BlueCrystalSpider_Shockwave.M_BlueCrystalSpider_Shockwave");
constexpr TCHAR CrystalImpactSoundPath[]    = TEXT("/Game/Monsters/MineZombies/BlueCrystalOreSpider/Audio/S_OreSpider_CrystalImpact.S_OreSpider_CrystalImpact");
constexpr TCHAR HeavySlamImpactSoundPath[]  = TEXT("/Game/Monsters/SupportBeamBrute/Audio/S_SupportBeam_FistSlam.S_SupportBeam_FistSlam");
constexpr TCHAR CrystalBurstShatterPath[]   = TEXT("/Game/Skills/IceSpike/S_IceImpact.S_IceImpact");
constexpr TCHAR ShatterParticlePath[]       = TEXT("/Game/Skills/IceSpike/P_IceSpikeImpact.P_IceSpikeImpact");
constexpr TCHAR ShatterSplinterMeshPath[]   = TEXT("/Game/Skills/IceSpike/SM_IceShard.SM_IceShard");
constexpr TCHAR GroundFrostBurstNiagara[]   = TEXT("/Game/Skills/IceWall/SlamV3/NS_IceWallLanding.NS_IceWallLanding");
constexpr TCHAR SharedSlamDustMatPath[]     = TEXT("/Game/Monsters/SupportBeamBrute/VFX/M_SupportBeam_SlamDust.M_SupportBeam_SlamDust");
} // namespace

// ============================================================================
// ABlueCrystalImpactVFX — Client-only Sapphire Crystal Shockwave & Shards
// ============================================================================
ABlueCrystalImpactVFX::ABlueCrystalImpactVFX()
{
    PrimaryActorTick.bCanEverTick = true;
    bReplicates = false;
    SetActorEnableCollision(false);

    Root = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
    SetRootComponent(Root);

    ShockwaveRing = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("ShockwaveRing"));
    ShockwaveRing->SetupAttachment(Root);
    ShockwaveRing->SetMobility(EComponentMobility::Movable);
    ShockwaveRing->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    ShockwaveRing->SetGenerateOverlapEvents(false);
    ShockwaveRing->SetCastShadow(false);
    ShockwaveRing->bReceivesDecals = false;
    ShockwaveRing->SetVisibleInRayTracing(false);
    ShockwaveRing->bAffectDistanceFieldLighting = false;
    ShockwaveRing->SetCanEverAffectNavigation(false);
    ShockwaveRing->SetCullDistance(5000.f);
    ShockwaveRing->SetVisibility(false);

    CrystalShards = CreateDefaultSubobject<UInstancedStaticMeshComponent>(TEXT("CrystalShards"));
    CrystalShards->SetupAttachment(Root);
    CrystalShards->SetMobility(EComponentMobility::Movable);
    CrystalShards->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    CrystalShards->SetGenerateOverlapEvents(false);
    CrystalShards->SetCastShadow(false);
    CrystalShards->bReceivesDecals = false;
    CrystalShards->SetVisibleInRayTracing(false);
    CrystalShards->bAffectDistanceFieldLighting = false;
    CrystalShards->SetCanEverAffectNavigation(false);
    CrystalShards->SetCullDistance(4500.f);

    ShatterSplinters = CreateDefaultSubobject<UInstancedStaticMeshComponent>(TEXT("ShatterSplinters"));
    ShatterSplinters->SetupAttachment(Root);
    ShatterSplinters->SetMobility(EComponentMobility::Movable);
    ShatterSplinters->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    ShatterSplinters->SetGenerateOverlapEvents(false);
    ShatterSplinters->SetCastShadow(false);
    ShatterSplinters->bReceivesDecals = false;
    ShatterSplinters->SetVisibleInRayTracing(false);
    ShatterSplinters->bAffectDistanceFieldLighting = false;
    ShatterSplinters->SetCanEverAffectNavigation(false);
    ShatterSplinters->SetCullDistance(4800.f);
    ShatterSplinters->SetCullDistances(0, 4800);

    DustPuffs = CreateDefaultSubobject<UInstancedStaticMeshComponent>(TEXT("DustPuffs"));
    DustPuffs->SetupAttachment(Root);
    DustPuffs->SetMobility(EComponentMobility::Movable);
    DustPuffs->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    DustPuffs->SetGenerateOverlapEvents(false);
    DustPuffs->SetCastShadow(false);
    DustPuffs->bReceivesDecals = false;
    DustPuffs->SetVisibleInRayTracing(false);
    DustPuffs->bAffectDistanceFieldLighting = false;
    DustPuffs->SetCanEverAffectNavigation(false);
    DustPuffs->SetCullDistance(4500.f);
    DustPuffs->NumCustomDataFloats = 1;
    DustPuffs->SetVisibility(false);

    FlashLight = CreateDefaultSubobject<UPointLightComponent>(TEXT("FlashLight"));
    FlashLight->SetupAttachment(Root);
    FlashLight->SetLightColor(FLinearColor(0.26f, 0.78f, 1.f));
    FlashLight->SetCastShadows(false);
    FlashLight->SetIntensity(0.f);
    FlashLight->SetVisibility(false);
}

void ABlueCrystalImpactVFX::LaunchCrystalImpact(
    const FVector& Origin,
    const FVector& SurfaceNormal,
    float RadiusCM,
    int32 ShardCount,
    bool bHeavySlam,
    float ShakeScale)
{
    if (GetNetMode() == NM_DedicatedServer || !GetWorld())
    {
        Destroy();
        return;
    }

    const FVector Normal = SurfaceNormal.GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);
    BlastRadiusCM = FMath::Clamp(RadiusCM, 110.f, 520.f);
    Duration = bHeavySlam ? 1.95f : 1.50f;
    WaveDuration = bHeavySlam ? 0.50f : 0.40f;
    Elapsed = 0.f;
    bLaunched = true;

    SetActorLocationAndRotation(Origin, FRotator::ZeroRotator);

    // 1) Expanding jagged sapphire ground shockwave ring
    if (ShockwaveRing)
    {
        UStaticMesh* PlaneMesh = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Plane.Plane"));
        UMaterialInterface* WaveMat = LoadObject<UMaterialInterface>(nullptr, ShockwaveMaterialPath);
        if (PlaneMesh && WaveMat)
        {
            ShockwaveRing->SetStaticMesh(PlaneMesh);
            ShockwaveRing->SetMaterial(0, WaveMat);
            const FRotator RingRot = FRotationMatrix::MakeFromZ(Normal).Rotator();
            ShockwaveRing->SetWorldLocationAndRotation(Origin + Normal * 5.f, RingRot);
            ShockwaveRing->SetWorldScale3D(FVector(0.35f, 0.35f, 1.f));
            ShockwaveRing->SetVisibility(true);
            WaveMID = ShockwaveRing->CreateDynamicMaterialInstance(0);
            if (WaveMID)
            {
                WaveMID->SetScalarParameterValue(TEXT("Progress"), 0.f);
                WaveMID->SetScalarParameterValue(TEXT("Opacity"), 0.95f);
            }
        }
    }

    // 2) Floor probe for realistic shard bounce (ECC_WorldStatic only, never pawns)
    FloorLocalZ = 3.0f;
    {
        FHitResult FloorHit;
        FCollisionQueryParams QParams(SCENE_QUERY_STAT(BlueCrystalDebrisFloor), false, this);
        FCollisionObjectQueryParams StaticObj(ECollisionChannel::ECC_WorldStatic);
        if (GetWorld()->LineTraceSingleByObjectType(FloorHit, Origin + FVector(0.f, 0.f, 35.f), Origin - FVector(0.f, 0.f, 240.f), StaticObj, QParams)
            && FloorHit.bBlockingHit && FloorHit.ImpactNormal.Z >= 0.55f)
        {
            FloorLocalZ = (FloorHit.ImpactPoint.Z - Origin.Z) + 3.0f;
        }
    }

    // 3) Tumbling 3D blue crystal debris shards (SM_BlueCrystalSpider_Debris)
    if (CrystalShards)
    {
        if (UStaticMesh* DebrisMesh = LoadObject<UStaticMesh>(nullptr, CrystalDebrisMeshPath))
            CrystalShards->SetStaticMesh(DebrisMesh);
        if (UMaterialInterface* CryMat = LoadObject<UMaterialInterface>(nullptr, CrystalMaterialPath))
            CrystalShards->SetMaterial(0, CryMat);

        Shards.Reset();
        CrystalShards->ClearInstances();
        const int32 N = FMath::Clamp(ShardCount, 8, 32);
        Shards.Reserve(N);
        const float SpeedMul = bHeavySlam ? 1.25f : 0.92f;
        for (int32 I = 0; I < N; ++I)
        {
            FShardState S;
            const float Ang = (2.f * PI * I / float(N)) + FMath::FRandRange(-0.22f, 0.22f);
            const FVector Radial(FMath::Cos(Ang), FMath::Sin(Ang), 0.f);
            S.Pos = Radial * FMath::FRandRange(6.f, bHeavySlam ? 42.f : 18.f) + FVector(0.f, 0.f, FMath::FRandRange(6.f, 26.f));
            const float OutSpd = FMath::FRandRange(180.f, 460.f) * SpeedMul;
            const float UpSpd = FMath::FRandRange(220.f, 440.f) * (bHeavySlam ? 1.15f : 0.95f);
            S.Vel = Radial * OutSpd + Normal * UpSpd;
            S.Rot = FRotator(FMath::FRandRange(0.f, 360.f), FMath::FRandRange(0.f, 360.f), FMath::FRandRange(0.f, 360.f));
            S.AngVel = FRotator(FMath::FRandRange(-540.f, 540.f), FMath::FRandRange(-540.f, 540.f), FMath::FRandRange(-540.f, 540.f));
            const float Base = FMath::FRandRange(0.55f, bHeavySlam ? 1.38f : 1.05f);
            S.Scale = FVector(Base * FMath::FRandRange(0.8f, 1.25f), Base * FMath::FRandRange(0.75f, 1.2f), Base * FMath::FRandRange(0.85f, 1.35f));
            Shards.Add(S);
            CrystalShards->AddInstance(FTransform(S.Rot, S.Pos, S.Scale), false);
        }
    }

    // 4) Soft stone-dust puffs (only visible when M_SupportBeam_SlamDust resolves cleanly — never WorldGridMaterial)
    bHasDustMaterial = false;
    if (DustPuffs)
    {
        UStaticMesh* PlaneMesh = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Plane.Plane"));
        UMaterialInterface* DustMat = LoadObject<UMaterialInterface>(nullptr, SharedSlamDustMatPath);
        if (PlaneMesh && DustMat)
        {
            bHasDustMaterial = true;
            DustPuffs->SetStaticMesh(PlaneMesh);
            DustPuffs->SetMaterial(0, DustMat);
            DustPuffs->SetVisibility(true);
            DustPuffs->ClearInstances();
            Puffs.Reset();
            const int32 PuffCount = bHeavySlam ? 14 : 7;
            Puffs.Reserve(PuffCount);
            for (int32 I = 0; I < PuffCount; ++I)
            {
                FPuffState P;
                const float Ang = (2.f * PI * I / float(PuffCount)) + FMath::FRandRange(-0.20f, 0.20f);
                P.Dir = FVector(FMath::Cos(Ang), FMath::Sin(Ang), 0.15f).GetSafeNormal();
                P.StartOffset = P.Dir * FMath::FRandRange(10.f, bHeavySlam ? 55.f : 22.f) + FVector(0.f, 0.f, FMath::FRandRange(8.f, 22.f));
                P.Speed = FMath::FRandRange(120.f, bHeavySlam ? 340.f : 210.f);
                P.RiseSpeed = FMath::FRandRange(50.f, 125.f);
                P.SizeStart = bHeavySlam ? FMath::FRandRange(48.f, 76.f) : FMath::FRandRange(30.f, 48.f);
                P.SizeEnd = P.SizeStart * FMath::FRandRange(2.1f, 2.8f);
                P.Life = FMath::FRandRange(0.55f, bHeavySlam ? 1.05f : 0.78f);
                P.Roll0 = FMath::FRandRange(-180.f, 180.f);
                P.RollVel = FMath::FRandRange(-36.f, 36.f);
                Puffs.Add(P);
                const int32 Idx = DustPuffs->AddInstance(FTransform(FRotator::ZeroRotator, P.StartOffset, FVector(0.01f)), false);
                DustPuffs->SetCustomDataValue(Idx, 0, 0.f, false);
            }
        }
    }

    // 4b) Layered BlueCrystalResearcher-style particle shatter bursts & high-velocity flying crystal splinters
    //     (purely additive enhancement preserving original shockwave, debris chunks & stone-dust puffs!)
    if (UWorld* World = GetWorld())
    {
        if (auto* Fluid = World->GetSubsystem<UFluidPresentationSubsystem>())
        {
            Fluid->EmitColdImpact(Origin + Normal * 18.f, Normal);
        }
        if (UParticleSystem* ShatterPS = LoadObject<UParticleSystem>(nullptr, ShatterParticlePath))
        {
            const float HeroScale = bHeavySlam ? 1.85f : 1.48f;
            UGameplayStatics::SpawnEmitterAtLocation(
                World, ShatterPS, Origin + Normal * 26.f, Normal.Rotation(),
                FVector(HeroScale), true, EPSCPoolMethod::AutoRelease);

            // 4 perimeter angled shatter bursts radiating around the impact crater
            constexpr int32 RingBursts = 4;
            const float BaseYaw = FMath::FRandRange(0.f, 2.f * PI);
            const float RingR = FMath::Clamp(BlastRadiusCM * 0.34f, 48.f, 115.f);
            const float SubScale = bHeavySlam ? 1.15f : 0.92f;
            for (int32 K = 0; K < RingBursts; ++K)
            {
                const float Ang = BaseYaw + (2.f * PI * float(K) / float(RingBursts));
                const FVector OutDir = (FVector(FMath::Cos(Ang), FMath::Sin(Ang), 0.32f)).GetSafeNormal();
                const FVector BurstPos = Origin + FVector(FMath::Cos(Ang) * RingR, FMath::Sin(Ang) * RingR, 22.f);
                UGameplayStatics::SpawnEmitterAtLocation(
                    World, ShatterPS, BurstPos, OutDir.Rotation(),
                    FVector(SubScale), true, EPSCPoolMethod::AutoRelease);
            }
        }
        if (UNiagaraSystem* GroundBurstSys = LoadObject<UNiagaraSystem>(nullptr, GroundFrostBurstNiagara))
        {
            if (UNiagaraComponent* FX = UNiagaraFunctionLibrary::SpawnSystemAtLocation(
                this, GroundBurstSys, Origin + Normal * 8.f, FRotator::ZeroRotator,
                FVector(bHeavySlam ? 1.25f : 1.0f), true, true, ENCPoolMethod::AutoRelease))
            {
                FX->SetCastShadow(false);
                FX->SetVariableVec3(TEXT("User.WallSize"), FVector(165.f, BlastRadiusCM * 1.15f, 150.f));
                FX->SetVariableFloat(TEXT("User.DustCount"), bHeavySlam ? 34.f : 22.f);
                FX->SetVariableFloat(TEXT("User.MistCount"), bHeavySlam ? 22.f : 14.f);
                FX->SetVariableFloat(TEXT("User.DetailReduction"), 0.f);
            }
        }
    }

    bSplintersDone = false;
    if (ShatterSplinters)
    {
        UStaticMesh* SplinterMesh = LoadObject<UStaticMesh>(nullptr, ShatterSplinterMeshPath);
        UMaterialInterface* CryMat = LoadObject<UMaterialInterface>(nullptr, CrystalMaterialPath);
        if (SplinterMesh)
        {
            ShatterSplinters->SetStaticMesh(SplinterMesh);
            if (CryMat) ShatterSplinters->SetMaterial(0, CryMat);
            ShatterSplinters->ClearInstances();
            FlyingSplinters.Reset();
            const int32 SplinterCount = bHeavySlam ? 22 : 16;
            FlyingSplinters.Reserve(SplinterCount);
            for (int32 I = 0; I < SplinterCount; ++I)
            {
                const float Ang = (2.f * PI * float(I) / float(SplinterCount)) + FMath::FRandRange(-0.16f, 0.16f);
                const float PitchDeg = FMath::FRandRange(10.f, 44.f);
                const float PitchRad = FMath::DegreesToRadians(PitchDeg);
                const FVector Radial2D(FMath::Cos(Ang), FMath::Sin(Ang), 0.f);
                const FVector Dir = (Radial2D * FMath::Cos(PitchRad) + Normal * FMath::Sin(PitchRad)).GetSafeNormal();
                const float Speed = FMath::FRandRange(460.f, 960.f) * (bHeavySlam ? 1.15f : 1.f);

                FFlyingSplinterState Sp;
                Sp.Pos = Radial2D * FMath::FRandRange(10.f, 38.f) + Normal * FMath::FRandRange(12.f, 36.f);
                Sp.Vel = Dir * Speed;
                const float L = FMath::FRandRange(0.75f, 1.45f);
                const float W = FMath::FRandRange(0.45f, 0.92f);
                Sp.BaseScale = FVector(L, W, W);
                Sp.Life = FMath::FRandRange(0.42f, 0.74f);
                FlyingSplinters.Add(Sp);
                ShatterSplinters->AddInstance(FTransform(Dir.Rotation(), Sp.Pos, Sp.BaseScale), false);
            }
            ShatterSplinters->SetVisibility(true);
        }
        else
        {
            bSplintersDone = true;
        }
    }
    else
    {
        bSplintersDone = true;
    }

    if (FlashLight)
    {
        FlashPeakLumens = bHeavySlam ? 22000.f : 15000.f;
        FlashLight->SetRelativeLocation(Normal * 68.f);
        FlashLight->SetAttenuationRadius(FMath::Min(720.f, BlastRadiusCM * 2.2f));
        FlashLight->SetIntensity(FlashPeakLumens);
        FlashLight->SetVisibility(true);
    }

    // 5) Distance-attenuated camera shake for nearby local players
    if (ShakeScale > KINDA_SMALL_NUMBER)
    {
        const float ShakeRange = bHeavySlam ? 1400.f : 900.f;
        for (FConstPlayerControllerIterator It = GetWorld()->GetPlayerControllerIterator(); It; ++It)
        {
            if (APlayerController* PC = It->Get(); PC && PC->IsLocalController() && PC->PlayerCameraManager)
            {
                const float Dist = FVector::Dist(PC->PlayerCameraManager->GetCameraLocation(), Origin);
                if (Dist < ShakeRange)
                {
                    const float Falloff = FMath::Pow(1.f - Dist / ShakeRange, 1.35f);
                    PC->PlayerCameraManager->StartCameraShake(UBellowSacCameraShake::StaticClass(), ShakeScale * Falloff);
                }
            }
        }
    }

    SetLifeSpan(Duration + 0.15f);
}

void ABlueCrystalImpactVFX::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);
    if (!bLaunched) return;
    Elapsed += DeltaSeconds;

    if (ShockwaveRing && ShockwaveRing->IsVisible())
    {
        const float U = FMath::Clamp(Elapsed / FMath::Max(0.08f, WaveDuration), 0.f, 1.f);
        if (U >= 1.f)
        {
            ShockwaveRing->SetVisibility(false);
        }
        else
        {
            const float Eased = 1.f - FMath::Pow(1.f - U, 2.4f);
            // /Engine/BasicShapes/Plane is 100 cm wide -> Diameter = 2 * BlastRadiusCM -> Scale = Diameter / 100
            const float CurRadius = FMath::Lerp(BlastRadiusCM * 0.16f, BlastRadiusCM * 1.06f, Eased);
            const float ScaleXY = (CurRadius * 2.f) / 100.f;
            ShockwaveRing->SetWorldScale3D(FVector(ScaleXY, ScaleXY, 1.f));
            if (WaveMID)
            {
                const float Opacity = FMath::Clamp(Elapsed / 0.04f, 0.f, 1.f) * (1.f - FMath::SmoothStep(0.32f, 1.f, U)) * 0.92f;
                WaveMID->SetScalarParameterValue(TEXT("Progress"), U);
                WaveMID->SetScalarParameterValue(TEXT("Opacity"), Opacity);
            }
        }
    }

    if (CrystalShards && !Shards.IsEmpty())
    {
        const float Alpha = FMath::Clamp(Elapsed / FMath::Max(0.2f, Duration), 0.f, 1.f);
        const float Shrink = (Alpha > 0.72f) ? FMath::Clamp(1.f - (Alpha - 0.72f) / 0.28f, 0.02f, 1.f) : 1.f;
        for (int32 I = 0; I < Shards.Num(); ++I)
        {
            FShardState& S = Shards[I];
            S.Vel.Z -= 1650.f * DeltaSeconds;
            S.Pos += S.Vel * DeltaSeconds;
            if (S.Pos.Z <= FloorLocalZ)
            {
                S.Pos.Z = FloorLocalZ;
                if (!S.bBounced && S.Vel.Z < -95.f)
                {
                    S.bBounced = true;
                    S.Vel.Z = FMath::Abs(S.Vel.Z) * 0.25f;
                    S.Vel.X *= 0.48f;
                    S.Vel.Y *= 0.48f;
                    S.AngVel *= 0.40f;
                }
                else
                {
                    S.Vel.Z = 0.f;
                    S.Vel.X *= FMath::Clamp(1.f - 7.5f * DeltaSeconds, 0.f, 1.f);
                    S.Vel.Y *= FMath::Clamp(1.f - 7.5f * DeltaSeconds, 0.f, 1.f);
                    S.AngVel *= FMath::Clamp(1.f - 9.0f * DeltaSeconds, 0.f, 1.f);
                }
            }
            S.Rot += S.AngVel * DeltaSeconds;
            CrystalShards->UpdateInstanceTransform(I, FTransform(S.Rot, S.Pos, S.Scale * Shrink), false, I == Shards.Num() - 1, true);
        }
    }

    if (bHasDustMaterial && DustPuffs && !Puffs.IsEmpty())
    {
        FVector ViewLoc = GetActorLocation() + FVector(280.f, -120.f, 140.f);
        if (const APlayerController* PC = GetWorld() ? GetWorld()->GetFirstPlayerController() : nullptr)
            if (PC->PlayerCameraManager) ViewLoc = PC->PlayerCameraManager->GetCameraLocation();

        constexpr float Drag = 3.2f;
        bool bAnyAlive = false;
        const FVector Origin = GetActorLocation();
        for (int32 I = 0; I < Puffs.Num(); ++I)
        {
            const FPuffState& P = Puffs[I];
            if (Elapsed >= P.Life)
            {
                DustPuffs->UpdateInstanceTransform(I, FTransform(FRotator::ZeroRotator, P.StartOffset, FVector(0.001f)), false, I == Puffs.Num() - 1, true);
                DustPuffs->SetCustomDataValue(I, 0, 0.f, I == Puffs.Num() - 1);
                continue;
            }
            bAnyAlive = true;
            const float U = Elapsed / P.Life;
            const float DragDisp = (1.f - FMath::Exp(-Drag * Elapsed)) / Drag;
            const FVector LocalPos = P.StartOffset + P.Dir * (P.Speed * DragDisp) + FVector(0.f, 0.f, P.RiseSpeed * DragDisp);
            const FVector ToCam = (ViewLoc - (Origin + LocalPos)).GetSafeNormal(UE_SMALL_NUMBER, FVector::ForwardVector);
            const FQuat BaseQ = FRotationMatrix::MakeFromZ(ToCam).ToQuat();
            const FQuat SpinQ(ToCam, FMath::DegreesToRadians(P.Roll0 + P.RollVel * Elapsed));
            const float SizeCm = FMath::Lerp(P.SizeStart, P.SizeEnd, FMath::Pow(U, 0.65f));
            const float S = SizeCm / 100.f;
            const float Alpha = FMath::Clamp(Elapsed / 0.05f, 0.f, 1.f) * (1.f - FMath::SmoothStep(0.30f, 1.f, U)) * 0.58f;
            DustPuffs->UpdateInstanceTransform(I, FTransform(SpinQ * BaseQ, LocalPos, FVector(S, S, 1.f)), false, I == Puffs.Num() - 1, true);
            DustPuffs->SetCustomDataValue(I, 0, Alpha, I == Puffs.Num() - 1);
        }
        DustPuffs->SetVisibility(bAnyAlive);
    }

    if (!bSplintersDone && ShatterSplinters && !FlyingSplinters.IsEmpty())
    {
        bool bDirty = false;
        bool bAnyAlive = false;
        for (int32 I = 0; I < FlyingSplinters.Num(); ++I)
        {
            FFlyingSplinterState& Sp = FlyingSplinters[I];
            if (!Sp.bActive) continue;
            bAnyAlive = true;
            Sp.Age += DeltaSeconds;
            if (Sp.Age >= Sp.Life || Sp.Pos.Z < FloorLocalZ - 80.f)
            {
                Sp.bActive = false;
                ShatterSplinters->UpdateInstanceTransform(I, FTransform(FQuat::Identity, Sp.Pos, FVector::ZeroVector), false, false, true);
                bDirty = true;
                continue;
            }
            Sp.Vel.Z -= 740.f * DeltaSeconds;
            Sp.Pos += Sp.Vel * DeltaSeconds;
            const float U = FMath::Clamp(Sp.Age / Sp.Life, 0.f, 1.f);
            const float FadeScale = (U < 0.62f) ? 1.f : FMath::Clamp(1.f - (U - 0.62f) / 0.38f, 0.f, 1.f);
            const FRotator DirRot = Sp.Vel.GetSafeNormal(UE_SMALL_NUMBER, FVector::ForwardVector).Rotation();
            ShatterSplinters->UpdateInstanceTransform(I, FTransform(DirRot, Sp.Pos, Sp.BaseScale * FadeScale), false, false, true);
            bDirty = true;
        }
        if (bDirty) ShatterSplinters->MarkRenderStateDirty();
        if (!bAnyAlive)
        {
            bSplintersDone = true;
            ShatterSplinters->SetVisibility(false);
        }
    }

    if (FlashLight && FlashLight->IsVisible())
    {
        const float A = FMath::Clamp(1.f - Elapsed / 0.32f, 0.f, 1.f);
        const float Lumens = FlashPeakLumens * A * A;
        FlashLight->SetIntensity(Lumens);
        if (Lumens <= 150.f) FlashLight->SetVisibility(false);
    }
}

// ============================================================================
// ABlueCrystalShardProjectile — Replicated Thrown Blue Crystal Shard
// ============================================================================
ABlueCrystalShardProjectile::ABlueCrystalShardProjectile()
{
    PrimaryActorTick.bCanEverTick = true;
    bReplicates = true;
    SetReplicateMovement(true);
    SetNetUpdateFrequency(30.f);

    RootScene = CreateDefaultSubobject<USceneComponent>(TEXT("RootScene"));
    RootComponent = RootScene;

    ShardMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("ShardMesh"));
    ShardMesh->SetupAttachment(RootScene);
    ShardMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    ShardMesh->SetGenerateOverlapEvents(false);
    ShardMesh->SetCanEverAffectNavigation(false);
    ShardMesh->SetCastShadow(false);
    ShardMesh->bReceivesDecals = false;
    ShardMesh->bAffectDistanceFieldLighting = false;
    ShardMesh->SetVisibleInRayTracing(false);
    ShardMesh->SetCullDistance(5000.f);

    WarningRing = CreateDefaultSubobject<UDynamicMeshComponent>(TEXT("WarningRing"));
    WarningRing->SetupAttachment(RootScene);
    WarningRing->SetAbsolute(true, true, true);
    WarningRing->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    WarningRing->SetGenerateOverlapEvents(false);
    WarningRing->SetCanEverAffectNavigation(false);
    WarningRing->SetCastShadow(false);
    WarningRing->bReceivesDecals = false;
    WarningRing->SetVisibleInRayTracing(false);
    WarningRing->bAffectDistanceFieldLighting = false;
    WarningRing->SetCullDistance(5500.f);
    WarningRing->SetVisibility(false);
}

void ABlueCrystalShardProjectile::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
    Super::GetLifetimeReplicatedProps(OutLifetimeProps);
    DOREPLIFETIME(ABlueCrystalShardProjectile, ImpactRadius);
    DOREPLIFETIME(ABlueCrystalShardProjectile, FlightDuration);
    DOREPLIFETIME(ABlueCrystalShardProjectile, PredictedLanding);
    DOREPLIFETIME(ABlueCrystalShardProjectile, ImpactPoint);
    DOREPLIFETIME(ABlueCrystalShardProjectile, ImpactNormal);
    DOREPLIFETIME(ABlueCrystalShardProjectile, BornAt);
    DOREPLIFETIME(ABlueCrystalShardProjectile, ImpactAt);
    DOREPLIFETIME(ABlueCrystalShardProjectile, bImpacted);
}

void ABlueCrystalShardProjectile::BeginPlay()
{
    Super::BeginPlay();
    if (GetNetMode() == NM_DedicatedServer) return;

    if (!ShardMeshAsset)
        ShardMeshAsset = LoadObject<UStaticMesh>(nullptr, CrystalShardMeshPath);
    if (ShardMesh && ShardMeshAsset && !ShardMesh->GetStaticMesh())
        ShardMesh->SetStaticMesh(ShardMeshAsset);
    if (!WarningRingMaterial)
        WarningRingMaterial = ADemolisherBombProjectile::ResolveWarningZoneMaterial();
    if (WarningRing && WarningRingMaterial)
        WarningRing->SetMaterial(0, WarningRingMaterial);
    if (!ImpactSound)
        ImpactSound = LoadObject<USoundBase>(nullptr, CrystalImpactSoundPath);
    if (!HeavyImpactSound)
        HeavyImpactSound = LoadObject<USoundBase>(nullptr, HeavySlamImpactSoundPath);
    if (!CrystalShatterSound)
        CrystalShatterSound = LoadObject<USoundBase>(nullptr, CrystalBurstShatterPath);
}

void ABlueCrystalShardProjectile::EndPlay(const EEndPlayReason::Type Reason)
{
    if (WarningRing) WarningRing->SetVisibility(false);
    Super::EndPlay(Reason);
}

double ABlueCrystalShardProjectile::Clock() const
{
    const UWorld* World = GetWorld();
    if (!World) return 0.0;
    const AGameStateBase* GS = World->GetGameState();
    return GS ? GS->GetServerWorldTimeSeconds() : World->GetTimeSeconds();
}

void ABlueCrystalShardProjectile::Launch(
    APawn* Source,
    const FVector& LaunchVelocity,
    const FVector& InPredictedLanding,
    float InFlightDuration,
    float InImpactDamage,
    float InImpactRadius)
{
    SetOwner(Source);
    SetInstigator(Source);
    DamageSource = Source;
    DamageController = Source ? Source->GetController() : nullptr;
    Velocity = LaunchVelocity;
    AngularVelocity = FRotator(FMath::FRandRange(340.f, 440.f), FMath::FRandRange(-240.f, 240.f), FMath::FRandRange(-200.f, 200.f));
    PredictedLanding = InPredictedLanding;
    FlightDuration = FMath::Clamp(InFlightDuration, 0.35f, 3.0f);
    ImpactDamage = FMath::Max(1.f, InImpactDamage);
    ImpactRadius = FMath::Clamp(InImpactRadius, 120.f, 450.f);
    BornAt = Clock();
    ImpactAt = -1.0;
    bImpacted = false;
    SetLifeSpan(FlightDuration + 3.5f);
    ForceNetUpdate();
}

bool ABlueCrystalShardProjectile::SweepFlight(
    UWorld* World,
    const AActor* Ignore,
    const AActor* Shooter,
    const FVector& Start,
    const FVector& End,
    FHitResult& OutHit)
{
    if (!World) return false;
    FCollisionQueryParams Query(SCENE_QUERY_STAT(BlueCrystalShardFlight), false, Ignore);
    if (Shooter) Query.AddIgnoredActor(Shooter);
    FCollisionObjectQueryParams Objects;
    Objects.AddObjectTypesToQuery(ECC_WorldStatic);
    Objects.AddObjectTypesToQuery(ECC_WorldDynamic);
    Objects.AddObjectTypesToQuery(ECC_Pawn);
    Objects.AddObjectTypesToQuery(ECC_PhysicsBody);

    TArray<FHitResult> Contacts;
    RangedAttackQuery::SweepObjects(World, Shooter, Contacts, Start, End, FQuat::Identity, Objects, FCollisionShape::MakeSphere(CollisionRadius), Query);
    bool bFound = false;
    for (const FHitResult& Contact : Contacts)
    {
        const UPrimitiveComponent* Comp = Contact.GetComponent();
        const APawn* Pawn = Cast<APawn>(Contact.GetActor());
        const bool bOpponentBody = Pawn && MonsterTargeting::IsOpponentPawn(Pawn) && Comp == Pawn->GetRootComponent();
        const auto* IceWall = Cast<AFPSIceWall>(Contact.GetActor());
        const bool bSolidIceWall = IceWall && IceWall->IsSolid();
        if (!Comp || (!bOpponentBody && !bSolidIceWall && Comp->GetCollisionResponseToChannel(ECC_Visibility) != ECR_Block))
            continue;
        // Ignore allied monsters in flight so mine squadmates never prematurely block a thrown shard.
        if (Pawn && !bOpponentBody) continue;
        if (!bFound || Contact.Time < OutHit.Time)
        {
            OutHit = Contact;
            bFound = true;
        }
    }
    return bFound;
}

void ABlueCrystalShardProjectile::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);

    if (HasAuthority() && !bImpacted)
    {
        float Remaining = FMath::Max(DeltaSeconds, 0.f);
        const float GravZ = GetWorld()->GetGravityZ();
        const FVector Gravity(0.f, 0.f, GravZ);

        while (Remaining > UE_SMALL_NUMBER && !bImpacted)
        {
            const float Dt = FMath::Min(Remaining, 1.f / 60.f);
            Remaining -= Dt;

            const FVector Start = GetActorLocation();
            const FVector End = Start + Velocity * Dt + Gravity * (0.5f * Dt * Dt);
            FHitResult Hit;
            if (SweepFlight(GetWorld(), this, DamageSource.Get(), Start, End, Hit))
            {
                const FVector N = Hit.ImpactNormal.GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);
                ExecuteImpact(Hit.ImpactPoint, N);
                break;
            }
            SetActorLocation(End);
            Velocity += Gravity * Dt;
            AddActorWorldRotation(AngularVelocity * Dt);
        }

        if (!bImpacted && (Clock() - BornAt) >= 4.0)
        {
            ExecuteImpact(GetActorLocation(), FVector::UpVector);
        }
    }

    Present(DeltaSeconds);
}

void ABlueCrystalShardProjectile::ExecuteImpact(const FVector& HitLoc, const FVector& HitNormal)
{
    if (!HasAuthority() || bImpacted) return;
    bImpacted = true;
    ImpactAt = Clock();
    ImpactPoint = HitLoc;
    ImpactNormal = HitNormal.GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);
    SetActorLocation(HitLoc);
    ForceNetUpdate();
    SetLifeSpan(1.0f);

    // Hostile-only AoE blast damage (ZERO monster friendly fire; cover & IceWall occluded; 65% edge scaling)
    ADemolisherBombProjectile::ApplyHostileBlastDamage(
        GetWorld(),
        HitLoc + FVector(ImpactNormal) * 16.f,
        ImpactRadius,
        ImpactDamage,
        0.65f,
        360.f,
        125.f,
        DamageController.Get(),
        DamageSource.IsValid() ? DamageSource.Get() : static_cast<AActor*>(this),
        this);
}

void ABlueCrystalShardProjectile::Present(float DeltaSeconds)
{
    if (GetNetMode() == NM_DedicatedServer) return;
    const double Now = Clock();

    if (bImpacted)
    {
        if (ShardMesh) ShardMesh->SetVisibility(false, false);
        if (WarningRing) WarningRing->SetVisibility(false);
        if (!bImpactPresented)
        {
            bImpactPresented = true;
            // Late-join client guard: never replay impact SFX/VFX older than 0.45 s.
            if (ImpactAt <= 0.0 || (Now - ImpactAt) < 0.45)
            {
                const FVector Loc = FVector(ImpactPoint).IsNearlyZero() ? GetActorLocation() : FVector(ImpactPoint);
                const FVector Norm = FVector(ImpactNormal).GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);
                static TWeakObjectPtr<USoundAttenuation> CachedShardAtten;
                if (!CachedShardAtten.IsValid())
                {
                    USoundAttenuation* NewAtten = NewObject<USoundAttenuation>(GetTransientPackage());
                    NewAtten->Attenuation.bAttenuate = true;
                    NewAtten->Attenuation.bSpatialize = true;
                    NewAtten->Attenuation.FalloffDistance = 2200.f;
                    NewAtten->AddToRoot();
                    CachedShardAtten = NewAtten;
                }
                USoundAttenuation* Atten = CachedShardAtten.Get();
                // Layer 1: Heavy cavern boulder/crystal ground impact thud
                if (HeavyImpactSound)
                {
                    UGameplayStatics::PlaySoundAtLocation(this, HeavyImpactSound, Loc, 1.08f, FMath::FRandRange(0.80f, 0.88f), 0.f, Atten);
                }
                // Layer 2: Crisp explosive crystal shatter crackle (matching BlueCrystalResearcher)
                if (CrystalShatterSound)
                {
                    UGameplayStatics::PlaySoundAtLocation(this, CrystalShatterSound, Loc, 1.14f, FMath::FRandRange(0.86f, 0.98f), 0.f, Atten);
                }
                // Layer 3: Subtle original sapphire crystal mineral resonance tail
                if (ImpactSound)
                {
                    UGameplayStatics::PlaySoundAtLocation(this, ImpactSound, Loc, 0.58f, FMath::FRandRange(0.92f, 1.02f), 0.f, Atten);
                }
                if (UWorld* World = GetWorld())
                {
                    FActorSpawnParameters SP;
                    SP.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
                    if (auto* VFX = World->SpawnActor<ABlueCrystalImpactVFX>(Loc, FRotator::ZeroRotator, SP))
                    {
                        VFX->LaunchCrystalImpact(Loc, Norm, ImpactRadius, 18, false, 0.65f);
                    }
                }
            }
        }
        return;
    }

    // Build predicted landing warning ring once predicted landing is replicated
    if (!bWarningSurfaceBuilt && WarningRing && WarningRingMaterial && !FVector(PredictedLanding).IsNearlyZero())
    {
        bWarningSurfaceBuilt = true;
        ADemolisherBombProjectile::BuildGroundWarningSurface(
            GetWorld(), this, FVector(PredictedLanding), FVector::UpVector, false, ImpactRadius, WarningRing);
    }
    if (bWarningSurfaceBuilt && WarningRing && WarningRing->IsVisible())
    {
        const float Progress = FMath::Clamp(float(Now - BornAt) / FMath::Max(0.1f, FlightDuration), 0.f, 1.f);
        ADemolisherBombProjectile::UpdateGroundWarningMaterial(WarningRing, Progress, 0.35f, ImpactRadius);
    }

    // Client-side spin smoothing between movement replication packets
    if (!HasAuthority() && ShardMesh)
    {
        ShardMesh->AddLocalRotation(AngularVelocity * DeltaSeconds);
    }
}
