#include "BlueCrystalResearcherAttacks.h"
#include "BlueCrystalShardProjectile.h"
#include "DemolisherBombProjectile.h"
#include "FPSCombatHealthComponent.h"
#include "MonsterTargeting.h"
#include "../Combat/CombatStatusFormula.h"
#include "../Combat/RangedAttackQuery.h"
#include "../Skills/EnemyAttackDamage.h"
#include "../Skills/FPSFrostSurfaceMesh.h"
#include "../Skills/FPSIceSpikeVolley.h"
#include "../Skills/FPSIceWall.h"
#include "../Skills/IceWallLandingCameraShake.h"
#include "../Skills/MagicOcclusion.h"
#include "../WorldGeneration/FluidPresentationSubsystem.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/DynamicMeshComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/PrimitiveComponent.h"
#include "Components/SceneComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/OverlapResult.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/Character.h"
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
constexpr TCHAR NeedleMeshPath[]            = TEXT("/Game/Monsters/MineZombies/BlueCrystalResearcher/Props/SM_CrystalResearcher_Needle.SM_CrystalResearcher_Needle");
constexpr TCHAR VeinSpikeMeshPath[]         = TEXT("/Game/Monsters/MineZombies/BlueCrystalResearcher/Props/SM_CrystalResearcher_VeinSpike.SM_CrystalResearcher_VeinSpike");
constexpr TCHAR BlueCrystalMatPath[]        = TEXT("/Game/Monsters/MineZombies/BlueCrystalOreSpider/Materials/M_BlueCrystalSpider_Crystal.M_BlueCrystalSpider_Crystal");
constexpr TCHAR ResearcherCrystalMatPath[]  = TEXT("/Game/Monsters/MineZombies/BlueCrystalResearcher/Materials/MI_CrystalResearcher_Crystal.MI_CrystalResearcher_Crystal");
constexpr TCHAR SpiderShockwaveMatPath[]    = TEXT("/Game/Monsters/MineZombies/BlueCrystalOreSpider/Materials/M_BlueCrystalSpider_Shockwave.M_BlueCrystalSpider_Shockwave");
constexpr TCHAR IceImpactSoundPath[]        = TEXT("/Game/Skills/IceSpike/S_IceImpact.S_IceImpact");
constexpr TCHAR IceImpactParticlePath[]     = TEXT("/Game/Skills/IceSpike/P_IceSpikeImpact.P_IceSpikeImpact");
constexpr TCHAR IceShardMeshPath[]          = TEXT("/Game/Skills/IceSpike/SM_IceShard.SM_IceShard");
constexpr TCHAR IceHeartMatPath[]           = TEXT("/Game/Skills/IceSpike/FrostV2/M_IceSpikeHeartV3.M_IceSpikeHeartV3");
constexpr TCHAR IceWallLandingNiagaraPath[] = TEXT("/Game/Skills/IceWall/SlamV3/NS_IceWallLanding.NS_IceWallLanding");
constexpr const TCHAR* AzGlacierSpirePaths[3] = {
    TEXT("/Game/Skills/AbsoluteZero/SM_AZ_GlacierSpire_01.SM_AZ_GlacierSpire_01"),
    TEXT("/Game/Skills/AbsoluteZero/SM_AZ_GlacierSpire_02.SM_AZ_GlacierSpire_02"),
    TEXT("/Game/Skills/AbsoluteZero/SM_AZ_GlacierSpire_03.SM_AZ_GlacierSpire_03"),
};
constexpr TCHAR AzIceFangClusterPath[]      = TEXT("/Game/Skills/AbsoluteZero/SM_AZ_IceFangCluster.SM_AZ_IceFangCluster");

void ConfigureVfxPrimitive(UPrimitiveComponent* Comp, float CullDistCM)
{
    if (!Comp) return;
    Comp->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    Comp->SetGenerateOverlapEvents(false);
    Comp->SetCanEverAffectNavigation(false);
    Comp->SetCastShadow(false);
    Comp->bReceivesDecals = false;
    Comp->bAffectDistanceFieldLighting = false;
    Comp->SetVisibleInRayTracing(false);
    Comp->SetCullDistance(CullDistCM);
}

void ShakeLocalPlayersNear(UWorld* World, const FVector& Origin, float MaxDistCM, float BaseScale)
{
    if (!World || BaseScale <= 0.f || MaxDistCM <= 1.f) return;
    for (FConstPlayerControllerIterator It = World->GetPlayerControllerIterator(); It; ++It)
    {
        APlayerController* PC = It->Get();
        if (!PC || !PC->IsLocalController() || !PC->PlayerCameraManager) continue;
        const APawn* ViewPawn = PC->GetPawn();
        const FVector ViewLoc = ViewPawn ? ViewPawn->GetActorLocation() : PC->PlayerCameraManager->GetCameraLocation();
        const float Dist = FVector::Dist(ViewLoc, Origin);
        if (Dist > MaxDistCM) continue;
        const float Alpha = 1.f - FMath::Clamp(Dist / MaxDistCM, 0.f, 1.f);
        const float Scale = FMath::Lerp(0.18f, 1.f, Alpha * Alpha) * BaseScale;
        PC->PlayerCameraManager->StartCameraShake(UIceWallLandingCameraShake::StaticClass(), Scale);
    }
}

void PlaySpatializedCrystalSound(UObject* WorldContext, USoundBase* Sound, const FVector& Location, float Volume, float Pitch, float FalloffCM)
{
    if (!WorldContext || !Sound) return;
    static TMap<int32, TWeakObjectPtr<USoundAttenuation>> CachedAttenByFalloff;
    const int32 Key = FMath::Max(200, FMath::RoundToInt(FalloffCM / 100.f) * 100);
    USoundAttenuation* Atten = nullptr;
    if (auto* Found = CachedAttenByFalloff.Find(Key); Found && Found->IsValid())
    {
        Atten = Found->Get();
    }
    else
    {
        Atten = NewObject<USoundAttenuation>(GetTransientPackage());
        Atten->Attenuation.bAttenuate = true;
        Atten->Attenuation.bSpatialize = true;
        Atten->Attenuation.FalloffDistance = float(Key);
        Atten->AddToRoot();
        CachedAttenByFalloff.Add(Key, Atten);
    }
    UGameplayStatics::PlaySoundAtLocation(WorldContext, Sound, Location, Volume, Pitch, 0.f, Atten);
}
} // namespace

// ============================================================================
// ABlueCrystalPulseBurstVFX — High-Impact 360° Radial Shatter & Shard Explosion
// ============================================================================
ABlueCrystalPulseBurstVFX::ABlueCrystalPulseBurstVFX()
{
    PrimaryActorTick.bCanEverTick = true;
    bReplicates = false;
    SetActorEnableCollision(false);

    Root = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
    SetRootComponent(Root);

    GroundWaveRing = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("GroundWaveRing"));
    GroundWaveRing->SetupAttachment(Root);
    GroundWaveRing->SetMobility(EComponentMobility::Movable);
    ConfigureVfxPrimitive(GroundWaveRing, 5500.f);
    GroundWaveRing->SetVisibility(false);

    FlyingSpearsISM = CreateDefaultSubobject<UInstancedStaticMeshComponent>(TEXT("FlyingSpearsISM"));
    FlyingSpearsISM->SetupAttachment(Root);
    FlyingSpearsISM->SetMobility(EComponentMobility::Movable);
    ConfigureVfxPrimitive(FlyingSpearsISM, 5500.f);
    FlyingSpearsISM->SetCullDistances(0, 5500);

    TumblingSplintersISM = CreateDefaultSubobject<UInstancedStaticMeshComponent>(TEXT("TumblingSplintersISM"));
    TumblingSplintersISM->SetupAttachment(Root);
    TumblingSplintersISM->SetMobility(EComponentMobility::Movable);
    ConfigureVfxPrimitive(TumblingSplintersISM, 4800.f);
    TumblingSplintersISM->SetCullDistances(0, 4800);

    FlashLight = CreateDefaultSubobject<UPointLightComponent>(TEXT("FlashLight"));
    FlashLight->SetupAttachment(Root);
    FlashLight->SetLightColor(FLinearColor(0.28f, 0.80f, 1.f));
    FlashLight->SetCastShadows(false);
    FlashLight->SetCastVolumetricShadow(false);
    FlashLight->SetVolumetricScatteringIntensity(0.f);
    FlashLight->MaxDrawDistance = 4200.f;
    FlashLight->MaxDistanceFadeRange = 600.f;
    FlashLight->SetIntensity(0.f);
    FlashLight->SetVisibility(false);
}

void ABlueCrystalPulseBurstVFX::EndPlay(const EEndPlayReason::Type Reason)
{
    if (BurstWaveFX)
    {
        BurstWaveFX->Deactivate();
        BurstWaveFX->DestroyComponent();
        BurstWaveFX = nullptr;
    }
    Super::EndPlay(Reason);
}

void ABlueCrystalPulseBurstVFX::LaunchPulseBurst(const FVector& Origin, float RadiusCM, float ShakeScale)
{
    UWorld* World = GetWorld();
    if (GetNetMode() == NM_DedicatedServer || !World)
    {
        Destroy();
        return;
    }

    BlastRadiusCM = FMath::Clamp(RadiusCM, 220.f, 650.f);
    Elapsed = 0.f;
    Duration = 1.85f;
    bLaunched = true;
    bSpearsDone = false;
    bSplintersDone = false;
    SetActorLocationAndRotation(Origin, FRotator::ZeroRotator);

    // 1) Floor height probe for realistic tumbling splinter bounce (ECC_WorldStatic only)
    FloorLocalZ = 3.f;
    {
        FHitResult FloorHit;
        FCollisionQueryParams Q(SCENE_QUERY_STAT(CrystalPulseFloorBounce), false, this);
        FCollisionObjectQueryParams StaticObj(ECollisionChannel::ECC_WorldStatic);
        if (World->LineTraceSingleByObjectType(FloorHit, Origin + FVector(0.f, 0.f, 60.f), Origin - FVector(0.f, 0.f, 260.f), StaticObj, Q)
            && FloorHit.bBlockingHit && FloorHit.ImpactNormal.Z >= 0.55f)
        {
            FloorLocalZ = (FloorHit.ImpactPoint.Z - Origin.Z) + 3.f;
        }
    }

    // 2) 3D expanding cryo shockwave ring (Absolute Zero M_AbsoluteZeroShockRing)
    if (UMaterialInterface* ShockMat = LoadObject<UMaterialInterface>(nullptr, FrostSurfaceMesh::ShockRingMaterialPath))
    {
        ShockRing = FrostSurfaceMesh::BuildShockRing(this, Root, Origin + FVector(0.f, 0.f, 10.f), ShockMat, ShockRingMID, 56);
        if (ShockRing)
        {
            ConfigureVfxPrimitive(ShockRing, 6000.f);
            ShockRing->SetWorldScale3D(FVector(0.65f, 0.65f, 0.85f));
        }
        if (ShockRingMID)
        {
            ShockRingMID->SetScalarParameterValue(TEXT("WaveProgress"), 0.f);
            ShockRingMID->SetScalarParameterValue(TEXT("Fade"), 1.f);
            ShockRingMID->SetScalarParameterValue(TEXT("Intensity"), 3.8f);
        }
    }

    // 3) Ground jagged sapphire crystal wave ring
    if (GroundWaveRing)
    {
        UStaticMesh* PlaneMesh = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Plane.Plane"));
        UMaterialInterface* WaveMat = LoadObject<UMaterialInterface>(nullptr, SpiderShockwaveMatPath);
        if (PlaneMesh && WaveMat)
        {
            GroundWaveRing->SetStaticMesh(PlaneMesh);
            GroundWaveRing->SetMaterial(0, WaveMat);
            GroundWaveRing->SetWorldLocationAndRotation(Origin + FVector(0.f, 0.f, 6.f), FRotator::ZeroRotator);
            GroundWaveRing->SetWorldScale3D(FVector(0.55f, 0.55f, 1.f));
            GroundWaveRing->SetVisibility(true);
            GroundWaveMID = GroundWaveRing->CreateDynamicMaterialInstance(0);
            if (GroundWaveMID)
            {
                GroundWaveMID->SetScalarParameterValue(TEXT("Progress"), 0.f);
                GroundWaveMID->SetScalarParameterValue(TEXT("Opacity"), 1.f);
            }
        }
    }

    // 4) 360° outward cryo mist blast + ground slam frost cloud
    if (UNiagaraSystem* BurstSys = LoadObject<UNiagaraSystem>(nullptr, FrostSurfaceMesh::BurstWavePath))
    {
        BurstWaveFX = UNiagaraFunctionLibrary::SpawnSystemAttached(
            BurstSys, Root, NAME_None, FVector(0.f, 0.f, 14.f), FRotator::ZeroRotator,
            EAttachLocation::KeepRelativeOffset, false, false);
        if (BurstWaveFX)
        {
            BurstWaveFX->SetAbsolute(false, true, true);
            BurstWaveFX->SetCastShadow(false);
            BurstWaveFX->SetVariablePosition(TEXT("User.Center"), Origin + FVector(0.f, 0.f, 14.f));
            BurstWaveFX->SetVariableFloat(TEXT("User.Radius"), BlastRadiusCM * 1.15f);
            BurstWaveFX->SetVariableFloat(TEXT("User.Strength"), 1.15f);
            BurstWaveFX->SetVariableFloat(TEXT("User.BurstActive"), 1.f);
            const float Bnd = BlastRadiusCM + 360.f;
            BurstWaveFX->SetSystemFixedBounds(FBox(FVector(-Bnd, -Bnd, -200.f), FVector(Bnd, Bnd, 560.f)));
            BurstWaveFX->Activate(true);
        }
    }
    if (UNiagaraSystem* SlamSys = LoadObject<UNiagaraSystem>(nullptr, IceWallLandingNiagaraPath))
    {
        if (UNiagaraComponent* SlamFX = UNiagaraFunctionLibrary::SpawnSystemAtLocation(
            this, SlamSys, Origin + FVector(0.f, 0.f, 8.f), FRotator::ZeroRotator,
            FVector(1.45f), true, true, ENCPoolMethod::AutoRelease))
        {
            SlamFX->SetCastShadow(false);
            SlamFX->SetVariableVec3(TEXT("User.WallSize"), FVector(240.f, BlastRadiusCM * 1.12f, 190.f));
            SlamFX->SetVariableFloat(TEXT("User.DustCount"), 44.f);
            SlamFX->SetVariableFloat(TEXT("User.MistCount"), 28.f);
            SlamFX->SetVariableFloat(TEXT("User.DetailReduction"), 0.f);
        }
    }

    // 5) Multi-point Magic IceSpike particle shatter explosion (hero center + 6 radial outward bursts + cold mist)
    if (auto* Fluid = World->GetSubsystem<UFluidPresentationSubsystem>())
    {
        Fluid->EmitColdImpact(Origin + FVector(0.f, 0.f, 82.f), FVector::UpVector);
    }
    if (UParticleSystem* ShatterPS = LoadObject<UParticleSystem>(nullptr, IceImpactParticlePath))
    {
        UGameplayStatics::SpawnEmitterAtLocation(
            World, ShatterPS, Origin + FVector(0.f, 0.f, 92.f), FRotator::ZeroRotator,
            FVector(2.25f), true, EPSCPoolMethod::AutoRelease);
        constexpr int32 RingBurstCount = 6;
        const float BaseYaw = FMath::FRandRange(0.f, 2.f * PI);
        for (int32 K = 0; K < RingBurstCount; ++K)
        {
            const float Ang = BaseYaw + (2.f * PI * float(K) / float(RingBurstCount));
            const FVector OutDir(FMath::Cos(Ang), FMath::Sin(Ang), 0.16f);
            const FVector BurstPos = Origin + FVector(FMath::Cos(Ang) * 95.f, FMath::Sin(Ang) * 95.f, 68.f);
            UGameplayStatics::SpawnEmitterAtLocation(
                World, ShatterPS, BurstPos, OutDir.Rotation(),
                FVector(1.32f), true, EPSCPoolMethod::AutoRelease);
        }
    }

    // 6) Dual-wave radial flying crystal shrapnel (24 velocity-aligned blades + 28 tumbling splinters)
    UMaterialInterface* CryMat = LoadObject<UMaterialInterface>(nullptr, ResearcherCrystalMatPath);
    if (!CryMat) CryMat = LoadObject<UMaterialInterface>(nullptr, IceHeartMatPath);
    UStaticMesh* ShardMesh = LoadObject<UStaticMesh>(nullptr, IceShardMeshPath);
    UStaticMesh* SpearMesh = LoadObject<UStaticMesh>(nullptr, NeedleMeshPath);
    if (!SpearMesh) SpearMesh = ShardMesh;

    if (FlyingSpearsISM && SpearMesh)
    {
        FlyingSpearsISM->SetStaticMesh(SpearMesh);
        if (CryMat) FlyingSpearsISM->SetMaterial(0, CryMat);
        FlyingSpearsISM->ClearInstances();
        Spears.Reset();
        constexpr int32 SpearCount = 24;
        Spears.Reserve(SpearCount);
        for (int32 I = 0; I < SpearCount; ++I)
        {
            const float Ang = (2.f * PI * float(I) / float(SpearCount)) + FMath::FRandRange(-0.11f, 0.11f);
            const float PitchDeg = FMath::FRandRange(-4.f, 20.f);
            const FVector Radial2D(FMath::Cos(Ang), FMath::Sin(Ang), 0.f);
            const float PitchRad = FMath::DegreesToRadians(PitchDeg);
            const FVector Dir = (Radial2D * FMath::Cos(PitchRad) + FVector(0.f, 0.f, FMath::Sin(PitchRad))).GetSafeNormal();
            const float Speed = FMath::FRandRange(760.f, 1380.f);

            FFlyingSpear Sp;
            Sp.Pos = Radial2D * FMath::FRandRange(28.f, 62.f) + FVector(0.f, 0.f, FMath::FRandRange(58.f, 128.f));
            Sp.Vel = Dir * Speed;
            const float Len = FMath::FRandRange(0.75f, 1.38f);
            const float Thick = FMath::FRandRange(0.55f, 1.05f);
            Sp.BaseScale = FVector(Len, Thick, Thick);
            Sp.Life = FMath::FRandRange(0.42f, 0.68f);
            Sp.InstanceIndex = FlyingSpearsISM->AddInstance(FTransform(Dir.Rotation(), Sp.Pos, Sp.BaseScale), false);
            Spears.Add(Sp);
        }
    }
    else
    {
        bSpearsDone = true;
    }

    if (TumblingSplintersISM && ShardMesh)
    {
        TumblingSplintersISM->SetStaticMesh(ShardMesh);
        if (CryMat) TumblingSplintersISM->SetMaterial(0, CryMat);
        TumblingSplintersISM->ClearInstances();
        Splinters.Reset();
        constexpr int32 SplinterCount = 28;
        Splinters.Reserve(SplinterCount);
        for (int32 I = 0; I < SplinterCount; ++I)
        {
            const float Ang = (2.f * PI * float(I) / float(SplinterCount)) + FMath::FRandRange(-0.18f, 0.18f);
            const FVector Radial2D(FMath::Cos(Ang), FMath::Sin(Ang), 0.f);
            FTumblingSplinter B;
            B.Pos = Radial2D * FMath::FRandRange(18.f, 70.f) + FVector(0.f, 0.f, FMath::FRandRange(30.f, 110.f));
            B.Vel = Radial2D * FMath::FRandRange(280.f, 760.f) + FVector(0.f, 0.f, FMath::FRandRange(240.f, 580.f));
            B.Rot = FRotator(FMath::FRandRange(-180.f, 180.f), FMath::FRandRange(-180.f, 180.f), FMath::FRandRange(-180.f, 180.f));
            B.AngVel = FRotator(FMath::FRandRange(-680.f, 680.f), FMath::FRandRange(-680.f, 680.f), FMath::FRandRange(-680.f, 680.f));
            const float S = FMath::FRandRange(0.55f, 1.35f);
            B.BaseScale = FVector(S * FMath::FRandRange(0.85f, 1.3f), S * FMath::FRandRange(0.75f, 1.15f), S * FMath::FRandRange(0.85f, 1.25f));
            B.Life = FMath::FRandRange(0.85f, 1.38f);
            B.InstanceIndex = TumblingSplintersISM->AddInstance(FTransform(B.Rot, B.Pos, B.BaseScale), false);
            Splinters.Add(B);
        }
    }
    else
    {
        bSplintersDone = true;
    }

    // 7) Shadow-free cryo detonation flash light + heavy distance-scaled camera shake
    if (FlashLight)
    {
        FlashLight->SetRelativeLocation(FVector(0.f, 0.f, 115.f));
        FlashLight->SetAttenuationRadius(FMath::Min(950.f, BlastRadiusCM * 1.85f));
        FlashLight->SetIntensity(26000.f);
        FlashLight->SetVisibility(true);
    }
    ShakeLocalPlayersNear(World, Origin, BlastRadiusCM * 2.25f, ShakeScale);
    SetLifeSpan(Duration + 0.15f);
}

void ABlueCrystalPulseBurstVFX::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);
    if (!bLaunched || GetNetMode() == NM_DedicatedServer) return;

    Elapsed += DeltaSeconds;

    // 1) Expanding 3D cryo shockwave ring
    if (ShockRing)
    {
        constexpr float RingDur = 0.40f;
        const float T = FMath::Clamp(Elapsed / RingDur, 0.f, 1.f);
        const float Fade = (T < 0.68f) ? 1.f : FMath::Clamp(1.f - (T - 0.68f) / 0.32f, 0.f, 1.f);
        const float R = FMath::Lerp(65.f, BlastRadiusCM * 1.20f, FMath::InterpEaseOut(0.f, 1.f, T, 1.75f));
        ShockRing->SetWorldScale3D(FVector(R / 100.f, R / 100.f, FMath::Lerp(0.85f, 2.15f, T)));
        ShockRing->SetVisibility(Fade > 0.01f);
        if (ShockRingMID)
        {
            ShockRingMID->SetScalarParameterValue(TEXT("WaveProgress"), T);
            ShockRingMID->SetScalarParameterValue(TEXT("Fade"), Fade);
        }
    }

    // 2) Floor sapphire shockwave ring
    if (GroundWaveRing && GroundWaveRing->IsVisible())
    {
        constexpr float WaveDur = 0.36f;
        const float T = FMath::Clamp(Elapsed / WaveDur, 0.f, 1.f);
        const float Ease = 1.f - FMath::Pow(1.f - T, 2.4f);
        const float DiaScale = FMath::Lerp(0.55f, (BlastRadiusCM * 2.25f) / 100.f, Ease);
        GroundWaveRing->SetWorldScale3D(FVector(DiaScale, DiaScale, 1.f));
        const float Op = (T < 0.65f) ? 1.f : FMath::Clamp(1.f - (T - 0.65f) / 0.35f, 0.f, 1.f);
        if (GroundWaveMID)
        {
            GroundWaveMID->SetScalarParameterValue(TEXT("Progress"), T);
            GroundWaveMID->SetScalarParameterValue(TEXT("Opacity"), Op);
        }
        if (T >= 1.f) GroundWaveRing->SetVisibility(false);
    }

    // 3) Outward Niagara cryo wave fade
    if (BurstWaveFX)
    {
        BurstWaveFX->SetVariableFloat(TEXT("User.BurstActive"), Elapsed < 0.36f ? 1.f : 0.f);
        const float MistStr = (Elapsed < 0.75f) ? 1.15f : FMath::Clamp(1.15f * (1.f - (Elapsed - 0.75f) / 0.85f), 0.f, 1.15f);
        BurstWaveFX->SetVariableFloat(TEXT("User.Strength"), MistStr);
    }

    // 4) Shadow-free flash light decay
    if (FlashLight && FlashLight->IsVisible())
    {
        const float A = FMath::Clamp(1.f - Elapsed / 0.42f, 0.f, 1.f);
        const float Lumens = 26000.f * A * A;
        FlashLight->SetIntensity(Lumens);
        if (Lumens <= 180.f) FlashLight->SetVisibility(false);
    }

    // 5) High-velocity radial crystal spears
    if (!bSpearsDone && FlyingSpearsISM && !Spears.IsEmpty())
    {
        bool bDirty = false;
        bool bAnyAlive = false;
        for (FFlyingSpear& Sp : Spears)
        {
            if (!Sp.bActive || Sp.InstanceIndex == INDEX_NONE) continue;
            bAnyAlive = true;
            Sp.Age += DeltaSeconds;
            if (Sp.Age >= Sp.Life || Sp.Pos.Z < FloorLocalZ - 120.f)
            {
                Sp.bActive = false;
                FlyingSpearsISM->UpdateInstanceTransform(Sp.InstanceIndex, FTransform(FQuat::Identity, Sp.Pos, FVector::ZeroVector), false, false, true);
                bDirty = true;
                continue;
            }
            Sp.Vel.Z -= 420.f * DeltaSeconds;
            Sp.Pos += Sp.Vel * DeltaSeconds;
            const float U = FMath::Clamp(Sp.Age / Sp.Life, 0.f, 1.f);
            const float FadeScale = (U < 0.62f) ? 1.f : FMath::Clamp(1.f - (U - 0.62f) / 0.38f, 0.f, 1.f);
            const FRotator DirRot = Sp.Vel.GetSafeNormal(UE_SMALL_NUMBER, FVector::ForwardVector).Rotation();
            FlyingSpearsISM->UpdateInstanceTransform(Sp.InstanceIndex, FTransform(DirRot, Sp.Pos, Sp.BaseScale * FadeScale), false, false, true);
            bDirty = true;
        }
        if (bDirty) FlyingSpearsISM->MarkRenderStateDirty();
        if (!bAnyAlive)
        {
            bSpearsDone = true;
            FlyingSpearsISM->SetVisibility(false);
        }
    }

    // 6) Tumbling 3D crystal splinters with 1-bounce floor physics
    if (!bSplintersDone && TumblingSplintersISM && !Splinters.IsEmpty())
    {
        bool bDirty = false;
        bool bAnyAlive = false;
        for (FTumblingSplinter& B : Splinters)
        {
            if (!B.bActive || B.InstanceIndex == INDEX_NONE) continue;
            bAnyAlive = true;
            B.Age += DeltaSeconds;
            if (B.Age >= B.Life)
            {
                B.bActive = false;
                TumblingSplintersISM->UpdateInstanceTransform(B.InstanceIndex, FTransform(FQuat::Identity, B.Pos, FVector::ZeroVector), false, false, true);
                bDirty = true;
                continue;
            }
            B.Vel.Z -= 1180.f * DeltaSeconds;
            B.Pos += B.Vel * DeltaSeconds;
            B.Rot += B.AngVel * DeltaSeconds;
            if (B.Pos.Z < FloorLocalZ)
            {
                B.Pos.Z = FloorLocalZ;
                if (!B.bBounced && B.Vel.Z < -90.f)
                {
                    B.bBounced = true;
                    B.Vel.Z = -B.Vel.Z * 0.36f;
                    B.Vel.X *= 0.62f;
                    B.Vel.Y *= 0.62f;
                    B.AngVel *= 0.55f;
                }
                else
                {
                    B.Vel = FVector::ZeroVector;
                    B.AngVel = FRotator::ZeroRotator;
                }
            }
            const float U = FMath::Clamp(B.Age / B.Life, 0.f, 1.f);
            const float FadeScale = (U < 0.72f) ? 1.f : FMath::Clamp(1.f - (U - 0.72f) / 0.28f, 0.f, 1.f);
            TumblingSplintersISM->UpdateInstanceTransform(B.InstanceIndex, FTransform(B.Rot, B.Pos, B.BaseScale * FadeScale), false, false, true);
            bDirty = true;
        }
        if (bDirty) TumblingSplintersISM->MarkRenderStateDirty();
        if (!bAnyAlive)
        {
            bSplintersDone = true;
            TumblingSplintersISM->SetVisibility(false);
        }
    }

    if (Elapsed >= Duration)
    {
        Destroy();
    }
}

// ============================================================================
// ABlueCrystalNeedleProjectile — Fast Hover-Launched Sapphire Needle
// ============================================================================
ABlueCrystalNeedleProjectile::ABlueCrystalNeedleProjectile()
{
    PrimaryActorTick.bCanEverTick = true;
    bReplicates = true;
    SetReplicateMovement(true);
    SetNetUpdateFrequency(40.f);

    RootScene = CreateDefaultSubobject<USceneComponent>(TEXT("RootScene"));
    RootComponent = RootScene;

    NeedleMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("NeedleMesh"));
    NeedleMesh->SetupAttachment(RootScene);
    ConfigureVfxPrimitive(NeedleMesh, 5500.f);
}

void ABlueCrystalNeedleProjectile::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
    Super::GetLifetimeReplicatedProps(OutLifetimeProps);
    DOREPLIFETIME(ABlueCrystalNeedleProjectile, ReplicatedVelocity);
    DOREPLIFETIME(ABlueCrystalNeedleProjectile, ImpactPoint);
    DOREPLIFETIME(ABlueCrystalNeedleProjectile, ImpactNormal);
    DOREPLIFETIME(ABlueCrystalNeedleProjectile, GravityScale);
    DOREPLIFETIME(ABlueCrystalNeedleProjectile, BornAt);
    DOREPLIFETIME(ABlueCrystalNeedleProjectile, ImpactAt);
    DOREPLIFETIME(ABlueCrystalNeedleProjectile, bImpacted);
}

void ABlueCrystalNeedleProjectile::BeginPlay()
{
    Super::BeginPlay();
    SimVelocity = FVector(ReplicatedVelocity);
    if (GetNetMode() == NM_DedicatedServer) return;

    if (!NeedleMeshAsset)
        NeedleMeshAsset = LoadObject<UStaticMesh>(nullptr, NeedleMeshPath);
    if (NeedleMesh && NeedleMeshAsset && !NeedleMesh->GetStaticMesh())
        NeedleMesh->SetStaticMesh(NeedleMeshAsset);
    if (!ImpactSound)
        ImpactSound = LoadObject<USoundBase>(nullptr, IceImpactSoundPath);
    if (!ImpactFX)
        ImpactFX = LoadObject<UParticleSystem>(nullptr, IceImpactParticlePath);
    if (!ShatterShardMesh)
        ShatterShardMesh = LoadObject<UStaticMesh>(nullptr, IceShardMeshPath);
    if (!ShatterCrystalMaterial)
        ShatterCrystalMaterial = LoadObject<UMaterialInterface>(nullptr, ResearcherCrystalMatPath);
    if (!ShatterCrystalMaterial)
        ShatterCrystalMaterial = LoadObject<UMaterialInterface>(nullptr, IceHeartMatPath);
}

double ABlueCrystalNeedleProjectile::Clock() const
{
    const UWorld* World = GetWorld();
    if (!World) return 0.0;
    const AGameStateBase* GS = World->GetGameState();
    return GS ? GS->GetServerWorldTimeSeconds() : World->GetTimeSeconds();
}

void ABlueCrystalNeedleProjectile::Launch(
    APawn* Source,
    const FVector& InLaunchVelocity,
    float InDamage,
    float InGravityScale)
{
    SetOwner(Source);
    SetInstigator(Source);
    DamageSource = Source;
    DamageController = Source ? Source->GetController() : nullptr;
    SimVelocity = InLaunchVelocity;
    ReplicatedVelocity = InLaunchVelocity;
    GravityScale = FMath::Clamp(InGravityScale, 0.f, 0.5f);
    DamageAmount = FMath::Max(1.f, InDamage);
    BornAt = Clock();
    ImpactAt = -1.0;
    bImpacted = false;
    if (!SimVelocity.IsNearlyZero())
    {
        SetActorRotation(SimVelocity.Rotation());
    }
    SetLifeSpan(2.8f);
    ForceNetUpdate();
}

bool ABlueCrystalNeedleProjectile::SweepFlight(
    UWorld* World,
    const AActor* Ignore,
    const AActor* Shooter,
    const FVector& Start,
    const FVector& End,
    FHitResult& OutHit)
{
    if (!World) return false;
    FCollisionQueryParams Query(SCENE_QUERY_STAT(BlueCrystalNeedleFlight), false, Ignore);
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
        // Never collide with allied monsters or neutral pawns in flight
        if (Pawn && !bOpponentBody) continue;
        if (!bFound || Contact.Time < OutHit.Time)
        {
            OutHit = Contact;
            bFound = true;
        }
    }
    return bFound;
}

void ABlueCrystalNeedleProjectile::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);

    if (HasAuthority() && !bImpacted)
    {
        float Remaining = FMath::Max(DeltaSeconds, 0.f);
        const FVector Gravity(0.f, 0.f, GetWorld()->GetGravityZ() * GravityScale);

        while (Remaining > UE_SMALL_NUMBER && !bImpacted)
        {
            const float Dt = FMath::Min(Remaining, 1.f / 60.f);
            Remaining -= Dt;

            const FVector Start = GetActorLocation();
            const FVector End = Start + SimVelocity * Dt + Gravity * (0.5f * Dt * Dt);
            FHitResult Hit;
            if (SweepFlight(GetWorld(), this, DamageSource.Get(), Start, End, Hit))
            {
                ExecuteImpact(Hit);
                break;
            }
            SetActorLocation(End);
            SimVelocity += Gravity * Dt;
            if (!SimVelocity.IsNearlyZero())
            {
                SetActorRotation(SimVelocity.Rotation());
            }
        }

        if (!bImpacted && (Clock() - BornAt) >= 2.2)
        {
            ExecuteTimeoutImpact();
        }
    }

    Present(DeltaSeconds);
}

void ABlueCrystalNeedleProjectile::ExecuteImpact(const FHitResult& Hit)
{
    if (!HasAuthority() || bImpacted) return;
    bImpacted = true;
    ImpactAt = Clock();
    ImpactPoint = Hit.ImpactPoint;
    ImpactNormal = Hit.ImpactNormal.GetSafeNormal(UE_SMALL_NUMBER, -SimVelocity.GetSafeNormal());
    SetActorLocation(Hit.ImpactPoint);
    ForceNetUpdate();
    SetLifeSpan(0.75f);

    AActor* HitActor = Hit.GetActor();
    if (!IsValid(HitActor) || HitActor == DamageSource.Get()) return;

    const FVector HitDir = SimVelocity.GetSafeNormal(UE_SMALL_NUMBER, GetActorForwardVector());
    AActor* Causer = DamageSource.IsValid() ? DamageSource.Get() : static_cast<AActor*>(this);

    if (auto* Wall = Cast<AFPSIceWall>(HitActor); Wall && Wall->IsSolid())
    {
        UGameplayStatics::ApplyPointDamage(Wall, DamageAmount * 1.15f, HitDir, Hit, DamageController.Get(), Causer, UEnemyRangedDamage::StaticClass());
        return;
    }

    if (auto* VictimPawn = Cast<APawn>(HitActor); VictimPawn && MonsterTargeting::IsLivingOpponent(VictimPawn) && VictimPawn->CanBeDamaged())
    {
        const auto* Vitals = VictimPawn->FindComponentByClass<UFPSCombatHealthComponent>();
        const float HealthBefore = Vitals ? Vitals->Health : 0.f;
        const float Applied = UGameplayStatics::ApplyPointDamage(
            VictimPawn, DamageAmount, HitDir, Hit, DamageController.Get(), Causer, UEnemyRangedDamage::StaticClass());
        const bool bLanded = Vitals ? (!Vitals->IsDead() && Vitals->Health < HealthBefore) : (Applied > 0.f);
        if (bLanded && !MonsterTargeting::IsDownedArtisan(VictimPawn))
        {
            if (auto* VictimChar = Cast<ACharacter>(VictimPawn))
            {
                const FVector Push2D = HitDir.GetSafeNormal2D(UE_SMALL_NUMBER, GetActorForwardVector());
                VictimChar->LaunchCharacter(Push2D * 185.f + FVector(0.f, 0.f, 55.f), false, false);
            }
        }
    }
}

void ABlueCrystalNeedleProjectile::ExecuteTimeoutImpact()
{
    if (!HasAuthority() || bImpacted) return;
    bImpacted = true;
    ImpactAt = Clock();
    ImpactPoint = GetActorLocation();
    ImpactNormal = FVector::UpVector;
    ForceNetUpdate();
    SetLifeSpan(0.6f);
}

void ABlueCrystalNeedleProjectile::Present(float DeltaSeconds)
{
    if (GetNetMode() == NM_DedicatedServer) return;
    const double Now = Clock();

    if (bImpacted)
    {
        if (NeedleMesh) NeedleMesh->SetVisibility(false, false);
        if (!bImpactPresented)
        {
            bImpactPresented = true;
            if (ImpactAt <= 0.0 || (Now - ImpactAt) < 0.45)
            {
                const FVector Loc = FVector(ImpactPoint).IsNearlyZero() ? GetActorLocation() : FVector(ImpactPoint);
                const FVector Norm = FVector(ImpactNormal).GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);
                if (ImpactSound)
                {
                    PlaySpatializedCrystalSound(this, ImpactSound, Loc, 0.88f, FMath::FRandRange(0.94f, 1.08f), 1600.f);
                }
                if (UWorld* World = GetWorld())
                {
                    // Reference magic IceSpike shatter VFX: Fluid Cold Impact + P_IceSpikeImpact + 12 sapphire AFPSIceSpikeFragments
                    if (auto* Fluid = World->GetSubsystem<UFluidPresentationSubsystem>())
                    {
                        Fluid->EmitColdImpact(Loc, Norm);
                    }
                    if (ImpactFX)
                    {
                        UGameplayStatics::SpawnEmitterAtLocation(World, ImpactFX, Loc, Norm.Rotation(), FVector(1.02f), true, EPSCPoolMethod::AutoRelease);
                    }
                    if (ShatterShardMesh && ShatterCrystalMaterial)
                    {
                        FActorSpawnParameters SP;
                        SP.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
                        if (auto* Frags = World->SpawnActor<AFPSIceSpikeFragments>(Loc, FRotator::ZeroRotator, SP))
                        {
                            Frags->Setup(ShatterShardMesh, ShatterCrystalMaterial, Norm);
                            Frags->ForEachComponent<UStaticMeshComponent>(false, [](UStaticMeshComponent* Comp)
                            {
                                ConfigureVfxPrimitive(Comp, 4500.f);
                            });
                        }
                    }
                }
            }
        }
        return;
    }

    // Crisp visual spin along needle roll axis during flight
    if (NeedleMesh)
    {
        NeedleMesh->AddLocalRotation(FRotator(0.f, 0.f, 720.f * DeltaSeconds));
    }
}

// ============================================================================
// ABlueCrystalVeinSpike — Absolute-Zero-Inspired Glacier-Crystal Vein Eruption
// ============================================================================
ABlueCrystalVeinSpike::ABlueCrystalVeinSpike()
{
    PrimaryActorTick.bCanEverTick = true;
    bReplicates = true;
    SetReplicateMovement(false);
    SetNetUpdateFrequency(20.f);

    RootScene = CreateDefaultSubobject<USceneComponent>(TEXT("RootScene"));
    RootComponent = RootScene;

    HeroSpireMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("HeroSpireMesh"));
    HeroSpireMesh->SetupAttachment(RootScene);
    HeroSpireMesh->SetMobility(EComponentMobility::Movable);
    ConfigureVfxPrimitive(HeroSpireMesh, 6500.f);
    HeroSpireMesh->SetVisibility(false);

    FangSpireISM = CreateDefaultSubobject<UInstancedStaticMeshComponent>(TEXT("FangSpireISM"));
    FangSpireISM->SetupAttachment(RootScene);
    FangSpireISM->SetMobility(EComponentMobility::Movable);
    ConfigureVfxPrimitive(FangSpireISM, 6000.f);
    FangSpireISM->SetCullDistances(0, 6000);
    FangSpireISM->SetVisibility(false);

    SplinterISM = CreateDefaultSubobject<UInstancedStaticMeshComponent>(TEXT("SplinterISM"));
    SplinterISM->SetupAttachment(RootScene);
    SplinterISM->SetMobility(EComponentMobility::Movable);
    ConfigureVfxPrimitive(SplinterISM, 4500.f);
    SplinterISM->SetCullDistances(0, 4500);
    SplinterISM->SetVisibility(false);

    WarningRing = CreateDefaultSubobject<UDynamicMeshComponent>(TEXT("WarningRing"));
    WarningRing->SetupAttachment(RootScene);
    WarningRing->SetAbsolute(true, true, true);
    ConfigureVfxPrimitive(WarningRing, 5500.f);
    WarningRing->SetVisibility(false);

    FlashLight = CreateDefaultSubobject<UPointLightComponent>(TEXT("FlashLight"));
    FlashLight->SetupAttachment(RootScene);
    FlashLight->SetLightColor(FLinearColor(0.32f, 0.84f, 1.f));
    FlashLight->SetCastShadows(false);
    FlashLight->SetCastVolumetricShadow(false);
    FlashLight->SetVolumetricScatteringIntensity(0.f);
    FlashLight->MaxDrawDistance = 4200.f;
    FlashLight->MaxDistanceFadeRange = 600.f;
    FlashLight->SetIntensity(0.f);
    FlashLight->SetVisibility(false);
}

void ABlueCrystalVeinSpike::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
    Super::GetLifetimeReplicatedProps(OutLifetimeProps);
    DOREPLIFETIME(ABlueCrystalVeinSpike, GroundNormal);
    DOREPLIFETIME(ABlueCrystalVeinSpike, WarningSeconds);
    DOREPLIFETIME(ABlueCrystalVeinSpike, ImpactRadius);
    DOREPLIFETIME(ABlueCrystalVeinSpike, VisualScale);
    DOREPLIFETIME(ABlueCrystalVeinSpike, RandomYaw);
    DOREPLIFETIME(ABlueCrystalVeinSpike, ArmedAt);
    DOREPLIFETIME(ABlueCrystalVeinSpike, EruptAt);
    DOREPLIFETIME(ABlueCrystalVeinSpike, bErupted);
    DOREPLIFETIME(ABlueCrystalVeinSpike, bShatterDetonated);
}

void ABlueCrystalVeinSpike::BeginPlay()
{
    Super::BeginPlay();
    if (GetNetMode() == NM_DedicatedServer) return;

    if (!WarningRingMaterial)
        WarningRingMaterial = ADemolisherBombProjectile::ResolveWarningZoneMaterial();
    if (WarningRing && WarningRingMaterial)
        WarningRing->SetMaterial(0, WarningRingMaterial);
    if (!EruptSound)
        EruptSound = LoadObject<USoundBase>(nullptr, IceImpactSoundPath);
    if (!ShatterFX)
        ShatterFX = LoadObject<UParticleSystem>(nullptr, IceImpactParticlePath);
}

void ABlueCrystalVeinSpike::EndPlay(const EEndPlayReason::Type Reason)
{
    ClearWindupVisuals();
    if (WarningRing) WarningRing->SetVisibility(false);
    if (FrostSurface) FrostSurface->SetVisibility(false);
    if (ShockRing) ShockRing->SetVisibility(false);
    Super::EndPlay(Reason);
}

double ABlueCrystalVeinSpike::Clock() const
{
    const UWorld* World = GetWorld();
    if (!World) return 0.0;
    const AGameStateBase* GS = World->GetGameState();
    return GS ? GS->GetServerWorldTimeSeconds() : World->GetTimeSeconds();
}

void ABlueCrystalVeinSpike::ArmVeinSpike(
    APawn* Source,
    const FVector& InGroundNormal,
    float InWarningSeconds,
    float InDamage,
    float InRadiusCM,
    float InScale)
{
    SetOwner(Source);
    SetInstigator(Source);
    DamageSource = Source;
    DamageController = Source ? Source->GetController() : nullptr;
    GroundNormal = InGroundNormal.GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);
    WarningSeconds = FMath::Clamp(InWarningSeconds, 0.30f, 2.5f);
    DamageAmount = FMath::Max(1.f, InDamage);
    ImpactRadius = FMath::Clamp(InRadiusCM, 85.f, 260.f);
    VisualScale = FMath::Clamp(InScale, 0.55f, 1.35f);
    RandomYaw = FMath::FRandRange(0.f, 360.f);
    ArmedAt = Clock();
    EruptAt = -1.0;
    bErupted = false;
    bShatterDetonated = false;

    const float TotalLife = WarningSeconds + EruptRiseSeconds + HoldSeconds + ShatterCollapseSeconds + FrostLingerAfterShatter + 0.35f;
    SetLifeSpan(TotalLife);
    ForceNetUpdate();
}

void ABlueCrystalVeinSpike::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);

    if (HasAuthority() && !bErupted && ArmedAt > 0.0)
    {
        if ((Clock() - ArmedAt) >= double(WarningSeconds))
        {
            ExecuteEruption();
            if (GetNetMode() == NM_DedicatedServer)
            {
                SetActorTickEnabled(false);
                return;
            }
        }
    }

    Present(DeltaSeconds);
}

void ABlueCrystalVeinSpike::ExecuteEruption()
{
    if (!HasAuthority() || bErupted || !GetWorld()) return;
    bErupted = true;
    EruptAt = Clock();

    const FVector Origin = GetActorLocation();
    const FVector Norm = FVector(GroundNormal).GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);
    AActor* Causer = DamageSource.IsValid() ? DamageSource.Get() : static_cast<AActor*>(this);

    // 1) Absolute Zero IceWall shatter dominance: heavily shatter overlapping solid IceWalls
    {
        TArray<FOverlapResult> WallOverlaps;
        FCollisionQueryParams WallQuery(SCENE_QUERY_STAT(CrystalVeinIceWalls), false, this);
        if (DamageSource.IsValid()) WallQuery.AddIgnoredActor(DamageSource.Get());
        FCollisionObjectQueryParams WallObj;
        WallObj.AddObjectTypesToQuery(ECC_WorldDynamic);
        WallObj.AddObjectTypesToQuery(ECC_WorldStatic);
        TSet<TWeakObjectPtr<AFPSIceWall>> HitWalls;
        if (GetWorld()->OverlapMultiByObjectType(WallOverlaps, Origin + FVector(0.f, 0.f, 45.f), FQuat::Identity, WallObj, FCollisionShape::MakeSphere(ImpactRadius), WallQuery))
        {
            for (const FOverlapResult& Ov : WallOverlaps)
            {
                if (auto* Wall = Cast<AFPSIceWall>(Ov.GetActor()); Wall && Wall->IsSolid() && !HitWalls.Contains(Wall))
                {
                    HitWalls.Add(Wall);
                    const FVector Push = (Wall->GetActorLocation() - Origin).GetSafeNormal2D(UE_SMALL_NUMBER, FVector::ForwardVector);
                    FHitResult Hit(Wall, Cast<UPrimitiveComponent>(Wall->GetRootComponent()), Wall->GetActorLocation(), -Push);
                    UGameplayStatics::ApplyPointDamage(Wall, DamageAmount * 1.65f, Push, Hit, DamageController.Get(), Causer, UEnemyRangedDamage::StaticClass());
                    bShatterDetonated = true;
                }
            }
        }
    }

    // 2) Hostile-only AoE eruption with upward launch & 5s Slow debuff (ZERO monster friendly fire; cover & IceWall occluded)
    TArray<APawn*> AreaOpponents;
    MonsterTargeting::GatherAreaOpponents(GetWorld(), Origin, ImpactRadius + 75.f, AreaOpponents);

    FCollisionQueryParams OcclusionQuery(SCENE_QUERY_STAT(CrystalVeinOcclusion), false, this);
    if (DamageSource.IsValid()) OcclusionQuery.AddIgnoredActor(DamageSource.Get());
    for (APawn* Opp : AreaOpponents)
        if (IsValid(Opp)) OcclusionQuery.AddIgnoredActor(Opp);

    for (APawn* Candidate : AreaOpponents)
    {
        if (!IsValid(Candidate) || Candidate == DamageSource.Get() || !Candidate->CanBeDamaged()) continue;
        if (!MonsterTargeting::IsLivingOpponent(Candidate)) continue;

        const APawn* Body = MonsterTargeting::ContactBody(Candidate);
        float BodyRadius = 0.f, BodyHalfH = 0.f;
        if (Body) Body->GetSimpleCollisionCylinder(BodyRadius, BodyHalfH);
        const FVector BodyLoc = Body ? Body->GetActorLocation() : Candidate->GetActorLocation();
        const FVector FeetLoc = BodyLoc - FVector(0.f, 0.f, BodyHalfH);
        if (FMath::Abs(FeetLoc.Z - Origin.Z) > 170.f) continue;

        const float Dist2D = FMath::Max(0.f, FVector::Dist2D(BodyLoc, Origin) - BodyRadius);
        if (Dist2D > ImpactRadius) continue;

        const FVector ContactPt = FeetLoc + FVector(0.f, 0.f, 45.f);
        FHitResult BlockHit;
        if (MagicOcclusion::TraceBlocker(GetWorld(), Origin + Norm * 22.f, ContactPt, OcclusionQuery, BlockHit, Causer))
            continue;

        FVector PushDir = (BodyLoc - Origin).GetSafeNormal2D();
        if (PushDir.IsNearlyZero()) PushDir = FVector::ForwardVector;

        const auto* Vitals = Candidate->FindComponentByClass<UFPSCombatHealthComponent>();
        const float HealthBefore = Vitals ? Vitals->Health : 0.f;
        FHitResult Hit(Candidate, Cast<UPrimitiveComponent>(Candidate->GetRootComponent()), ContactPt, -PushDir);
        Hit.TraceStart = Origin + Norm * 20.f;
        Hit.TraceEnd = ContactPt;

        const float Applied = UGameplayStatics::ApplyPointDamage(
            Candidate, DamageAmount, PushDir, Hit, DamageController.Get(), Causer, UEnemyRangedDamage::StaticClass());
        const bool bLanded = Vitals ? (!Vitals->IsDead() && Vitals->Health < HealthBefore) : (Applied > 0.f);
        if (IsValid(Candidate) && bLanded && !MonsterTargeting::IsDownedArtisan(Candidate))
        {
            if (auto* VictimChar = Cast<ACharacter>(Candidate))
            {
                VictimChar->LaunchCharacter(PushDir * 270.f + FVector(0.f, 0.f, 255.f), false, false);
            }
            // Apply 5s Slow debuff (no Chill/Freeze)
            if (auto* Status = UCombatStatusFormula::GetOrAdd(Candidate))
            {
                Status->AddSlow(5.0f, 0.35f);
            }
        }
    }

    ForceNetUpdate();
}

void ABlueCrystalVeinSpike::BuildWindupVisuals()
{
    if (bWarningVisualsBuilt || GetNetMode() == NM_DedicatedServer || !GetWorld()) return;
    bWarningVisualsBuilt = true;

    const FVector Origin = GetActorLocation();
    const FVector Norm = FVector(GroundNormal).GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);

    // 1) Tactical combat ground warning ring (exact ImpactRadius telegraph)
    if (WarningRing && WarningRingMaterial)
    {
        ADemolisherBombProjectile::BuildGroundWarningSurface(
            GetWorld(), this, Origin, Norm, false, ImpactRadius, WarningRing);
    }

    // 2) Absolute Zero terrain-conforming arcane cryo sigil (14x3 lightweight tessellation: -65% traces on 4-spike casts!)
    if (UMaterialInterface* SigilMat = LoadObject<UMaterialInterface>(nullptr, FrostSurfaceMesh::SigilMaterialPath))
    {
        WindupSigil = FrostSurfaceMesh::BuildConformingDisc(
            this, RootScene, nullptr,
            Origin, FVector::ForwardVector,
            ImpactRadius * 1.12f, ImpactRadius * 1.12f,
            SigilMat, WindupSigilMID, 14, 3, true, 3.6f);
        if (WindupSigil) ConfigureVfxPrimitive(WindupSigil, 5500.f);
        if (WindupSigilMID)
        {
            WindupSigilMID->SetScalarParameterValue(TEXT("Progress"), 0.f);
            WindupSigilMID->SetScalarParameterValue(TEXT("Fade"), 0.65f);
            WindupSigilMID->SetScalarParameterValue(TEXT("Synergy"), 1.f);
            WindupSigilMID->SetScalarParameterValue(TEXT("ColorSeed"), RandomYaw * 0.27f);
        }
    }

    // 3) Absolute Zero inward-suction cryo mist pulling cold energy into the floor fracture
    if (UNiagaraSystem* MistSys = LoadObject<UNiagaraSystem>(nullptr, FrostSurfaceMesh::InwardMistPath))
    {
        InwardMistFX = UNiagaraFunctionLibrary::SpawnSystemAtLocation(
            GetWorld(), MistSys, Origin, FRotator::ZeroRotator, FVector::OneVector, false, false);
        if (InwardMistFX)
        {
            InwardMistFX->SetCastShadow(false);
            InwardMistFX->SetVariablePosition(TEXT("User.Center"), Origin);
            InwardMistFX->SetVariableFloat(TEXT("User.Progress"), 0.f);
            InwardMistFX->SetVariableFloat(TEXT("User.Strength"), 0.78f);
            InwardMistFX->SetVariableFloat(TEXT("User.Radius"), ImpactRadius * 1.15f);
            InwardMistFX->SetVariableFloat(TEXT("User.Synergy"), 1.f);
            InwardMistFX->Activate(true);
        }
    }
}

void ABlueCrystalVeinSpike::ClearWindupVisuals()
{
    if (WarningRing) WarningRing->SetVisibility(false);
    if (WindupSigil) WindupSigil->SetVisibility(false);
    if (InwardMistFX)
    {
        InwardMistFX->SetVariableFloat(TEXT("User.Strength"), 0.f);
        InwardMistFX->Deactivate();
        InwardMistFX->DestroyComponent();
        InwardMistFX = nullptr;
    }
}

void ABlueCrystalVeinSpike::BuildEruptionVisuals(bool bLateJoin)
{
    UWorld* World = GetWorld();
    if (GetNetMode() == NM_DedicatedServer || !World) return;

    const FVector Origin = GetActorLocation();
    const FVector Norm = FVector(GroundNormal).GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);
    const int32 Seed = int32(FMath::RoundToInt(RandomYaw * 137.f)) ^ int32(FMath::RoundToInt(Origin.X * 7.f + Origin.Y * 19.f));
    FRandomStream Rng(Seed);

    // 1) Absolute Zero terrain-conforming frost ice sheet lingering beneath the erupting glacier cluster
    if (UMaterialInterface* FrostMat = LoadObject<UMaterialInterface>(nullptr, FrostSurfaceMesh::SheetMaterialPath))
    {
        FrostSurface = FrostSurfaceMesh::BuildConformingDisc(
            this, RootScene, nullptr,
            Origin, FVector::ForwardVector,
            ImpactRadius * 1.18f, ImpactRadius * 1.18f,
            FrostMat, FrostMID, 24, 5, true, 4.0f);
        if (FrostSurface) ConfigureVfxPrimitive(FrostSurface, 5800.f);
        if (FrostMID)
        {
            FrostMID->SetScalarParameterValue(TEXT("Fade"), 1.f);
            FrostMID->SetScalarParameterValue(TEXT("RevealRadius"), bLateJoin ? 1.10f : 0.08f);
            FrostMID->SetScalarParameterValue(TEXT("FrostDensity"), 0.92f);
            FrostMID->SetScalarParameterValue(TEXT("EmissiveBoost"), bLateJoin ? 0.16f : 1.75f);
        }
    }

    // 2) Absolute Zero expanding 3D cryo shockwave ring (skipped for late joiners)
    if (!bLateJoin)
    {
        if (UMaterialInterface* ShockMat = LoadObject<UMaterialInterface>(nullptr, FrostSurfaceMesh::ShockRingMaterialPath))
        {
            ShockRing = FrostSurfaceMesh::BuildShockRing(this, RootScene, Origin + Norm * 5.f, ShockMat, ShockRingMID, 40);
            if (ShockRing)
            {
                ConfigureVfxPrimitive(ShockRing, 5500.f);
                ShockRing->SetWorldScale3D(FVector(0.35f, 0.35f, 0.72f));
            }
            if (ShockRingMID)
            {
                ShockRingMID->SetScalarParameterValue(TEXT("WaveProgress"), 0.f);
                ShockRingMID->SetScalarParameterValue(TEXT("Fade"), 1.f);
                ShockRingMID->SetScalarParameterValue(TEXT("Intensity"), bShatterDetonated ? 3.8f : 3.1f);
            }
        }
    }

    // 3) Pure deep sapphire blue crystal material (M_BlueCrystalSpider_Crystal, ISM-enabled IOR=1.544 quartz)
    //    Keeps sculpted Absolute Zero glacier-spire meshes while shading them as genuine midnight-sapphire crystal!
    UMaterialInterface* CoreBaseMat = LoadObject<UMaterialInterface>(nullptr, BlueCrystalMatPath);
    if (!CoreBaseMat) CoreBaseMat = LoadObject<UMaterialInterface>(nullptr, ResearcherCrystalMatPath);
    if (!CoreBaseMat) CoreBaseMat = LoadObject<UMaterialInterface>(nullptr, IceHeartMatPath);
    if (CoreBaseMat)
    {
        SpireMID = UMaterialInstanceDynamic::Create(CoreBaseMat, this);
        if (SpireMID)
        {
            SpireMID->SetScalarParameterValue(TEXT("BaseRoughness"), 0.26f);
            SpireMID->SetScalarParameterValue(TEXT("RootFrostAmt"), 0.22f);
            SpireMID->SetScalarParameterValue(TEXT("EmissiveStrength"), bLateJoin ? 0.68f : 1.95f);
        }
    }
    UMaterialInterface* ActiveCoreMat = SpireMID ? static_cast<UMaterialInterface*>(SpireMID.Get()) : CoreBaseMat;

    // 4) Central Sculpted Hero Spire Monolith (SM_AZ_GlacierSpire_01..03, pivot at Z=0, +Z = 1.0 m tall, -14 cm skirt)
    const int32 HeroIdx = FMath::Abs(Seed) % 3;
    UStaticMesh* HeroAsset = LoadObject<UStaticMesh>(nullptr, AzGlacierSpirePaths[HeroIdx]);
    if (!HeroAsset) HeroAsset = LoadObject<UStaticMesh>(nullptr, VeinSpikeMeshPath);

    const FVector UpDir = FMath::Lerp(FVector::UpVector, Norm, 0.35f).GetSafeNormal();
    const FQuat AlignUp = FQuat::FindBetweenNormals(FVector::UpVector, UpDir);
    const float TiltAng = Rng.FRandRange(0.f, 2.f * PI);
    const FVector TiltAxis = FVector::CrossProduct(UpDir, FVector(FMath::Cos(TiltAng), FMath::Sin(TiltAng), 0.f)).GetSafeNormal(UE_SMALL_NUMBER, FVector::RightVector);
    HeroBaseRot = (FQuat(TiltAxis, FMath::DegreesToRadians(Rng.FRandRange(5.f, 11.f))) * FQuat(UpDir, FMath::DegreesToRadians(RandomYaw)) * AlignUp).GetNormalized();
    HeroBaseOffset = -UpDir * 8.f;
    const float HeroW = VisualScale * Rng.FRandRange(1.12f, 1.38f);
    const float HeroH = VisualScale * Rng.FRandRange(1.85f, 2.28f);
    HeroFullScale = FVector(HeroW, HeroW * Rng.FRandRange(0.92f, 1.08f), HeroH);

    if (HeroSpireMesh && HeroAsset)
    {
        HeroSpireMesh->SetStaticMesh(HeroAsset);
        if (ActiveCoreMat) HeroSpireMesh->SetMaterial(0, ActiveCoreMat);
        HeroSpireMesh->SetRelativeLocationAndRotation(HeroBaseOffset, HeroBaseRot.Rotator());
        HeroSpireMesh->SetRelativeScale3D(bLateJoin ? HeroFullScale : FVector(0.01f));
        HeroSpireMesh->SetVisibility(true);
    }

    // 5) 4 Angled Radial Glacier Fang Clusters in a single batched ISM (splayed 28..46 deg around the central monolith)
    UStaticMesh* FangAsset = LoadObject<UStaticMesh>(nullptr, AzIceFangClusterPath);
    if (!FangAsset) FangAsset = LoadObject<UStaticMesh>(nullptr, VeinSpikeMeshPath);
    FangSpecs.Reset();
    if (FangSpireISM && FangAsset)
    {
        FangSpireISM->SetStaticMesh(FangAsset);
        if (ActiveCoreMat) FangSpireISM->SetMaterial(0, ActiveCoreMat);
        FangSpireISM->ClearInstances();
        constexpr int32 FangCount = 4;
        FangSpecs.Reserve(FangCount);
        const float StartAng = FMath::DegreesToRadians(RandomYaw) + Rng.FRandRange(0.f, 0.7f);
        for (int32 K = 0; K < FangCount; ++K)
        {
            const float Ang = StartAng + (2.f * PI * float(K) / float(FangCount)) + Rng.FRandRange(-0.24f, 0.24f);
            const FVector Radial(FMath::Cos(Ang), FMath::Sin(Ang), 0.f);
            const FVector Tang = FVector::CrossProduct(UpDir, Radial).GetSafeNormal(UE_SMALL_NUMBER, FVector::RightVector);
            const float TiltDeg = Rng.FRandRange(28.f, 46.f);

            FFangSpec F;
            F.LocalOffset = Radial * (Rng.FRandRange(28.f, 52.f) * VisualScale) - UpDir * 9.f;
            F.LocalRot = (FQuat(Tang, FMath::DegreesToRadians(TiltDeg)) * FQuat(UpDir, FMath::DegreesToRadians(Rng.FRandRange(0.f, 360.f))) * AlignUp).GetNormalized();
            const float FW = VisualScale * Rng.FRandRange(0.88f, 1.24f);
            const float FH = VisualScale * Rng.FRandRange(0.95f, 1.48f);
            F.FullScale = FVector(FW, FW * Rng.FRandRange(0.9f, 1.12f), FH);
            F.InstanceIndex = FangSpireISM->AddInstance(FTransform(F.LocalRot, F.LocalOffset, bLateJoin ? F.FullScale : FVector(0.01f)), false);
            FangSpecs.Add(F);
        }
        FangSpireISM->SetVisibility(true);
    }

    // 6) Immediate Eruption Burst VFX + Audio + 18 Tumbling 3D IceShard Splinters (skipped for late joiners)
    if (!bLateJoin)
    {
        if (EruptSound)
        {
            PlaySpatializedCrystalSound(this, EruptSound, Origin, 0.98f, FMath::FRandRange(0.86f, 0.98f), 2000.f);
        }
        if (auto* Fluid = World->GetSubsystem<UFluidPresentationSubsystem>())
        {
            Fluid->EmitColdImpact(Origin + Norm * 28.f, Norm);
        }
        if (ShatterFX)
        {
            const float BurstScale = (bShatterDetonated ? 1.85f : 1.42f) * VisualScale;
            UGameplayStatics::SpawnEmitterAtLocation(World, ShatterFX, Origin + Norm * 36.f, Norm.Rotation(), FVector(BurstScale), true, EPSCPoolMethod::AutoRelease);
        }
        if (UNiagaraSystem* SlamSys = LoadObject<UNiagaraSystem>(nullptr, IceWallLandingNiagaraPath))
        {
            if (UNiagaraComponent* FX = UNiagaraFunctionLibrary::SpawnSystemAtLocation(
                this, SlamSys, Origin + Norm * 6.f, FRotator::ZeroRotator,
                FVector(1.05f * VisualScale), true, true, ENCPoolMethod::AutoRelease))
            {
                FX->SetCastShadow(false);
                FX->SetVariableVec3(TEXT("User.WallSize"), FVector(140.f, ImpactRadius * 1.45f, 155.f));
                FX->SetVariableFloat(TEXT("User.DustCount"), 24.f);
                FX->SetVariableFloat(TEXT("User.MistCount"), 16.f);
                FX->SetVariableFloat(TEXT("User.DetailReduction"), 0.f);
            }
        }

        // 18 tumbling 3D sapphire blue crystal splinters in 1 ISM draw call
        UStaticMesh* ShardMesh = LoadObject<UStaticMesh>(nullptr, IceShardMeshPath);
        UMaterialInterface* SplinterMat = ActiveCoreMat;
        if (!SplinterMat) SplinterMat = LoadObject<UMaterialInterface>(nullptr, IceHeartMatPath);
        if (SplinterISM && ShardMesh)
        {
            SplinterISM->SetStaticMesh(ShardMesh);
            if (SplinterMat) SplinterISM->SetMaterial(0, SplinterMat);
            SplinterISM->ClearInstances();
            Splinters.Reset();
            constexpr int32 SplinterCount = 18;
            Splinters.Reserve(SplinterCount);
            for (int32 K = 0; K < SplinterCount; ++K)
            {
                const float Ang = Rng.FRandRange(0.f, 2.f * PI);
                const float OutSpd = Rng.FRandRange(150.f, 440.f);
                FEruptSplinter Sp;
                Sp.Pos = FVector(FMath::Cos(Ang) * Rng.FRandRange(8.f, 45.f), FMath::Sin(Ang) * Rng.FRandRange(8.f, 45.f), Rng.FRandRange(14.f, 65.f));
                Sp.Vel = FVector(FMath::Cos(Ang) * OutSpd, FMath::Sin(Ang) * OutSpd, Rng.FRandRange(240.f, 560.f));
                Sp.Rot = FRotator(Rng.FRandRange(-180.f, 180.f), Rng.FRandRange(-180.f, 180.f), Rng.FRandRange(-180.f, 180.f));
                Sp.AngVel = FRotator(Rng.FRandRange(-580.f, 580.f), Rng.FRandRange(-580.f, 580.f), Rng.FRandRange(-580.f, 580.f));
                Sp.Scale = Rng.FRandRange(0.48f, 1.18f) * VisualScale;
                Sp.Life = Rng.FRandRange(0.58f, 1.02f);
                Sp.InstanceIndex = SplinterISM->AddInstance(FTransform(Sp.Rot, Sp.Pos, FVector(Sp.Scale)), false);
                Splinters.Add(Sp);
            }
            SplinterISM->SetVisibility(true);
            bSplintersDone = false;
        }
        else
        {
            bSplintersDone = true;
        }

        if (FlashLight)
        {
            FlashLight->SetRelativeLocation(Norm * 85.f);
            FlashLight->SetAttenuationRadius(460.f);
            FlashLight->SetIntensity(bShatterDetonated ? 20000.f : 15000.f);
            FlashLight->SetVisibility(true);
        }
        ShakeLocalPlayersNear(World, Origin, ImpactRadius * 5.2f, bShatterDetonated ? 0.72f : 0.52f);
    }
    else
    {
        bSplintersDone = true;
    }
}

void ABlueCrystalVeinSpike::Present(float DeltaSeconds)
{
    if (GetNetMode() == NM_DedicatedServer || ArmedAt <= 0.0) return;
    const double Now = Clock();

    // Phase 1: Windup Telegraph (tactical ring + Absolute Zero sigil + inward cryo suction mist)
    if (!bErupted)
    {
        if (!bWarningVisualsBuilt)
        {
            BuildWindupVisuals();
        }
        const float Progress = FMath::Clamp(float(Now - ArmedAt) / FMath::Max(0.15f, WarningSeconds), 0.f, 1.f);
        if (WarningRing && WarningRing->IsVisible())
        {
            ADemolisherBombProjectile::UpdateGroundWarningMaterial(WarningRing, Progress, 0.62f, ImpactRadius);
        }
        if (WindupSigilMID)
        {
            WindupSigilMID->SetScalarParameterValue(TEXT("Progress"), Progress);
            WindupSigilMID->SetScalarParameterValue(TEXT("Fade"), FMath::Lerp(0.65f, 1.f, Progress));
        }
        if (InwardMistFX)
        {
            InwardMistFX->SetVariableFloat(TEXT("User.Progress"), Progress);
            InwardMistFX->SetVariableFloat(TEXT("User.Strength"), FMath::Lerp(0.78f, 1.35f, Progress));
        }
        return;
    }

    // Phase 2+: Eruption -> Static Hold -> Pre-Shatter Glow -> Explosive Shatter Collapse -> Frost Melt
    ClearWindupVisuals();

    const float SinceErupt = (EruptAt > 0.0) ? FMath::Max(0.f, float(Now - EruptAt)) : 0.f;
    if (!bEruptionPresented)
    {
        bEruptionPresented = true;
        const bool bLateJoin = (EruptAt > 0.0) && (SinceErupt >= 0.45f);
        BuildEruptionVisuals(bLateJoin);
        if (bLateJoin && SinceErupt >= EruptRiseSeconds + HoldSeconds)
        {
            bCollapseBurstPlayed = true;
        }
    }

    // 2a) Terrain-conforming frost ice sheet reveal & post-shatter melt
    const float HoldEnd = EruptRiseSeconds + HoldSeconds;
    const float CollapseEnd = HoldEnd + ShatterCollapseSeconds;
    if (FrostSurface && FrostMID)
    {
        const float Reveal = FMath::Clamp(SinceErupt / 0.22f, 0.08f, 1.f) * 1.10f;
        const float Emissive = FMath::Lerp(1.75f, 0.16f, FMath::Clamp(SinceErupt / 0.55f, 0.f, 1.f));
        const float FrostFade = (SinceErupt < CollapseEnd)
            ? 1.f
            : FMath::Clamp(1.f - (SinceErupt - CollapseEnd) / FrostLingerAfterShatter, 0.f, 1.f);
        FrostMID->SetScalarParameterValue(TEXT("RevealRadius"), Reveal);
        FrostMID->SetScalarParameterValue(TEXT("EmissiveBoost"), Emissive);
        FrostMID->SetScalarParameterValue(TEXT("Fade"), FrostFade);
        FrostSurface->SetVisibility(FrostFade > 0.01f);
    }

    // 2b) Expanding 3D cryo shockwave ring
    if (ShockRing && ShockRing->IsVisible())
    {
        constexpr float RingDur = 0.30f;
        const float T = FMath::Clamp(SinceErupt / RingDur, 0.f, 1.f);
        const float Fade = (T < 0.70f) ? 1.f : FMath::Clamp(1.f - (T - 0.70f) / 0.30f, 0.f, 1.f);
        const float R = FMath::Lerp(35.f, ImpactRadius * 1.28f, FMath::InterpEaseOut(0.f, 1.f, T, 1.65f));
        ShockRing->SetWorldScale3D(FVector(R / 100.f, R / 100.f, FMath::Lerp(0.72f, 1.65f, T)));
        ShockRing->SetVisibility(Fade > 0.01f);
        if (ShockRingMID)
        {
            ShockRingMID->SetScalarParameterValue(TEXT("WaveProgress"), T);
            ShockRingMID->SetScalarParameterValue(TEXT("Fade"), Fade);
        }
    }

    // 2c) Shadow-free flash light decay
    if (FlashLight && FlashLight->IsVisible())
    {
        const float A = FMath::Clamp(1.f - SinceErupt / 0.36f, 0.f, 1.f);
        const float Lumens = (bShatterDetonated ? 20000.f : 15000.f) * A * A;
        FlashLight->SetIntensity(Lumens);
        if (Lumens <= 150.f) FlashLight->SetVisibility(false);
    }

    // 2d) Drive sapphire crystal EmissiveStrength: eruption flash -> vivid sapphire hold -> pre-shatter overload surge
    const float EruptFlash = FMath::Clamp(1.f - SinceErupt / 0.30f, 0.f, 1.f);
    const float ShatterStart = FMath::Max(EruptRiseSeconds, HoldEnd - 0.30f);
    const float ShatterGlow = FMath::Clamp((SinceErupt - ShatterStart) / 0.30f, 0.f, 1.f);
    if (SpireMID)
    {
        const float EmissiveVal = 0.68f + (EruptFlash * EruptFlash) * 1.27f + (ShatterGlow * ShatterGlow) * 1.87f;
        SpireMID->SetScalarParameterValue(TEXT("EmissiveStrength"), EmissiveVal);
    }

    // 2e) Step 18 tumbling 3D eruption splinters (stops cleanly once finished)
    if (!bSplintersDone && SplinterISM && !Splinters.IsEmpty())
    {
        bool bDirty = false;
        bool bAnyAlive = false;
        for (FEruptSplinter& Sp : Splinters)
        {
            if (!Sp.bActive || Sp.InstanceIndex == INDEX_NONE) continue;
            bAnyAlive = true;
            Sp.Age += DeltaSeconds;
            if (Sp.Age >= Sp.Life || Sp.Pos.Z < -140.f)
            {
                Sp.bActive = false;
                SplinterISM->UpdateInstanceTransform(Sp.InstanceIndex, FTransform(FQuat::Identity, Sp.Pos, FVector::ZeroVector), false, false, true);
                bDirty = true;
                continue;
            }
            Sp.Vel.Z -= 980.f * DeltaSeconds;
            Sp.Pos += Sp.Vel * DeltaSeconds;
            Sp.Rot += Sp.AngVel * DeltaSeconds;
            const float U = FMath::Clamp(Sp.Age / Sp.Life, 0.f, 1.f);
            const float FadeScale = (U < 0.72f) ? 1.f : FMath::Clamp(1.f - (U - 0.72f) / 0.28f, 0.f, 1.f);
            SplinterISM->UpdateInstanceTransform(Sp.InstanceIndex, FTransform(Sp.Rot, Sp.Pos, FVector(Sp.Scale * FadeScale)), false, false, true);
            bDirty = true;
        }
        if (bDirty) SplinterISM->MarkRenderStateDirty();
        if (!bAnyAlive)
        {
            bSplintersDone = true;
            SplinterISM->SetVisibility(false);
        }
    }

    // 2f) 5-Spire Blue Crystal Cluster animation: elastic snap-rise -> ZERO-WRITE static hold -> explosive shatter collapse!
    auto ApplyClusterScale = [&](float ScaleXY, float ScaleZ)
    {
        const bool bVisible = (ScaleXY > 0.005f && ScaleZ > 0.005f);
        if (HeroSpireMesh)
        {
            HeroSpireMesh->SetVisibility(bVisible, false);
            if (bVisible)
            {
                HeroSpireMesh->SetRelativeScale3D(FVector(HeroFullScale.X * ScaleXY, HeroFullScale.Y * ScaleXY, HeroFullScale.Z * ScaleZ));
            }
        }
        if (FangSpireISM && !FangSpecs.IsEmpty())
        {
            FangSpireISM->SetVisibility(bVisible, false);
            if (bVisible)
            {
                for (const FFangSpec& F : FangSpecs)
                {
                    if (F.InstanceIndex == INDEX_NONE) continue;
                    const FVector S(F.FullScale.X * ScaleXY, F.FullScale.Y * ScaleXY, F.FullScale.Z * ScaleZ);
                    FangSpireISM->UpdateInstanceTransform(F.InstanceIndex, FTransform(F.LocalRot, F.LocalOffset, S), false, false, true);
                }
                FangSpireISM->MarkRenderStateDirty();
            }
        }
    };

    if (SinceErupt < EruptRiseSeconds)
    {
        const float U = FMath::Clamp(SinceErupt / EruptRiseSeconds, 0.f, 1.f);
        const float BaseCurve = FMath::InterpEaseOut(0.f, 1.f, U, 2.4f);
        const float Overshoot = FMath::Sin(U * PI) * 0.16f * (1.f - U * 0.35f);
        const float ScaleZ = BaseCurve + Overshoot;
        const float ScaleXY = FMath::InterpEaseOut(0.25f, 1.f, U, 2.0f) + Overshoot * 0.45f;
        ApplyClusterScale(ScaleXY, ScaleZ);
    }
    else if (SinceErupt < HoldEnd)
    {
        // Write resting 1.0 transform ONCE on entering Hold -> 0 GPU uploads for 1.42s!
        if (!bClusterHoldSettled)
        {
            bClusterHoldSettled = true;
            ApplyClusterScale(1.f, 1.f);
        }
    }
    else if (SinceErupt < CollapseEnd)
    {
        if (!bCollapseBurstPlayed)
        {
            bCollapseBurstPlayed = true;
            const FVector Origin = GetActorLocation();
            const FVector Norm = FVector(GroundNormal).GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);
            const FVector BurstPos = Origin + Norm * (92.f * VisualScale);
            if (EruptSound)
            {
                PlaySpatializedCrystalSound(this, EruptSound, BurstPos, 0.72f, FMath::FRandRange(1.08f, 1.22f), 1650.f);
            }
            if (UWorld* World = GetWorld())
            {
                if (auto* Fluid = World->GetSubsystem<UFluidPresentationSubsystem>())
                {
                    Fluid->EmitColdImpact(BurstPos, Norm);
                }
                if (ShatterFX)
                {
                    UGameplayStatics::SpawnEmitterAtLocation(World, ShatterFX, BurstPos, Norm.Rotation(), FVector(1.22f * VisualScale), true, EPSCPoolMethod::AutoRelease);
                }
            }
        }
        const float Collapse = FMath::Clamp(1.f - (SinceErupt - HoldEnd) / ShatterCollapseSeconds, 0.f, 1.f);
        const float ScaleZ = Collapse * Collapse;
        const float ScaleXY = FMath::Lerp(1.14f, 0.f, 1.f - Collapse);
        ApplyClusterScale(ScaleXY, ScaleZ);
    }
    else
    {
        ApplyClusterScale(0.f, 0.f);
    }
}
