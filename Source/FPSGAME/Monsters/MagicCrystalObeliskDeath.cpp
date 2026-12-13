#include "MagicCrystalObelisk.h"
#include "MagicCrystalObeliskShatterData.h"

#include "PavelCrystalNovaFX.h"
#include "../Skills/IceWallLandingCameraShake.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "NiagaraComponent.h"
#include "NiagaraSystem.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"

#if WITH_EDITOR
#include "AssetCompilingManager.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/SceneCaptureComponent2D.h"
#include "Components/SkyLightComponent.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/TextureCube.h"
#include "Engine/TextureRenderTarget2D.h"
#include "FXSystem.h"
#include "HAL/FileManager.h"
#include "ImageUtils.h"
#include "Misc/FileHelper.h"
#include "NiagaraGpuComputeDispatchInterface.h"
#include "NiagaraSystemInstanceController.h"
#include "NiagaraWorldManager.h"
#include "RenderingThread.h"
#include "SceneInterface.h"
#include "UObject/UObjectIterator.h"
#endif

namespace ObeliskDeath
{
    constexpr float DetonateAt = 0.62f;
    constexpr float TotalDuration = 4.65f;
    constexpr float GravityCmS2 = 1850.f;
    constexpr float ScaleBase = 2.f;

    constexpr TCHAR PlinthMeshPath[] = TEXT("/Game/Monsters/MineZombies/MagicCrystalObelisk/ShatterDeathV11/Meshes/SM_MCO_ShatterPlinthRemnant.SM_MCO_ShatterPlinthRemnant");
    constexpr TCHAR ShardMeshPaths[6][128] = {
        TEXT("/Game/Monsters/MineZombies/MagicCrystalObelisk/ShatterDeathV11/Meshes/SM_MCO_ShatterCrystal_A.SM_MCO_ShatterCrystal_A"),
        TEXT("/Game/Monsters/MineZombies/MagicCrystalObelisk/ShatterDeathV11/Meshes/SM_MCO_ShatterCrystal_B.SM_MCO_ShatterCrystal_B"),
        TEXT("/Game/Monsters/MineZombies/MagicCrystalObelisk/ShatterDeathV11/Meshes/SM_MCO_ShatterCrystal_C.SM_MCO_ShatterCrystal_C"),
        TEXT("/Game/Monsters/MineZombies/MagicCrystalObelisk/ShatterDeathV11/Meshes/SM_MCO_ShatterCrystal_D.SM_MCO_ShatterCrystal_D"),
        TEXT("/Game/Monsters/MineZombies/MagicCrystalObelisk/ShatterDeathV11/Meshes/SM_MCO_ShatterBasalt_A.SM_MCO_ShatterBasalt_A"),
        TEXT("/Game/Monsters/MineZombies/MagicCrystalObelisk/ShatterDeathV11/Meshes/SM_MCO_ShatterBasalt_B.SM_MCO_ShatterBasalt_B"),
    };
    constexpr TCHAR ShockSapphireMatPath[] = TEXT("/Game/Monsters/MineZombies/MagicCrystalObelisk/ShockRingV7/Materials/M_MCO_ShockSapphire.M_MCO_ShockSapphire");
    constexpr TCHAR ShatterCoreMatPath[]   = TEXT("/Game/Monsters/MineZombies/MagicCrystalObelisk/ShatterDeathV11/Materials/M_MCO_ShatterCore.M_MCO_ShatterCore");
    constexpr TCHAR ShatterVFXPath[]       = TEXT("/Game/Monsters/MineZombies/MagicCrystalObelisk/ShatterDeathV11/VFX/NS_MCO_DeathShatter.NS_MCO_DeathShatter");

    // Approved AlwaysCook layered crystalline shatter audio
    constexpr TCHAR OverloadPulseSfx[]     = TEXT("/Game/Monsters/MineZombies/BlueCrystalResearcher/Audio/S_CrystalResearcher_ResonancePulse.S_CrystalResearcher_ResonancePulse");
    constexpr TCHAR OverloadCrackleSfx[]   = TEXT("/Game/Monsters/MineZombies/MagicCrystalObelisk/GateAudioV10/SW_MCO_LaserAttack.SW_MCO_LaserAttack");
    constexpr TCHAR DetonateShatterSfx[]   = TEXT("/Game/Monsters/MineZombies/BlueCrystalResearcher/Audio/S_CrystalResearcher_DeathShatter.S_CrystalResearcher_DeathShatter");
    constexpr TCHAR DetonateRuptureSfx[]   = TEXT("/Game/Monsters/MineZombies/BlueCrystalResearcher/Audio/S_CrystalResearcher_VeinErupt.S_CrystalResearcher_VeinErupt");
    constexpr TCHAR DetonateSubTailSfx[]   = TEXT("/Game/Monsters/MineZombies/MagicCrystalObelisk/GateAudioV10/SW_MCO_LaserTail.SW_MCO_LaserTail");
    constexpr TCHAR ShatterAttenPath[]     = TEXT("/Game/Monsters/MineZombies/BlueCrystalKnight/Audio/ATT_Anna_CrystalSpell_3D.ATT_Anna_CrystalSpell_3D");

    const FName ParamSlamCharge(TEXT("SlamCharge"));
    const FName ParamShatterHeat(TEXT("ShatterHeat"));
    const FName ParamBurstActive(TEXT("User.BurstActive"));
    const FName ParamCraterMist(TEXT("User.CraterMist"));

    static void ConfigureDebrisPrimitive(UPrimitiveComponent* Comp, bool bCastShadow)
    {
        Comp->SetMobility(EComponentMobility::Movable);
        Comp->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Comp->SetGenerateOverlapEvents(false);
        Comp->SetCanEverAffectNavigation(false);
        Comp->SetCastShadow(bCastShadow);
        Comp->SetReceivesDecals(false);
        Comp->SetVisibleInRayTracing(false);
        Comp->bAffectDistanceFieldLighting = false;
        Comp->bAffectDynamicIndirectLighting = false;
        Comp->SetCullDistance(9000.f);
        Comp->SetVisibility(false);
    }

    static void PlayCachedDeathSound(const UWorld* World, USoundBase* Sound, USoundAttenuation* Atten, const FVector& Loc, float Vol, float Pitch)
    {
        if (!World || !Sound || World->GetNetMode() == NM_DedicatedServer) return;
        UGameplayStatics::PlaySoundAtLocation(World, Sound, Loc, Vol, Pitch, 0.f, Atten);
    }

    static void TriggerShatterCameraShake(UWorld* World, const FVector& Epicenter)
    {
        if (!World || World->GetNetMode() == NM_DedicatedServer) return;
        constexpr float MaxRadius = 2600.f;
        for (FConstPlayerControllerIterator It = World->GetPlayerControllerIterator(); It; ++It)
        {
            APlayerController* PC = It->Get();
            if (!PC || !PC->IsLocalController() || !PC->PlayerCameraManager) continue;
            const FVector CamLoc = PC->PlayerCameraManager->GetCameraLocation();
            const float Dist = float(FVector::Dist(CamLoc, Epicenter));
            if (Dist >= MaxRadius) continue;
            const float Falloff = FMath::Pow(1.f - Dist / MaxRadius, 1.45f);
            const float Scale = FMath::Clamp(1.15f * Falloff, 0.08f, 1.15f);
            PC->PlayerCameraManager->StartCameraShake(UIceWallLandingCameraShake::StaticClass(), Scale);
        }
    }

    // Closed-form 3-bounce analytic ballistic solver: 100% multiplayer-deterministic, zero physics tick cost,
    // guaranteed floor grounding and natural resting pose (no perpetual ground spin).
    static void EvaluateShardBallistic(
        const ObeliskShatterData::FShardSpec& S,
        const FVector& StartWorld,
        const FQuat& InitRot,
        const FVector& VelXY,
        float VelZ,
        float FloorZ,
        float FlightAge,
        FVector& OutPos,
        FQuat& OutRot)
    {
        const float ZFloor = FloorZ + S.RestRadius * ScaleBase;
        const float H0 = FMath::Max(0.f, float(StartWorld.Z) - ZFloor);
        const float G = GravityCmS2;

        // Impact time t1 from H0 + VelZ*t - 0.5*G*t^2 = 0
        const float Disc = FMath::Max(0.f, VelZ * VelZ + 2.f * G * H0);
        const float T1 = (VelZ + FMath::Sqrt(Disc)) / G;
        const float VzImpact1 = FMath::Sqrt(Disc);

        const float VzBounce1 = VzImpact1 * S.Restitution;
        const float DT2 = (VzBounce1 > 35.f) ? (2.f * VzBounce1 / G) : 0.f;
        const float T2 = T1 + DT2;

        const float VzBounce2 = VzBounce1 * S.Restitution * 0.68f;
        const float DT3 = (VzBounce2 > 22.f) ? (2.f * VzBounce2 / G) : 0.f;
        const float T3 = T2 + DT3;

        constexpr float SlideDur = 0.34f;
        const FVector VelXY1 = VelXY * 0.62f;
        const FVector VelXY2 = VelXY1 * 0.50f;
        const FVector SpinRad(
            FMath::DegreesToRadians(S.SpinX),
            FMath::DegreesToRadians(S.SpinY),
            FMath::DegreesToRadians(S.SpinZ));

        FVector XY = FVector(StartWorld.X, StartWorld.Y, 0.f);
        float Z = ZFloor;
        FVector TotalAngle = FVector::ZeroVector;

        if (FlightAge < T1)
        {
            XY += VelXY * FlightAge;
            Z = float(StartWorld.Z) + VelZ * FlightAge - 0.5f * G * FlightAge * FlightAge;
            TotalAngle = SpinRad * FlightAge;
        }
        else if (DT2 > 0.f && FlightAge < T2)
        {
            const float U = FlightAge - T1;
            XY += VelXY * T1 + VelXY1 * U;
            Z = ZFloor + VzBounce1 * U - 0.5f * G * U * U;
            TotalAngle = SpinRad * (T1 + U * 0.56f);
        }
        else if (DT3 > 0.f && FlightAge < T3)
        {
            const float U = FlightAge - T2;
            XY += VelXY * T1 + VelXY1 * DT2 + VelXY2 * U;
            Z = ZFloor + VzBounce2 * U - 0.5f * G * U * U;
            TotalAngle = SpinRad * (T1 + DT2 * 0.56f + U * 0.30f);
        }
        else
        {
            const float U = FMath::Clamp(FlightAge - T3, 0.f, SlideDur);
            // Smooth quadratic deceleration slide to full rest on floor
            const float SlideIntegral = U - 0.5f * (U * U) / SlideDur;
            XY += VelXY * T1 + VelXY1 * DT2 + VelXY2 * DT3 + (VelXY2 * 0.42f) * SlideIntegral;
            Z = ZFloor;
            // Dampen residual tumble to a crisp stop as shard settles!
            TotalAngle = SpinRad * (T1 + DT2 * 0.56f + DT3 * 0.30f + SlideIntegral * 0.14f);
        }

        OutPos = FVector(XY.X, XY.Y, FMath::Max(ZFloor, Z));
        const FQuat DeltaRot = FQuat(FVector::RightVector, TotalAngle.X)
            * FQuat(FVector::ForwardVector, TotalAngle.Y)
            * FQuat(FVector::UpVector, TotalAngle.Z);
        OutRot = (DeltaRot * InitRot).GetNormalized();
    }
}

void AMagicCrystalObelisk::GatherDeathAssets(TArray<FSoftObjectPath>& Out)
{
    using namespace ObeliskDeath;
    Out.AddUnique(FSoftObjectPath(PlinthMeshPath));
    for (int32 I = 0; I < 6; ++I)
    {
        Out.AddUnique(FSoftObjectPath(ShardMeshPaths[I]));
    }
    Out.AddUnique(FSoftObjectPath(ShockSapphireMatPath));
    Out.AddUnique(FSoftObjectPath(ShatterCoreMatPath));
    Out.AddUnique(FSoftObjectPath(ShatterVFXPath));
    Out.AddUnique(FSoftObjectPath(OverloadPulseSfx));
    Out.AddUnique(FSoftObjectPath(OverloadCrackleSfx));
    Out.AddUnique(FSoftObjectPath(DetonateShatterSfx));
    Out.AddUnique(FSoftObjectPath(DetonateRuptureSfx));
    Out.AddUnique(FSoftObjectPath(DetonateSubTailSfx));
    Out.AddUnique(FSoftObjectPath(ShatterAttenPath));
}

void AMagicCrystalObelisk::BuildDeathShatter()
{
    using namespace ObeliskDeath;
    if (bShatterBuilt || GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer())
    {
        return;
    }
    bShatterBuilt = true;

    auto LoadMesh = [](const TCHAR* Path) -> UStaticMesh*
    {
        if (auto* M = Cast<UStaticMesh>(FSoftObjectPath(Path).ResolveObject())) return M;
        return LoadObject<UStaticMesh>(nullptr, Path);
    };
    auto LoadMat = [](const TCHAR* Path) -> UMaterialInterface*
    {
        if (auto* M = Cast<UMaterialInterface>(FSoftObjectPath(Path).ResolveObject())) return M;
        return LoadObject<UMaterialInterface>(nullptr, Path);
    };

    if (UMaterialInterface* ShockSurf = LoadMat(ShockSapphireMatPath))
    {
        ShatterCrystalMID = UMaterialInstanceDynamic::Create(ShockSurf, this);
        ShatterCrystalMID->SetScalarParameterValue(ParamSlamCharge, 0.f);
    }
    if (UMaterialInterface* CoreSurf = LoadMat(ShatterCoreMatPath))
    {
        ShatterCoreMID = UMaterialInstanceDynamic::Create(CoreSurf, this);
        ShatterCoreMID->SetScalarParameterValue(ParamShatterHeat, 0.f);
    }

    static const FName NameDeepNavy(TEXT("M_MCO_DeepNavy"));
    static const FName NameCore(TEXT("M_MCO_ShatterCore"));

    // 1. Cracked Broken Plinth Remnant (exact alignment with intact Foot under 2x Base!)
    if (UStaticMesh* PlinthMesh = LoadMesh(PlinthMeshPath))
    {
        ShatterPlinth = NewObject<UStaticMeshComponent>(this, TEXT("ShatterPlinthRemnant"));
        ShatterPlinth->SetupAttachment(Base);
        ConfigureDebrisPrimitive(ShatterPlinth, true);
        ShatterPlinth->SetStaticMesh(PlinthMesh);
        for (int32 Slot = 0; Slot < ShatterPlinth->GetNumMaterials(); ++Slot)
        {
            if (UMaterialInterface* Orig = ShatterPlinth->GetMaterial(Slot))
            {
                if (Orig->GetFName() == NameDeepNavy && ShatterCrystalMID) ShatterPlinth->SetMaterial(Slot, ShatterCrystalMID);
                else if (Orig->GetFName() == NameCore && ShatterCoreMID) ShatterPlinth->SetMaterial(Slot, ShatterCoreMID);
            }
        }
        ShatterPlinth->RegisterComponent();
    }

    // 2. Partition all 150 silhouette-sampled shards cleanly into 6 ISM buckets (6 draw calls total!)
    ShatterISMs.SetNum(6);
    ShatterBucketTransforms.SetNum(6);
    ShatterShardBucketSlot.Init(-1, ObeliskShatterData::ShardCount);
    for (int32 I = 0; I < ObeliskShatterData::ShardCount; ++I)
    {
        const int32 Arch = FMath::Clamp(int32(ObeliskShatterData::Shards[I].Archetype), 0, 5);
        ShatterShardBucketSlot[I] = ShatterBucketTransforms[Arch].Num();
        ShatterBucketTransforms[Arch].Add(FTransform(FQuat::Identity, FVector::ZeroVector, FVector::ZeroVector));
    }

    for (int32 Arch = 0; Arch < 6; ++Arch)
    {
        UStaticMesh* ShardMesh = LoadMesh(ShardMeshPaths[Arch]);
        if (!ShardMesh || ShatterBucketTransforms[Arch].IsEmpty()) continue;

        auto* ISM = NewObject<UInstancedStaticMeshComponent>(this);
        ISM->SetupAttachment(RootComponent);
        // Large crystal/basalt chunks cast subtle grounded shadows; tiny splinters (Arch 3) skip shadows for GPU budget!
        ConfigureDebrisPrimitive(ISM, Arch != 3);
        ISM->SetStaticMesh(ShardMesh);
        ISM->SetAbsolute(true, true, true);
        ISM->SetWorldTransform(FTransform::Identity);
        for (int32 Slot = 0; Slot < ISM->GetNumMaterials(); ++Slot)
        {
            if (UMaterialInterface* Orig = ISM->GetMaterial(Slot))
            {
                if (Orig->GetFName() == NameDeepNavy && ShatterCrystalMID) ISM->SetMaterial(Slot, ShatterCrystalMID);
                else if (Orig->GetFName() == NameCore && ShatterCoreMID) ISM->SetMaterial(Slot, ShatterCoreMID);
            }
        }
        ISM->AddInstances(ShatterBucketTransforms[Arch], false, false, false);
        ISM->RegisterComponent();
        ShatterISMs[Arch] = ISM;
    }

    // 3. Volumetric SM6 Niagara Detonation & Crater Mist System
    auto* Sys = Cast<UNiagaraSystem>(FSoftObjectPath(ShatterVFXPath).ResolveObject());
    if (!Sys) Sys = LoadObject<UNiagaraSystem>(nullptr, ShatterVFXPath);
    if (Sys)
    {
        ShatterVFX = NewObject<UNiagaraComponent>(this, TEXT("DeathShatterVFX"));
        ShatterVFX->SetupAttachment(RootComponent);
        ShatterVFX->SetRelativeLocation(FVector(0.f, 0.f, -360.f));
        ShatterVFX->SetAutoActivate(false);
        ShatterVFX->SetAsset(Sys);
        ShatterVFX->SetCastShadow(false);
        ShatterVFX->bAffectDistanceFieldLighting = false;
        ShatterVFX->SetVisibleInRayTracing(false);
        ShatterVFX->SetCullDistance(9000.f);
        ShatterVFX->RegisterComponent();
    }

    // 4. Cache preloaded death audio assets once on client (zero runtime LoadObject in combat)
    auto ResolveSfx = [](const TCHAR* Path) -> USoundBase*
    {
        if (auto* S = Cast<USoundBase>(FSoftObjectPath(Path).ResolveObject())) return S;
        return LoadObject<USoundBase>(nullptr, Path);
    };
    DeathOverloadPulseSfx   = ResolveSfx(OverloadPulseSfx);
    DeathOverloadCrackleSfx = ResolveSfx(OverloadCrackleSfx);
    DeathShatterSfx         = ResolveSfx(DetonateShatterSfx);
    DeathRuptureSfx         = ResolveSfx(DetonateRuptureSfx);
    DeathSubTailSfx         = ResolveSfx(DetonateSubTailSfx);
    DeathShatterAtten       = Cast<USoundAttenuation>(FSoftObjectPath(ShatterAttenPath).ResolveObject());

    // Late-join async safety: if detonation already elapsed while meshes streamed in, keep intact Parts hidden!
    if (IsDead() && bDeathDetonated)
    {
        for (UStaticMeshComponent* Part : Parts)
        {
            if (Part) Part->SetVisibility(false);
        }
    }
}

void AMagicCrystalObelisk::SampleDeathFloor()
{
    if (bDeathFloorSampled) return;
    bDeathFloorSampled = true;

    const FVector BaseWorld = Base->GetComponentLocation();
    DeathFloorZ = float(BaseWorld.Z);
    DeathCrystalYaw = VisualYaw;

    UWorld* World = GetWorld();
    if (!World) return;

    // 1 center trace + 4 cardinal traces to hug flat or slightly sloped cave floors cleanly
    FCollisionQueryParams Query(SCENE_QUERY_STAT(ObeliskDeathFloor), false, this);
    const FVector Offsets[5] = {
        FVector(0.f, 0.f, 0.f),
        FVector(280.f, 0.f, 0.f),
        FVector(-280.f, 0.f, 0.f),
        FVector(0.f, 280.f, 0.f),
        FVector(0.f, -280.f, 0.f),
    };
    double SumZ = 0.0;
    int32 Hits = 0;
    for (int32 I = 0; I < 5; ++I)
    {
        const FVector Start = BaseWorld + Offsets[I] + FVector(0.f, 0.f, 180.f);
        const FVector End = BaseWorld + Offsets[I] - FVector(0.f, 0.f, 260.f);
        FHitResult Hit;
        if (World->LineTraceSingleByChannel(Hit, Start, End, ECC_WorldStatic, Query))
        {
            const float HitZ = float(Hit.ImpactPoint.Z);
            // Ignore steep walls/cliffs more than 75cm away from pedestal base
            if (FMath::Abs(HitZ - float(BaseWorld.Z)) <= 75.f)
            {
                SumZ += HitZ;
                ++Hits;
            }
        }
    }
    if (Hits > 0)
    {
        DeathFloorZ = float(SumZ / double(Hits));
    }
}

void AMagicCrystalObelisk::UpdateDeathOverloadFilaments(float Progress, float DeathAge)
{
    if (!Filaments || FilamentPoses.IsEmpty()) return;
    const FVector BaseLoc = Base->GetComponentLocation();
    const FQuat BaseYawQ(FVector::UpVector, FMath::DegreesToRadians(GetActorRotation().Yaw + DeathCrystalYaw));
    const float P = FMath::Clamp(Progress, 0.f, 1.f);

    for (int32 I = 0; I < FilamentPoses.Num(); ++I)
    {
        const float Fi = float(I);
        const float Azimuth = Fi * 2.39996323f + DeathAge * (1.8f + 0.45f * (I % 5));
        const float HeightFrac = FMath::Frac(Fi * 0.6180339f + 0.13f);
        const float LocalZ = FMath::Lerp(120.f, 680.f, HeightFrac);
        const float Flicker = 0.5f + 0.5f * FMath::Sin(DeathAge * (24.f + float(I % 7) * 5.f) + Fi * 3.1f);
        const float SeamR = FMath::Lerp(96.f, 44.f, HeightFrac);
        const FVector Radial = BaseYawQ.RotateVector(FVector(FMath::Cos(Azimuth), FMath::Sin(Azimuth), (HeightFrac - 0.45f) * 0.35f)).GetSafeNormal();
        const FVector RootP = BaseLoc + FVector(0.f, 0.f, LocalZ) + Radial * SeamR;
        const float Len = (22.f + 165.f * P * P) * (0.45f + 0.75f * Flicker);
        const float Thick = (1.1f + 3.2f * P) * (0.6f + 0.5f * Flicker);
        FilamentPoses[I] = FTransform(Radial.ToOrientationQuat(), RootP, FVector(Len, Thick, Thick));
    }
    Filaments->SetAbsolute(true, true, true);
    Filaments->SetWorldTransform(FTransform::Identity);
    Filaments->BatchUpdateInstancesTransforms(0, FilamentPoses, false, true, true);
    Filaments->SetVisibility(true);
}

void AMagicCrystalObelisk::UpdateDeathDetonationFilaments(float BurstAge)
{
    if (!Filaments || FilamentPoses.IsEmpty()) return;
    if (BurstAge > 0.34f)
    {
        Filaments->SetVisibility(false);
        return;
    }
    const FVector Center = Base->GetComponentLocation() + FVector(0.f, 0.f, 360.f);
    const float U = FMath::Clamp(BurstAge / 0.34f, 0.f, 1.f);
    const float Fade = 1.f - FMath::SmoothStep(0.18f, 1.f, U);
    for (int32 I = 0; I < FilamentPoses.Num(); ++I)
    {
        const float Fi = float(I);
        const float Azimuth = Fi * 2.39996323f;
        const float Elev = FMath::Lerp(-0.35f, 0.85f, FMath::Frac(Fi * 0.754877f));
        const FVector Dir = FVector(FMath::Cos(Azimuth) * FMath::Sqrt(1.f - Elev * Elev),
            FMath::Sin(Azimuth) * FMath::Sqrt(1.f - Elev * Elev), Elev).GetSafeNormal();
        const float Dist = 60.f + (680.f + 540.f * FMath::Frac(Fi * 0.41421f)) * FMath::Pow(U, 0.68f);
        const float Len = (180.f + 190.f * FMath::Frac(Fi * 0.317f)) * Fade;
        const float Thick = (3.6f + 2.8f * FMath::Frac(Fi * 0.618f)) * Fade;
        FilamentPoses[I] = FTransform(Dir.ToOrientationQuat(), Center + Dir * Dist, FVector(Len, Thick, Thick));
    }
    Filaments->BatchUpdateInstancesTransforms(0, FilamentPoses, false, true, true);
    Filaments->SetVisibility(true);
}

void AMagicCrystalObelisk::UpdateShatterPieces(float DeathAge, float BurstAge)
{
    using namespace ObeliskDeath;
    const FVector BaseWorld = Base->GetComponentLocation();
    const FQuat ActorYawQ(FVector::UpVector, FMath::DegreesToRadians(GetActorRotation().Yaw));
    const FQuat CrystalYawQ(FVector::UpVector, FMath::DegreesToRadians(GetActorRotation().Yaw + DeathCrystalYaw));

    bool bBucketAnyVisible[6] = { false, false, false, false, false, false };

    for (int32 I = 0; I < ObeliskShatterData::ShardCount; ++I)
    {
        const ObeliskShatterData::FShardSpec& S = ObeliskShatterData::Shards[I];
        const int32 Arch = FMath::Clamp(int32(S.Archetype), 0, 5);
        const int32 Slot = ShatterShardBucketSlot[I];
        if (Slot < 0 || !ShatterISMs.IsValidIndex(Arch) || !ShatterISMs[Arch]) continue;

        const float ReleaseAt = DetonateAt + S.PreSpall; // Pre-spall splinters release slightly early!
        const float FlightAge = DeathAge - ReleaseAt;
        if (FlightAge < 0.f)
        {
            ShatterBucketTransforms[Arch][Slot] = FTransform(FQuat::Identity, BaseWorld, FVector::ZeroVector);
            continue;
        }

        // Staggered dissolve over final ~1.3s (splinters first, large slabs last)
        const float FadeStart = 2.60f + S.FadeOrder * 0.80f;
        const float FadeAlpha = 1.f - FMath::SmoothStep(FadeStart, FadeStart + 0.60f, BurstAge);
        if (FadeAlpha <= 0.005f)
        {
            ShatterBucketTransforms[Arch][Slot] = FTransform(FQuat::Identity, BaseWorld, FVector::ZeroVector);
            continue;
        }

        // Basalt collar chunks align with grounded Foot; sapphire monolith & splinters align with Crystal yaw!
        const FQuat AlignQ = (S.Kind == 1) ? ActorYawQ : CrystalYawQ;
        const FVector StartWorld = BaseWorld + AlignQ.RotateVector(FVector(S.PosX, S.PosY, S.PosZ) * ScaleBase);
        const FQuat InitRot = (AlignQ * FRotator(S.Pitch, S.Yaw, S.Roll).Quaternion()).GetNormalized();
        const FVector BlastDirW = AlignQ.RotateVector(FVector(S.DirX, S.DirY, S.DirZ)).GetSafeNormal();
        const FVector VelXY(BlastDirW.X * S.Speed, BlastDirW.Y * S.Speed, 0.f);
        const float VelZ = S.UpBoost + BlastDirW.Z * S.Speed * 0.35f;

        FVector PosW;
        FQuat RotW;
        EvaluateShardBallistic(S, StartWorld, InitRot, VelXY, VelZ, DeathFloorZ, FlightAge, PosW, RotW);

        // Gentle sink-in only during final dissolve fade so settled shards melt cleanly into floor dust
        const float DissolveSink = (1.f - FadeAlpha) * 12.f;
        PosW.Z -= DissolveSink;

        const FVector FinalScale = FVector(S.ScaleX, S.ScaleY, S.ScaleZ) * (ScaleBase * FadeAlpha);
        ShatterBucketTransforms[Arch][Slot] = FTransform(RotW, PosW, FinalScale);
        bBucketAnyVisible[Arch] = true;
    }

    for (int32 Arch = 0; Arch < 6; ++Arch)
    {
        if (UInstancedStaticMeshComponent* ISM = ShatterISMs[Arch])
        {
            ISM->SetVisibility(bBucketAnyVisible[Arch]);
            if (bBucketAnyVisible[Arch])
            {
                ISM->BatchUpdateInstancesTransforms(0, ShatterBucketTransforms[Arch], false, true, true);
            }
        }
    }
}

void AMagicCrystalObelisk::UpdateDeathShatter(float DeathAge, float Dt)
{
    using namespace ObeliskDeath;
    if (GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer())
    {
        return;
    }
    if (!bShatterBuilt && bLoaded)
    {
        BuildDeathShatter();
    }
    SampleDeathFloor();

    // Terminal cleanup at end of death lifetime
    if (DeathAge >= TotalDuration)
    {
        for (UStaticMeshComponent* Part : Parts) if (Part) Part->SetVisibility(false);
        if (ShatterPlinth) ShatterPlinth->SetVisibility(false);
        for (UInstancedStaticMeshComponent* ISM : ShatterISMs) if (ISM) ISM->SetVisibility(false);
        if (Filaments) Filaments->SetVisibility(false);
        if (Flare) Flare->SetVisibility(false);
        if (EyeGlow) { EyeGlow->SetIntensity(0.f); EyeGlow->SetVisibility(false); }
        if (ShockFX) ShockFX->HideEffect();
        if (ShatterVFX) ShatterVFX->DeactivateImmediate();
        return;
    }

    const FVector BaseWorld = Base->GetComponentLocation();
    const FVector CoreWorld = BaseWorld + FVector(0.f, 0.f, 360.f);

    // =========================================================================
    // STAGE 1: Pre-Shatter Unstable Overload & Seismic Fracture (0.00 .. 0.62s)
    // =========================================================================
    if (DeathAge < DetonateAt)
    {
        if (!bDeathOverloadStarted)
        {
            bDeathOverloadStarted = true;
            if (!bDeathQASilent && DeathAge < 0.20f)
            {
                PlayCachedDeathSound(GetWorld(), DeathOverloadPulseSfx, DeathShatterAtten, CoreWorld, 1.05f, 1.18f);
                PlayCachedDeathSound(GetWorld(), DeathOverloadCrackleSfx, DeathShatterAtten, CoreWorld, 0.72f, 1.32f);
            }
        }

        const float P = FMath::Clamp(DeathAge / DetonateAt, 0.f, 1.f);
        const float P2 = P * P;

        // Violent escalating multi-harmonic shudder tearing the monolith apart
        const float Amp = 1.6f + 10.5f * P2;
        const FVector Jitter(
            Amp * FMath::Sin(DeathAge * 63.f) + Amp * 0.45f * FMath::Cos(DeathAge * 107.f),
            Amp * FMath::Cos(DeathAge * 79.f) + Amp * 0.45f * FMath::Sin(DeathAge * 121.f),
            12.f * P2 + Amp * 0.55f * FMath::Sin(DeathAge * 91.f));
        const FRotator Wobble(
            (1.4f + 5.8f * P2) * FMath::Sin(DeathAge * 54.f),
            DeathCrystalYaw + (2.5f + 7.5f * P2) * FMath::Cos(DeathAge * 47.f),
            (1.4f + 5.8f * P2) * FMath::Cos(DeathAge * 61.f));
        Crystal->SetRelativeLocationAndRotation(Jitter, Wobble);

        // Peripheral floating chips strain outward before blast
        Debris->SetRelativeLocationAndRotation(
            FVector(Jitter.X * 1.4f, Jitter.Y * 1.4f, 18.f * P2),
            FRotator(0.f, DeathAge * 180.f * P, 0.f));

        // Base stone pedestal trembles subtly
        const float FootAmp = 2.4f * P2;
        if (Parts.IsValidIndex(0) && Parts[0])
        {
            Parts[0]->SetRelativeLocation(FVector(
                FootAmp * FMath::Sin(DeathAge * 84.f),
                FootAmp * FMath::Cos(DeathAge * 92.f), 0.f));
        }

        // High-contrast overcharge: keep deep obsidian-sapphire monolith rich while edges & eye veins blaze cyan!
        const float Flicker = 0.22f * FMath::Sin(DeathAge * 72.f);
        SetCrystalHeat(FMath::Max(0.15f, FMath::Lerp(0.28f, 1.28f, P2) + Flicker));
        if (EyeGlow)
        {
            EyeGlow->SetVisibility(true);
            EyeGlow->SetIntensity(FMath::Lerp(320.f, 2400.f, P2) * (0.82f + 0.18f * FMath::Sin(DeathAge * 88.f)));
        }
        if (Flare)
        {
            const float FlareScale = FMath::Lerp(0.35f, 2.35f, P2) * (0.88f + 0.16f * FMath::Sin(DeathAge * 96.f));
            Flare->SetWorldLocation(GetEyeLocation());
            Flare->SetRelativeScale3D(FVector(FlareScale));
            Flare->SetVisibility(true);
        }

        UpdateDeathOverloadFilaments(P, DeathAge);
        // Release early pre-spall crystal splinters during the final 0.30s!
        if (bShatterBuilt)
        {
            if (ShatterCrystalMID) ShatterCrystalMID->SetScalarParameterValue(ParamSlamCharge, 0.95f);
            if (ShatterCoreMID) ShatterCoreMID->SetScalarParameterValue(ParamShatterHeat, 2.4f);
            UpdateShatterPieces(DeathAge, 0.f);
        }
        return;
    }

    // =========================================================================
    // STAGE 2 & 3: Catastrophic Crystal Shatter Detonation + Multi-Bounce Settle
    // =========================================================================
    const float BurstAge = DeathAge - DetonateAt;
    if (!bDeathDetonated)
    {
        bDeathDetonated = true;
        // Hide ALL intact obelisk pieces cleanly at the exact instant of shatter
        for (UStaticMeshComponent* Part : Parts)
        {
            if (Part) Part->SetVisibility(false);
        }
        // Reset Crystal local transform so attached components don't carry pre-shatter jitter
        Crystal->SetRelativeLocationAndRotation(FVector::ZeroVector, FRotator(0.f, DeathCrystalYaw, 0.f));

        if (ShatterPlinth)
        {
            ShatterPlinth->SetRelativeLocationAndRotation(FVector::ZeroVector, FRotator::ZeroRotator);
            ShatterPlinth->SetRelativeScale3D(FVector::OneVector);
            ShatterPlinth->SetVisibility(true);
        }

        // Only play loud detonation SFX & radial camera shake if viewer witnessed the actual blast (not late-joiner)
        if (!bDeathQASilent && BurstAge < 0.28f)
        {
            PlayCachedDeathSound(GetWorld(), DeathShatterSfx, DeathShatterAtten, CoreWorld, 1.35f, 0.78f);
            PlayCachedDeathSound(GetWorld(), DeathRuptureSfx, DeathShatterAtten, CoreWorld, 1.15f, 0.86f);
            PlayCachedDeathSound(GetWorld(), DeathSubTailSfx, DeathShatterAtten, CoreWorld, 1.00f, 0.70f);
            TriggerShatterCameraShake(GetWorld(), CoreWorld);
        }
        if (BurstAge >= 0.45f) bDeathClatterA = true;
        if (BurstAge >= 0.82f) bDeathClatterB = true;
    }

    // Activate Niagara burst/crater vapor once ShatterVFX is built (safe even if async BindMeshes finished late!)
    if (ShatterVFX && !bDeathVFXActivated && BurstAge < 2.2f)
    {
        bDeathVFXActivated = true;
        ShatterVFX->SetVariableFloat(ParamBurstActive, BurstAge < 0.18f ? 1.f : 0.f);
        ShatterVFX->SetVariableFloat(ParamCraterMist, 1.f);
        ShatterVFX->Activate(true);
    }

    // Staggered debris floor impact clatter sounds
    if (!bDeathQASilent && !bDeathClatterA && BurstAge >= 0.42f)
    {
        bDeathClatterA = true;
        PlayCachedDeathSound(GetWorld(), DeathShatterSfx, DeathShatterAtten, BaseWorld + FVector(0.f, 0.f, 40.f), 0.46f, 1.48f);
    }
    if (!bDeathQASilent && !bDeathClatterB && BurstAge >= 0.78f)
    {
        bDeathClatterB = true;
        PlayCachedDeathSound(GetWorld(), DeathShatterSfx, DeathShatterAtten, BaseWorld + FVector(0.f, 0.f, 35.f), 0.30f, 1.72f);
    }

    // Radial crystal nova shockwave ring + dome + plates + sparks (reusing obelisk's ShockFX!)
    if (BurstAge < 1.32f)
    {
        if (!ShockFX)
        {
            ShockFX = NewObject<UPavelCrystalNovaFX>(this);
            ShockFX->SetupAttachment(RootComponent);
            ShockFX->RegisterComponent();
            ShockFX->Build(false);
        }
        if (ShockFX)
        {
            ShockFX->ShowBurst(ShockCenter(), float(CollapseAt >= 0. ? CollapseAt : 0.) + DetonateAt, BurstAge, 1450.f);
        }
    }
    else if (ShockFX)
    {
        ShockFX->HideEffect();
    }

    // Drive Niagara burst & lingering broken-plinth crater vapor
    if (ShatterVFX)
    {
        ShatterVFX->SetVariableFloat(ParamBurstActive, (BurstAge < 0.14f) ? 1.f : 0.f);
        const float CraterMistFade = 1.f - FMath::SmoothStep(1.65f, 2.75f, BurstAge);
        ShatterVFX->SetVariableFloat(ParamCraterMist, CraterMistFade);
    }

    // Supernova core flash (fast crisp pop over 0.24s) & crater residual afterglow light
    if (Flare)
    {
        if (BurstAge < 0.24f)
        {
            const float U = BurstAge / 0.24f;
            const float Pop = FMath::Lerp(4.2f, 0.f, FMath::Pow(U, 0.65f));
            Flare->SetWorldLocation(BaseWorld + FVector(0.f, 0.f, 360.f));
            Flare->SetRelativeScale3D(FVector(Pop));
            Flare->SetVisibility(true);
        }
        else
        {
            Flare->SetVisibility(false);
        }
    }
    if (EyeGlow)
    {
        EyeGlow->SetRelativeLocation(FVector(0.f, 0.f, 52.f)); // Inside the smoking broken plinth crater
        EyeGlow->SetAttenuationRadius(FMath::Lerp(680.f, 260.f, FMath::Clamp(BurstAge / 1.4f, 0.f, 1.f)));
        const float Flash = 3600.f * FMath::Exp(-7.5f * BurstAge) + 280.f * FMath::Exp(-0.85f * BurstAge);
        const float FadeOut = 1.f - FMath::SmoothStep(3.15f, 3.95f, BurstAge);
        const float LightVal = Flash * FadeOut;
        EyeGlow->SetIntensity(LightVal);
        EyeGlow->SetVisibility(LightVal > 2.f);
    }

    // Two-tone contrast: exterior sapphire faces stay deep rich obsidian-navy (brief edge flash fades fast!),
    // while freshly sheared interior cleavage facets (ShatterCoreMID) blaze electric cyan and cool gradually!
    const float CrystalHeat = 1.05f * FMath::Exp(-3.6f * BurstAge);
    const float CoreHeat = 2.65f * FMath::Exp(-0.92f * BurstAge);
    if (ShatterCrystalMID) ShatterCrystalMID->SetScalarParameterValue(ParamSlamCharge, CrystalHeat);
    if (ShatterCoreMID) ShatterCoreMID->SetScalarParameterValue(ParamShatterHeat, CoreHeat);

    UpdateDeathDetonationFilaments(BurstAge);
    UpdateShatterPieces(DeathAge, BurstAge);

    // Smoothly dissolve/shrink the broken plinth remnant during the final 0.58s before actor destroy
    if (ShatterPlinth)
    {
        const float PlinthFade = 1.f - FMath::SmoothStep(3.40f, 3.98f, BurstAge);
        ShatterPlinth->SetVisibility(PlinthFade > 0.005f);
        if (PlinthFade > 0.005f)
        {
            ShatterPlinth->SetRelativeScale3D(FVector(PlinthFade, PlinthFade, FMath::Pow(PlinthFade, 0.75f)));
            ShatterPlinth->SetRelativeLocation(FVector(0.f, 0.f, -(1.f - PlinthFade) * 18.f));
        }
    }
}

#if WITH_EDITOR
FString AMagicCrystalObelisk::CaptureShatterDeathShowcaseD3D12(const FString& OutDir)
{
    IFileManager::Get().MakeDirectory(*OutDir, true);
    FMath::RandInit(20261213);

    // 1. Preload & finish compiling all Obelisk + ShatterDeathV11 + NovaFX assets
    TArray<FSoftObjectPath> AssetPaths;
    AMagicCrystalObelisk::GatherAssetPaths(AssetPaths, true);
    TArray<UObject*> Pinned;
    for (const FSoftObjectPath& SP : AssetPaths)
    {
        if (UObject* Obj = SP.TryLoad())
        {
            Obj->AddToRoot();
            Pinned.Add(Obj);
            if (UNiagaraSystem* Sys = Cast<UNiagaraSystem>(Obj))
            {
                Sys->RequestCompile(false);
                Sys->WaitForCompilationComplete();
            }
        }
    }
    FAssetCompilingManager::Get().FinishAllCompilation();

    // 2. Real ticking GamePreview UWorld with live FXSystem
    auto Settings = UWorld::InitializationValues()
        .AllowAudioPlayback(false)
        .CreatePhysicsScene(true)
        .RequiresHitProxies(false)
        .CreateNavigation(false)
        .CreateAISystem(false)
        .ShouldSimulatePhysics(false)
        .SetTransactional(false);
    UWorld* World = UWorld::CreateWorld(EWorldType::GamePreview, false, TEXT("ObeliskShatterQA"), nullptr, true, ERHIFeatureLevel::Num, &Settings);
    if (!World || !World->Scene)
    {
        for (UObject* Obj : Pinned) Obj->RemoveFromRoot();
        return TEXT("{\"error\":\"Failed to create GamePreview UWorld\"}");
    }
    World->FXSystem = FFXSystemInterface::Create(World->GetFeatureLevel(), World->Scene);
    World->Scene->SetFXSystem(World->FXSystem.Get());
    World->InitializeActorsForPlay(FURL());
    FlushRenderingCommands();

    // 3. Dark cavern arena floor (at Z = 0) + crisp directional + skylight so sapphire facets pop!
    AStaticMeshActor* Floor = World->SpawnActor<AStaticMeshActor>();
    Floor->GetStaticMeshComponent()->SetMobility(EComponentMobility::Movable);
    Floor->GetStaticMeshComponent()->SetStaticMesh(LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cube.Cube")));
    Floor->SetActorLocation(FVector(0.f, 0.f, -25.f));
    Floor->SetActorScale3D(FVector(80.f, 80.f, 0.5f));
    Floor->GetStaticMeshComponent()->SetCollisionProfileName(TEXT("BlockAll"));
    if (UMaterialInterface* BasaltMat = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Monsters/MineZombies/MagicCrystalObelisk/Materials/M_MCO_Obelisk_Basalt.M_MCO_Obelisk_Basalt")))
    {
        Floor->GetStaticMeshComponent()->SetMaterial(0, BasaltMat);
    }

    AActor* Studio = World->SpawnActor<AActor>();
    UDirectionalLightComponent* KeyLight = NewObject<UDirectionalLightComponent>(Studio);
    Studio->AddInstanceComponent(KeyLight);
    KeyLight->SetMobility(EComponentMobility::Movable);
    KeyLight->SetIntensity(4.2f);
    KeyLight->SetLightColor(FLinearColor(0.86f, 0.92f, 1.0f));
    KeyLight->SetWorldRotation(FRotator(-42.f, 36.f, 0.f));
    KeyLight->RegisterComponent();

    USkyLightComponent* Sky = NewObject<USkyLightComponent>(Studio);
    Studio->AddInstanceComponent(Sky);
    Sky->SourceType = SLS_SpecifiedCubemap;
    Sky->SetCubemap(LoadObject<UTextureCube>(nullptr, TEXT("/Engine/MapTemplates/Sky/DaylightAmbientCubemap.DaylightAmbientCubemap")));
    Sky->SetIntensity(0.48f);
    Sky->SetMobility(EComponentMobility::Movable);
    Sky->RegisterComponent();
    USkyLightComponent::UpdateSkyCaptureContents(World);

    // 4. D3D12 1280x720 SceneCapture2D
    constexpr int32 W = 1280;
    constexpr int32 H = 720;
    UTextureRenderTarget2D* RT = NewObject<UTextureRenderTarget2D>();
    RT->AddToRoot();
    RT->RenderTargetFormat = RTF_RGBA8;
    RT->ClearColor = FLinearColor(0.015f, 0.022f, 0.042f, 1.f);
    RT->InitAutoFormat(W, H);
    RT->UpdateResourceImmediate(true);

    USceneCaptureComponent2D* Cam = NewObject<USceneCaptureComponent2D>(Studio);
    Studio->AddInstanceComponent(Cam);
    Cam->bAlwaysPersistRenderingState = true;
    Cam->bCaptureEveryFrame = false;
    Cam->bCaptureOnMovement = false;
    Cam->RegisterComponent();
    Cam->TextureTarget = RT;
    Cam->CaptureSource = SCS_FinalColorLDR;
    Cam->FOVAngle = 48.f;
    Cam->ShowFlags.SetTemporalAA(false);
    Cam->ShowFlags.SetAntiAliasing(false);
    Cam->ShowFlags.SetMotionBlur(false);
    Cam->ShowFlags.SetAtmosphere(false);
    Cam->ShowFlags.SetFog(false);
    Cam->PostProcessSettings.bOverride_AutoExposureMethod = true;
    Cam->PostProcessSettings.AutoExposureMethod = AEM_Manual;
    Cam->PostProcessSettings.bOverride_AutoExposureApplyPhysicalCameraExposure = true;
    Cam->PostProcessSettings.AutoExposureApplyPhysicalCameraExposure = false;
    Cam->PostProcessSettings.bOverride_AutoExposureBias = true;
    Cam->PostProcessSettings.AutoExposureBias = 1.45f;
    Cam->PostProcessSettings.bOverride_BloomIntensity = true;
    Cam->PostProcessSettings.BloomIntensity = 0.58f;
    Cam->PostProcessSettings.AmbientCubemap = Sky->Cubemap;
    Cam->PostProcessSettings.bOverride_AmbientCubemapIntensity = true;
    Cam->PostProcessSettings.AmbientCubemapIntensity = 0.45f;

    World->BeginPlay();
    World->GetWorldSettings()->NotifyBeginPlay();
    World->GetWorldSettings()->NotifyMatchStarted();

    auto KeepNiagaraAlive = [&]()
    {
        const float NowT = World->GetTimeSeconds();
        for (TObjectIterator<UNiagaraComponent> It; It; ++It)
        {
            UNiagaraComponent* NC = *It;
            if (NC && NC->GetWorld() == World && NC->IsActive())
            {
                NC->SetAllowScalability(false);
                if (const auto Inst = NC->GetSystemInstanceController())
                {
                    Inst->SetLastRenderTime(NowT);
                }
            }
        }
    };

    auto StepWorld60Hz = [&](const FVector& Eye, const FVector& LookAt, float Fov = 48.f)
    {
        Cam->FOVAngle = Fov;
        Cam->SetWorldLocationAndRotation(Eye, (LookAt - Eye).Rotation());
        KeepNiagaraAlive();
        ++GFrameCounter;
        World->Tick(LEVELTICK_All, 1.f / 60.f);
        if (FNiagaraWorldManager* NWM = FNiagaraWorldManager::Get(World))
        {
            NWM->FlushComputeAndDeferredQueues(true);
        }
        World->SendAllEndOfFrameUpdates();
        if (FNiagaraGpuComputeDispatchInterface* Dispatch = FNiagaraGpuComputeDispatchInterface::Get(World))
        {
            Dispatch->FlushAndWait_GameThread();
        }
        Cam->CaptureScene();
        FlushRenderingCommands();
    };

    auto SaveShot = [&](const FString& FileName, const FVector& Eye, const FVector& LookAt, float Fov, float ExpBias) -> bool
    {
        Cam->FOVAngle = Fov;
        Cam->PostProcessSettings.AutoExposureBias = ExpBias;
        Cam->SetWorldLocationAndRotation(Eye, (LookAt - Eye).Rotation());
        Cam->CaptureScene();
        FlushRenderingCommands();
        TArray<FColor> Pixels;
        if (!RT->GameThread_GetRenderTargetResource()->ReadPixels(Pixels) || Pixels.Num() != W * H)
        {
            return false;
        }
        for (FColor& P : Pixels) P.A = 255;
        TArray64<uint8> PNG;
        FImageUtils::PNGCompressImageArray(W, H, Pixels, PNG);
        return FFileHelper::SaveArrayToFile(PNG, *(OutDir / FileName));
    };

    // Spawn Obelisk centered on floor (HalfHeight = 360 cm -> Base at Z = 0!)
    AMagicCrystalObelisk* Boss = World->SpawnActor<AMagicCrystalObelisk>(
        FVector(0.f, 0.f, 360.f), FRotator::ZeroRotator);
    int32 Saved = 0;
    if (Boss)
    {
        Boss->bDeathQASilent = true;
        Boss->BindMeshes();
        Boss->SetActorTickEnabled(false); // Driven deterministically at exact 60Hz QA timestamps!

        // Hero wide-angle 3/4 view framing the entire 7.2m obelisk + full 11m debris scatter field!
        const FVector WideEye(1180.f, -920.f, 520.f);
        const FVector WideLook(0.f, 0.f, 310.f);

        // Warm up 4 frames and capture Frame 1: Intact towering obelisk (t = 0.00s)
        for (int32 F = 0; F < 4; ++F) StepWorld60Hz(WideEye, WideLook, 48.f);
        if (SaveShot(TEXT("01_Intact_T000.png"), WideEye, WideLook, 48.f, 1.45f)) ++Saved;

        // Trigger death cleanly (exact same CollapseAt & Health = 0 state as gameplay!)
        Boss->Health = 0.f;
        Boss->CollapseAt = World->GetTimeSeconds();
        Boss->SetActorEnableCollision(false);

        struct FShotSpec { float TimeSec; const TCHAR* Name; FVector Eye; FVector Look; float Fov; float Bias; };
        const FShotSpec Shots[] = {
            { 0.50f, TEXT("02_OverloadShudder_T050.png"),     WideEye,                     WideLook,                  48.f, 1.35f },
            { 0.68f, TEXT("03_DetonationBurst_T068.png"),     WideEye,                     WideLook,                  50.f, 1.15f },
            { 1.02f, TEXT("04_MidAirExplosion_T102.png"),     FVector(1260.f,-980.f,540.f),FVector(0.f,0.f,280.f),    52.f, 1.35f },
            { 1.62f, TEXT("05_FloorBounceScatter_T162.png"),  FVector(1260.f,-980.f,560.f),FVector(0.f,0.f,180.f),    52.f, 1.45f },
            { 2.45f, TEXT("06_SettledRubbleCloseup_T245.png"),FVector(660.f,-560.f,290.f), FVector(0.f,0.f,70.f),     48.f, 1.50f },
        };

        float SimTime = 0.f;
        int32 NextShot = 0;
        constexpr float Dt = 1.f / 60.f;
        while (NextShot < UE_ARRAY_COUNT(Shots))
        {
            SimTime += Dt;
            Boss->UpdateDeathShatter(SimTime, Dt);
            StepWorld60Hz(Shots[NextShot].Eye, Shots[NextShot].Look, Shots[NextShot].Fov);
            if (SimTime >= Shots[NextShot].TimeSec - 0.001f)
            {
                const auto& Sh = Shots[NextShot];
                if (SaveShot(Sh.Name, Sh.Eye, Sh.Look, Sh.Fov, Sh.Bias)) ++Saved;
                ++NextShot;
            }
        }
        Boss->Destroy();
    }

    FlushRenderingCommands();
    World->DestroyWorld(false);
    FlushRenderingCommands();
    RT->RemoveFromRoot();
    for (UObject* Obj : Pinned) Obj->RemoveFromRoot();

    return FString::Printf(TEXT("{\"saved\":%d,\"out_dir\":\"%s\"}"), Saved, *OutDir.Replace(TEXT("\\"), TEXT("/")));
}
#endif
