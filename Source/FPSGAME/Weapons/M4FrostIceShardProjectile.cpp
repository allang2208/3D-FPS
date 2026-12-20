#include "M4FrostIceShardProjectile.h"
#include "../Monsters/ShadowPlate.h"
#include "M4FrostArcane.h"
#include "FPSMeleeLightningComponent.h"
#include "../FPSGAMECharacter.h"
#include "../Combat/CombatStatusFormula.h"
#include "../Combat/FPSAttackQuery.h"
#include "../Combat/RangedAttackQuery.h"
#include "../Combat/WeaponDamageTypes.h"
#include "../Monsters/MonsterCombatComponent.h"
#include "../Multiplayer/ColdSteelPlayerState.h"
#include "../Skills/ColdSteelSkillRules.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/SceneComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/GameStateBase.h"
#include "GameFramework/Pawn.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "Net/UnrealNetwork.h"

namespace
{
constexpr float ShardSweepRadiusCM = 6.0f;
constexpr float MaxTrailLengthCM = 195.f;
constexpr float TrailFadeSeconds = 0.36f;
constexpr float DedicatedServerCleanupGrace = 0.18f;
constexpr float ShardSpinDegPerSec = 540.f;
constexpr int32 ShatterDebrisCount = 18;
constexpr int32 EmbeddedSpikeCount = 4;
constexpr int32 ImpactMistPuffCount = 4;
constexpr float BurstRingDuration = 0.44f;
constexpr float EnemyShatterDuration = 1.45f;
constexpr float HardSurfaceShatterDuration = 2.45f;

void ConfigureVfxPrimitive(UPrimitiveComponent* Prim)
{
    if (!Prim)
        return;
    Prim->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    Prim->SetGenerateOverlapEvents(false);
    Prim->SetCastShadow(false);
    Prim->SetCanEverAffectNavigation(false);
    Prim->bReceivesDecals = false;
    Prim->SetVisibleInRayTracing(false);
    Prim->SetAffectDynamicIndirectLighting(false);
    Prim->SetAffectDistanceFieldLighting(false);
    Prim->SetCullDistance(5500.f);
}

template <typename TAsset>
TAsset* LoadCachedOrSync(const TCHAR* AssetPath)
{
    if (TAsset* Existing = Cast<TAsset>(FSoftObjectPath(AssetPath).ResolveObject()))
        return Existing;
    return LoadObject<TAsset>(nullptr, AssetPath);
}
}

// =============================================================================
// AM4FrostIceShatterEffect — Client-only decoupled high-impact glacial shatter
// =============================================================================
AM4FrostIceShatterEffect::AM4FrostIceShatterEffect()
{
    PrimaryActorTick.bCanEverTick = true;
    bReplicates = false;

    Root = CreateDefaultSubobject<USceneComponent>(TEXT("ShatterRoot"));
    SetRootComponent(Root);

    ShatterDebrisISM = CreateDefaultSubobject<UInstancedStaticMeshComponent>(TEXT("ShatterDebrisISM"));
    ShatterDebrisISM->SetupAttachment(Root);
    EmbeddedSpikesISM = CreateDefaultSubobject<UInstancedStaticMeshComponent>(TEXT("EmbeddedSpikesISM"));
    EmbeddedSpikesISM->SetupAttachment(Root);
    BurstRingPrimary = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("BurstRingPrimary"));
    BurstRingPrimary->SetupAttachment(Root);
    BurstRingSecondary = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("BurstRingSecondary"));
    BurstRingSecondary->SetupAttachment(Root);
    VaporISM = CreateDefaultSubobject<UInstancedStaticMeshComponent>(TEXT("ShatterVaporISM"));
    VaporISM->SetupAttachment(Root);
    VaporISM->NumCustomDataFloats = 4;

    for (UPrimitiveComponent* Prim : { static_cast<UPrimitiveComponent*>(ShatterDebrisISM.Get()),
        static_cast<UPrimitiveComponent*>(EmbeddedSpikesISM.Get()),
        static_cast<UPrimitiveComponent*>(BurstRingPrimary.Get()),
        static_cast<UPrimitiveComponent*>(BurstRingSecondary.Get()),
        static_cast<UPrimitiveComponent*>(VaporISM.Get()) })
    {
        ConfigureVfxPrimitive(Prim);
        Prim->SetVisibility(false, false);
    }

    FlashLight = CreateDefaultSubobject<UPointLightComponent>(TEXT("ShatterFlashLight"));
    FlashLight->SetupAttachment(Root);
    FlashLight->SetCastShadows(false);
    FlashLight->SetLightColor(FLinearColor(0.14f, 0.78f, 1.0f));
    FlashLight->SetIntensityUnits(ELightUnits::Candelas);
    FlashLight->SetIntensity(0.f);
    FlashLight->SetAttenuationRadius(240.f);
    FlashLight->bUseInverseSquaredFalloff = false;
    FlashLight->LightFalloffExponent = 6.5f;
    FlashLight->SetAffectGlobalIllumination(false);
    FlashLight->SetAffectReflection(false);
    FlashLight->SetVolumetricScatteringIntensity(0.f);
    FlashLight->bAffectTranslucentLighting = false;
    FlashLight->SetVisibility(false);
}

void AM4FrostIceShatterEffect::InitializeShatter(const FVector& InImpactPoint, const FVector& InImpactNormal,
    const FVector& InFlightDir, bool bInEnemyImpact, bool bInSurfaceHit)
{
    if (GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer())
    {
        Destroy();
        return;
    }

    ImpactOrigin = InImpactPoint;
    SurfaceNormal = InImpactNormal.IsNearlyZero() ? -InFlightDir.GetSafeNormal() : InImpactNormal.GetSafeNormal();
    if (SurfaceNormal.IsNearlyZero())
        SurfaceNormal = FVector::UpVector;
    bEnemyHit = bInEnemyImpact;
    bHardSurface = bInSurfaceHit && !bInEnemyImpact;
    Age = 0.f;
    TotalDuration = bHardSurface ? HardSurfaceShatterDuration : EnemyShatterDuration;
    bActive = true;

    SetActorLocationAndRotation(ImpactOrigin, FRotator::ZeroRotator);

    UStaticMesh* ShardSM = LoadCachedOrSync<UStaticMesh>(M4FrostArcane::IceShardMeshPath);
    UMaterialInterface* ShardMat = LoadCachedOrSync<UMaterialInterface>(M4FrostArcane::IceShardMaterialPath);
    UStaticMesh* PlaneSM = LoadCachedOrSync<UStaticMesh>(TEXT("/Engine/BasicShapes/Plane.Plane"));
    UStaticMesh* MistCardSM = LoadCachedOrSync<UStaticMesh>(M4FrostArcane::MistCardMeshPath);
    if (!MistCardSM) MistCardSM = PlaneSM;
    UMaterialInterface* BurstMat = LoadCachedOrSync<UMaterialInterface>(M4FrostArcane::ImpactBurstMaterialPath);
    UMaterialInterface* MistMat = LoadCachedOrSync<UMaterialInterface>(M4FrostArcane::VentMistMaterialPath);

    const FVector SafeFlight = InFlightDir.IsNearlyZero() ? -SurfaceNormal : InFlightDir.GetSafeNormal();
    const FVector ReflDir = FMath::GetReflectionVector(SafeFlight, SurfaceNormal).GetSafeNormal();

    // Build orthonormal tangent frame on the impact surface
    const FVector RefUp = FMath::Abs(SurfaceNormal.Z) < 0.92f ? FVector::UpVector : FVector::RightVector;
    const FVector TanU = FVector::CrossProduct(RefUp, SurfaceNormal).GetSafeNormal();
    const FVector TanV = FVector::CrossProduct(SurfaceNormal, TanU).GetSafeNormal();

    // 1) 18-Piece Dynamic Crystal Shatter Debris (chunks + slender splinters, 1 single ISM draw call!)
    if (ShardSM && ShatterDebrisISM)
    {
        ShatterDebrisISM->SetStaticMesh(ShardSM);
        if (ShardMat)
        {
            DebrisMID = UMaterialInstanceDynamic::Create(ShardMat, this);
            DebrisMID->SetScalarParameterValue(TEXT("GlowBoost"), bEnemyHit ? 1.85f : 1.45f);
            ShatterDebrisISM->SetMaterial(0, DebrisMID);
        }
        ShatterDebrisISM->ClearInstances();
        Debris.Reset(ShatterDebrisCount);

        const FVector SprayAxis = bHardSurface
            ? (SurfaceNormal * 0.62f + ReflDir * 0.38f).GetSafeNormal()
            : (SurfaceNormal * 0.45f - SafeFlight * 0.55f).GetSafeNormal();

        for (int32 I = 0; I < ShatterDebrisCount; ++I)
        {
            const bool bSlenderNeedle = (I >= 7);
            FVector Dir;
            if (bEnemyHit)
            {
                // Full 360-degree explosive crystal shatter around struck enemy
                Dir = (I < 10)
                    ? FMath::VRandCone(SprayAxis, FMath::DegreesToRadians(78.f))
                    : FMath::VRand();
                Dir = Dir.GetSafeNormal();
            }
            else
            {
                // Rich hemispherical ricochet spray bursting off the hard surface normal
                const float ConeHalfDeg = bSlenderNeedle ? 76.f : 62.f;
                Dir = FMath::VRandCone(SprayAxis, FMath::DegreesToRadians(ConeHalfDeg)).GetSafeNormal();
                if (FVector::DotProduct(Dir, SurfaceNormal) < 0.12f)
                    Dir = (Dir + SurfaceNormal * 0.55f).GetSafeNormal();
            }

            FM4FrostIceSplinterState S;
            S.Position = SurfaceNormal * FMath::FRandRange(2.5f, 6.5f) + Dir * FMath::FRandRange(2.f, 10.f);
            const float Speed = bSlenderNeedle
                ? FMath::FRandRange(260.f, 580.f)
                : FMath::FRandRange(150.f, 390.f);
            S.Velocity = Dir * (Speed * (bEnemyHit ? 1.15f : 1.0f))
                + FVector(0.f, 0.f, FMath::FRandRange(55.f, 175.f));
            S.Rotation = Dir.Rotation();
            S.SpinRate = FRotator(
                FMath::FRandRange(-720.f, 720.f),
                FMath::FRandRange(-720.f, 720.f),
                FMath::FRandRange(-860.f, 860.f));
            if (bSlenderNeedle)
            {
                const float LenS = FMath::FRandRange(0.36f, 0.66f);
                const float RadS = FMath::FRandRange(0.14f, 0.24f);
                S.BaseScale = FVector(LenS, RadS, RadS) * (bEnemyHit ? 1.18f : 1.0f);
                S.Lifetime = FMath::FRandRange(0.75f, 1.18f);
            }
            else
            {
                const float ChunkS = FMath::FRandRange(0.28f, 0.54f) * (bEnemyHit ? 1.15f : 1.02f);
                S.BaseScale = FVector(ChunkS * FMath::FRandRange(0.85f, 1.25f), ChunkS, ChunkS);
                S.Lifetime = FMath::FRandRange(0.95f, 1.38f);
            }
            S.Bounces = 0;
            Debris.Add(S);
            ShatterDebrisISM->AddInstance(FTransform(S.Rotation, S.Position, S.BaseScale), false);
        }
        ShatterDebrisISM->SetVisibility(true, false);
    }

    // 2) Hard-Surface Embedded Crystal Spike Rosette (4 jagged frost shards wedged into wall/floor/rock!)
    if (bHardSurface && ShardSM && EmbeddedSpikesISM)
    {
        EmbeddedSpikesISM->SetStaticMesh(ShardSM);
        if (ShardMat)
        {
            EmbeddedMID = UMaterialInstanceDynamic::Create(ShardMat, this);
            EmbeddedMID->SetScalarParameterValue(TEXT("GlowBoost"), 1.65f);
            EmbeddedSpikesISM->SetMaterial(0, EmbeddedMID);
        }
        EmbeddedSpikesISM->ClearInstances();
        EmbeddedSpikes.Reset(EmbeddedSpikeCount);

        const float BaseAngle = FMath::FRandRange(0.f, 2.f * PI);
        for (int32 I = 0; I < EmbeddedSpikeCount; ++I)
        {
            const float Az = BaseAngle + (2.f * PI * static_cast<float>(I) / static_cast<float>(EmbeddedSpikeCount))
                + FMath::FRandRange(-0.32f, 0.32f);
            const FVector Radial = (TanU * FMath::Cos(Az) + TanV * FMath::Sin(Az)).GetSafeNormal();
            const float Tilt = (I == 0) ? FMath::FRandRange(0.15f, 0.30f) : FMath::FRandRange(0.45f, 0.78f);
            const FVector SpikeAxis = (SurfaceNormal * (1.f - Tilt * 0.45f) + Radial * Tilt).GetSafeNormal();

            FM4FrostEmbeddedSpikeState E;
            E.Location = SurfaceNormal * 1.2f + Radial * FMath::FRandRange(1.5f, 5.5f);
            E.Rotation = FRotationMatrix::MakeFromX(SpikeAxis).Rotator();
            E.Rotation.Roll = FMath::FRandRange(0.f, 360.f);
            const float Len = (I == 0) ? FMath::FRandRange(0.58f, 0.76f) : FMath::FRandRange(0.36f, 0.56f);
            const float Thick = FMath::FRandRange(0.44f, 0.64f);
            E.TargetScale = FVector(Len, Thick, Thick);
            EmbeddedSpikes.Add(E);
            EmbeddedSpikesISM->AddInstance(FTransform(E.Rotation, E.Location, E.TargetScale * 0.05f), false);
        }
        EmbeddedSpikesISM->SetVisibility(true, false);
    }

    // 3) Radial Frost Shockwave Ring & Crystal Starburst Flash (dual planes for full 3D visibility!)
    if (PlaneSM && BurstMat)
    {
        if (BurstRingPrimary)
        {
            BurstRingPrimary->SetStaticMesh(PlaneSM);
            BurstMID1 = UMaterialInstanceDynamic::Create(BurstMat, this);
            BurstMID1->SetScalarParameterValue(TEXT("Seed"), FMath::FRandRange(0.5f, 20.f));
            BurstMID1->SetScalarParameterValue(TEXT("Progress"), 0.02f);
            BurstMID1->SetScalarParameterValue(TEXT("BurstAlpha"), 1.0f);
            BurstMID1->SetScalarParameterValue(TEXT("GlowBoost"), bEnemyHit ? 1.55f : 1.35f);
            BurstRingPrimary->SetMaterial(0, BurstMID1);
            if (bHardSurface)
            {
                // Flush to hard surface normal (+1.8 cm clearance prevents Z-fighting on flat walls/floors!)
                BurstRingPrimary->SetRelativeLocation(SurfaceNormal * 1.8f);
                BurstRingPrimary->SetWorldRotation(FRotationMatrix::MakeFromZ(SurfaceNormal).Rotator());
            }
            else
            {
                BurstRingPrimary->SetRelativeLocation(FVector::ZeroVector);
            }
            BurstRingPrimary->SetWorldScale3D(FVector(0.18f));
            BurstRingPrimary->SetVisibility(true, false);
        }
        if (BurstRingSecondary)
        {
            BurstRingSecondary->SetStaticMesh(PlaneSM);
            BurstMID2 = UMaterialInstanceDynamic::Create(BurstMat, this);
            BurstMID2->SetScalarParameterValue(TEXT("Seed"), FMath::FRandRange(20.5f, 45.f));
            BurstMID2->SetScalarParameterValue(TEXT("Progress"), 0.02f);
            BurstMID2->SetScalarParameterValue(TEXT("BurstAlpha"), 0.85f);
            BurstMID2->SetScalarParameterValue(TEXT("GlowBoost"), bEnemyHit ? 1.30f : 1.10f);
            BurstRingSecondary->SetMaterial(0, BurstMID2);
            BurstRingSecondary->SetRelativeLocation(SurfaceNormal * 4.5f);
            BurstRingSecondary->SetWorldRotation(FRotationMatrix::MakeFromZ(TanU).Rotator());
            BurstRingSecondary->SetWorldScale3D(FVector(0.14f));
            BurstRingSecondary->SetVisibility(true, false);
        }
    }

    // 4) 4-Plume Photoreal 6-Way Liquid-Nitrogen Shatter Vapor Cloud (1 single ISM draw call, -75% draw calls!)
    if (MistCardSM && MistMat && VaporISM)
    {
        VaporISM->SetStaticMesh(MistCardSM);
        VaporMID = UMaterialInstanceDynamic::Create(MistMat, this);
        if (VaporMID)
        {
            VaporMID->SetScalarParameterValue(TEXT("FrostSurge"), bEnemyHit ? 0.85f : 0.65f);
            VaporMID->SetScalarParameterValue(TEXT("AmbientScale"), 1.65f);
            VaporMID->SetVectorParameterValue(TEXT("VaporTint"), FLinearColor(0.94f, 0.97f, 1.00f));
            VaporISM->SetMaterial(0, VaporMID);
        }
        VaporISM->ClearInstances();
        MistPuffs.Reset(ImpactMistPuffCount);

        for (int32 I = 0; I < ImpactMistPuffCount; ++I)
        {
            const float Az = (2.f * PI * static_cast<float>(I) / static_cast<float>(ImpactMistPuffCount)) + FMath::FRandRange(-0.4f, 0.4f);
            const FVector OutTan = (TanU * FMath::Cos(Az) + TanV * FMath::Sin(Az)).GetSafeNormal();

            FM4FrostMistPuffState MP;
            MP.Position = SurfaceNormal * FMath::FRandRange(4.f, 11.f) + OutTan * FMath::FRandRange(3.f, 10.f);
            MP.Velocity = SurfaceNormal * FMath::FRandRange(22.f, 52.f)
                + OutTan * FMath::FRandRange(24.f, 62.f)
                + FVector(0.f, 0.f, FMath::FRandRange(12.f, 34.f));
            MP.Roll = FMath::FRandRange(-20.f, 20.f);
            MP.StartSize = bEnemyHit ? FMath::FRandRange(0.32f, 0.48f) : FMath::FRandRange(0.26f, 0.42f);
            MP.EndSize = bEnemyHit ? FMath::FRandRange(1.15f, 1.65f) : FMath::FRandRange(0.92f, 1.38f);
            MP.Lifetime = bHardSurface ? FMath::FRandRange(1.15f, 1.60f) : FMath::FRandRange(0.88f, 1.24f);
            const float Ph = FMath::FRandRange(0.05f, 0.85f);
            MP.PhaseAndFlip = (I % 2 == 0) ? Ph : -Ph;
            MistPuffs.Add(MP);

            VaporISM->AddInstance(FTransform(FRotator::ZeroRotator, MP.Position, FVector(MP.StartSize)), false);
            VaporISM->SetCustomDataValue(I, 0, 0.f, false);
            VaporISM->SetCustomDataValue(I, 1, 0.f, false);
            VaporISM->SetCustomDataValue(I, 2, 0.9f, false);
            VaporISM->SetCustomDataValue(I, 3, MP.PhaseAndFlip, false);
        }
        VaporISM->MarkRenderStateDirty();
        VaporISM->SetVisibility(true, false);
    }

    // 5) Crisp non-shadowing icy-blue impact flash PointLight
    if (FlashLight)
    {
        FlashLight->SetRelativeLocation(SurfaceNormal * 12.f);
        FlashLight->SetIntensity(bEnemyHit ? 5.5f : 3.8f);
        FlashLight->SetAttenuationRadius(bEnemyHit ? 250.f : 210.f);
        FlashLight->SetVisibility(true);
    }

    SetLifeSpan(TotalDuration + 0.15f);
}

void AM4FrostIceShatterEffect::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);
    if (!bActive)
        return;

    Age += DeltaSeconds;
    if (Age >= TotalDuration)
    {
        Destroy();
        return;
    }

    FVector CamLoc = ImpactOrigin + SurfaceNormal * 200.f;
    if (const APlayerCameraManager* Cam = UGameplayStatics::GetPlayerCameraManager(this, 0))
        CamLoc = Cam->GetCameraLocation();

    // 1) Update 18 flying/bouncing crystal debris shards
    if (ShatterDebrisISM && ShatterDebrisISM->IsVisible() && !Debris.IsEmpty())
    {
        bool bAnyAlive = false;
        for (int32 I = 0; I < Debris.Num(); ++I)
        {
            FM4FrostIceSplinterState& S = Debris[I];
            const float T = FMath::Clamp(Age / S.Lifetime, 0.f, 1.f);
            if (T >= 1.f)
            {
                ShatterDebrisISM->UpdateInstanceTransform(I, FTransform(S.Rotation, S.Position, FVector(0.001f)), false, false, true);
                continue;
            }
            bAnyAlive = true;
            S.Velocity.Z -= 860.f * DeltaSeconds;
            S.Position += S.Velocity * DeltaSeconds;

            // Lightweight analytic surface-plane bounce on hard surfaces (zero Chaos rigid bodies!)
            if (bHardSurface && S.Bounces < 2)
            {
                const float SignedDist = FVector::DotProduct(S.Position, SurfaceNormal);
                const float VelN = FVector::DotProduct(S.Velocity, SurfaceNormal);
                if (SignedDist < 1.2f && VelN < 0.f)
                {
                    S.Position += SurfaceNormal * (1.2f - SignedDist);
                    S.Velocity = S.Velocity - SurfaceNormal * (1.42f * VelN);
                    S.Velocity *= 0.68f;
                    S.SpinRate *= 0.62f;
                    ++S.Bounces;
                }
            }
            S.Rotation += S.SpinRate * DeltaSeconds;

            // Keep shards bold through first 60% of flight then smoothly shrink/sublimate
            const float ScaleEnv = 1.f - FMath::SmoothStep(0.58f, 1.0f, T);
            ShatterDebrisISM->UpdateInstanceTransform(I, FTransform(S.Rotation, S.Position, S.BaseScale * FMath::Max(0.002f, ScaleEnv)), false, false, true);
        }
        ShatterDebrisISM->MarkRenderStateDirty();
        if (DebrisMID)
        {
            const float GlowT = FMath::Clamp(Age / 0.85f, 0.f, 1.f);
            DebrisMID->SetScalarParameterValue(TEXT("GlowBoost"), FMath::Lerp(bEnemyHit ? 1.85f : 1.45f, 0.45f, GlowT));
        }
        if (!bAnyAlive)
            ShatterDebrisISM->SetVisibility(false, false);
    }

    // 2) Update embedded hard-surface crystal spike rosette (pop out -> gleam -> melt smoothly)
    if (bHardSurface && EmbeddedSpikesISM && EmbeddedSpikesISM->IsVisible() && !EmbeddedSpikes.IsEmpty())
    {
        const float Pop = FMath::SmoothStep(0.f, 0.065f, Age);
        const float Melt = 1.f - FMath::SmoothStep(TotalDuration - 0.72f, TotalDuration, Age);
        const float ScaleFactor = FMath::Max(0.002f, Pop * Melt);
        for (int32 I = 0; I < EmbeddedSpikes.Num(); ++I)
        {
            const FM4FrostEmbeddedSpikeState& E = EmbeddedSpikes[I];
            EmbeddedSpikesISM->UpdateInstanceTransform(I, FTransform(E.Rotation, E.Location, E.TargetScale * ScaleFactor), false, false, true);
        }
        EmbeddedSpikesISM->MarkRenderStateDirty();
        if (EmbeddedMID)
        {
            const float Gleam = FMath::Lerp(2.15f, 0.75f, FMath::Clamp(Age / 0.65f, 0.f, 1.f)) * Melt;
            EmbeddedMID->SetScalarParameterValue(TEXT("GlowBoost"), Gleam);
        }
    }

    // 3) Update expanding frost shockwave ring & crystal starburst flash
    const float BT = FMath::Clamp(Age / BurstRingDuration, 0.f, 1.f);
    if (BurstRingPrimary && BurstRingPrimary->IsVisible())
    {
        if (BT >= 1.f)
        {
            BurstRingPrimary->SetVisibility(false, false);
        }
        else
        {
            const float RingScale = FMath::Lerp(bEnemyHit ? 0.24f : 0.16f, bEnemyHit ? 1.32f : 0.98f, FMath::Sqrt(BT));
            const float Alpha = FMath::Pow(1.f - BT, 1.35f);
            if (!bHardSurface)
            {
                const FVector ToCam = (CamLoc - BurstRingPrimary->GetComponentLocation()).GetSafeNormal();
                if (!ToCam.IsNearlyZero())
                    BurstRingPrimary->SetWorldRotation(FRotationMatrix::MakeFromZ(ToCam).Rotator());
            }
            BurstRingPrimary->SetWorldScale3D(FVector(RingScale));
            if (BurstMID1)
            {
                BurstMID1->SetScalarParameterValue(TEXT("Progress"), BT);
                BurstMID1->SetScalarParameterValue(TEXT("BurstAlpha"), Alpha);
            }
        }
    }
    if (BurstRingSecondary && BurstRingSecondary->IsVisible())
    {
        if (BT >= 1.f)
        {
            BurstRingSecondary->SetVisibility(false, false);
        }
        else
        {
            const float RingScale2 = FMath::Lerp(0.16f, bEnemyHit ? 1.05f : 0.78f, FMath::Sqrt(BT));
            const float Alpha2 = FMath::Pow(1.f - BT, 1.55f) * 0.82f;
            if (bHardSurface)
            {
                // Billboard secondary burst so it reads strongly from grazing angles too
                const FVector ToCam = (CamLoc - BurstRingSecondary->GetComponentLocation()).GetSafeNormal();
                if (!ToCam.IsNearlyZero())
                    BurstRingSecondary->SetWorldRotation(FRotationMatrix::MakeFromZ(ToCam).Rotator());
            }
            BurstRingSecondary->SetWorldScale3D(FVector(RingScale2));
            if (BurstMID2)
            {
                BurstMID2->SetScalarParameterValue(TEXT("Progress"), BT);
                BurstMID2->SetScalarParameterValue(TEXT("BurstAlpha"), Alpha2);
            }
        }
    }

    // 4) Update 4 drifting 6-Way liquid-nitrogen impact plumes (single ISM batch!)
    if (VaporISM && VaporISM->IsVisible() && !MistPuffs.IsEmpty())
    {
        bool bAnyMistAlive = false;
        const FTransform ZeroTM(FQuat::Identity, FVector::ZeroVector, FVector::ZeroVector);
        for (int32 I = 0; I < MistPuffs.Num(); ++I)
        {
            FM4FrostMistPuffState& MP = MistPuffs[I];
            const float MT = FMath::Clamp(Age / MP.Lifetime, 0.f, 1.f);
            if (MT >= 1.f)
            {
                VaporISM->UpdateInstanceTransform(I, ZeroTM, false, false, true);
                VaporISM->SetCustomDataValue(I, 1, 0.f, false);
                continue;
            }
            bAnyMistAlive = true;
            MP.Velocity.Z -= 22.f * DeltaSeconds; // Subtle cold-vapor sink
            MP.Position += MP.Velocity * DeltaSeconds;
            MP.Velocity *= FMath::Exp(-2.3f * DeltaSeconds);
            const float Sz = FMath::Lerp(MP.StartSize, MP.EndSize, FMath::Sqrt(MT));
            const float Opacity = (bEnemyHit ? 0.78f : 0.68f) * FMath::SmoothStep(0.f, 0.12f, MT) * (1.f - FMath::SmoothStep(0.55f, 1.f, MT));
            const float CoreGlow = FMath::Pow(1.f - MT, 1.65f) * (bEnemyHit ? 0.95f : 0.80f);

            const FVector WorldPos = ImpactOrigin + MP.Position;
            const FVector AxisZ = (CamLoc - WorldPos).GetSafeNormal();
            FVector AxisX = FVector::CrossProduct(FVector::UpVector, AxisZ).GetSafeNormal();
            if (AxisX.IsNearlyZero()) AxisX = FVector::RightVector;
            const FVector AxisY = FVector::CrossProduct(AxisZ, AxisX).GetSafeNormal();
            FMatrix M = FMatrix::Identity;
            M.SetAxes(&AxisX, &AxisY, &AxisZ);
            const FQuat RotQ = M.ToQuat() * FQuat(FVector::ZAxisVector, FMath::DegreesToRadians(MP.Roll));

            VaporISM->UpdateInstanceTransform(I, FTransform(RotQ, WorldPos, FVector(Sz)), true, false, true);
            VaporISM->SetCustomDataValue(I, 0, MT, false);
            VaporISM->SetCustomDataValue(I, 1, Opacity, false);
            VaporISM->SetCustomDataValue(I, 2, CoreGlow, false);
            VaporISM->SetCustomDataValue(I, 3, MP.PhaseAndFlip, false);
        }
        VaporISM->MarkRenderStateDirty();
        if (!bAnyMistAlive)
            VaporISM->SetVisibility(false, false);
    }

    // 5) Decay brief non-shadowing icy-blue impact flash light
    if (FlashLight && FlashLight->IsVisible())
    {
        const float LT = FMath::Clamp(Age / 0.36f, 0.f, 1.f);
        const float Gain = (bEnemyHit ? 5.5f : 3.8f) * (1.f - LT) * (1.f - LT);
        FlashLight->SetIntensity(Gain);
        if (Gain <= 0.03f)
            FlashLight->SetVisibility(false);
    }
}

void AM4FrostIceShatterEffect::EndPlay(EEndPlayReason::Type Reason)
{
    Debris.Reset();
    EmbeddedSpikes.Reset();
    MistPuffs.Reset();
    VaporMID = nullptr;
    Super::EndPlay(Reason);
}

// =============================================================================
// AM4FrostIceShardProjectile — Server-authoritative 10% proc projectile
// =============================================================================
AM4FrostIceShardProjectile::AM4FrostIceShardProjectile()
{
    PrimaryActorTick.bCanEverTick = true;
    bReplicates = true;
    SetReplicateMovement(false);
    SetNetUpdateFrequency(30.f);
    SetMinNetUpdateFrequency(10.f);

    Root = CreateDefaultSubobject<USceneComponent>(TEXT("IceShardRoot"));
    SetRootComponent(Root);

    ShardMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("IceShardMesh"));
    ShardMesh->SetupAttachment(Root);
    TrailMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("IceShardTrailMesh"));
    TrailMesh->SetupAttachment(Root);

    for (UPrimitiveComponent* Prim : { static_cast<UPrimitiveComponent*>(ShardMesh.Get()),
        static_cast<UPrimitiveComponent*>(TrailMesh.Get()) })
    {
        ConfigureVfxPrimitive(Prim);
        Prim->SetVisibility(false, false);
    }

    // Tight non-shadowing electric-blue fluorescent point light (zero activation on Dedicated Server).
    GlowLight = CreateDefaultSubobject<UPointLightComponent>(TEXT("IceShardGlowLight"));
    GlowLight->SetupAttachment(Root);
    GlowLight->SetCastShadows(false);
    GlowLight->SetLightColor(FLinearColor(0.12f, 0.78f, 1.0f));
    GlowLight->SetIntensityUnits(ELightUnits::Candelas);
    GlowLight->SetIntensity(1.45f);
    GlowLight->SetAttenuationRadius(170.f);
    GlowLight->bUseInverseSquaredFalloff = false;
    GlowLight->LightFalloffExponent = 6.5f;
    GlowLight->SetAffectGlobalIllumination(false);
    GlowLight->SetAffectReflection(false);
    GlowLight->SetVolumetricScatteringIntensity(0.f);
    GlowLight->bAffectTranslucentLighting = false;
    GlowLight->SetVisibility(false);
}

void AM4FrostIceShardProjectile::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
    Super::GetLifetimeReplicatedProps(OutLifetimeProps);
    DOREPLIFETIME(AM4FrostIceShardProjectile, NetFlight);
}

double AM4FrostIceShardProjectile::ServerClock() const
{
    const UWorld* W = GetWorld();
    const AGameStateBase* GS = W ? W->GetGameState() : nullptr;
    return GS ? GS->GetServerWorldTimeSeconds() : (W ? W->GetTimeSeconds() : 0.);
}

void AM4FrostIceShardProjectile::Launch(const FVector& Origin, const FVector& Direction,
    float InSpeedCM, float InRangeCM, float Damage, const FColdSteelSkillShot& Snapshot)
{
    if (!HasAuthority())
        return;

    const FVector SafeDir = Direction.GetSafeNormal();
    if (SafeDir.IsNearlyZero())
    {
        Destroy();
        return;
    }

    bInitialized = true;
    CurrentLocation = Origin;
    FlightDirection = SafeDir;
    SpeedCM = FMath::Max(400.f, InSpeedCM);
    MaxRangeCM = FMath::Max(100.f, InRangeCM);
    ShardDamage = FMath::Max(0.f, Damage);
    TraveledCM = 0.f;
    FlightAge = 0.f;
    ImpactAge = 0.f;
    bFinished = false;
    ShardShot = Snapshot;

    // Secondary cryo-shard hit: keep pure physical damage, armor penetration, crit & mastery,
    // while strictly disabling recursive shatter/proc chains.
    ShardShot.ShatterRadiusCM = 0.f;
    ShardShot.ShatterDamageScale = 0.f;
    ShardShot.ElectrifiedRadiusCM = 0.f;
    ShardShot.ElectrifiedMinLevel = 0;
    ShardShot.bRedRidgeFireballOnKill = false;
    ShardShot.bA762EMRailLightning = false;
    ShardShot.bA762AmethystEnergy = false;
    ShardShot.ExtraMasteryExperience = 0;
    ShardShot.WeakpointPercent = 0.f;

    NetFlight.Origin = Origin;
    NetFlight.Direction = SafeDir;
    NetFlight.ImpactPoint = Origin;
    NetFlight.ImpactNormal = -SafeDir;
    NetFlight.Speed = SpeedCM;
    NetFlight.Range = MaxRangeCM;
    NetFlight.StartedAt = ServerClock();
    NetFlight.FinishedAt = -1.;
    NetFlight.bHitEnemy = false;
    NetFlight.bSurfaceHit = false;

    SetActorLocationAndRotation(Origin, SafeDir.Rotation());
    InitClientVisuals();
    ApplyFlightVisualTransform(Origin, 0.f);

    SetLifeSpan(MaxRangeCM / SpeedCM + TrailFadeSeconds + 0.6f);
    ForceNetUpdate();
}

void AM4FrostIceShardProjectile::InitClientVisuals()
{
    if (bVisualsReady || GetNetMode() == NM_DedicatedServer)
        return;

    UStaticMesh* ShardSM = LoadCachedOrSync<UStaticMesh>(M4FrostArcane::IceShardMeshPath);
    UMaterialInterface* ShardMat = LoadCachedOrSync<UMaterialInterface>(M4FrostArcane::IceShardMaterialPath);
    UStaticMesh* TrailSM = LoadCachedOrSync<UStaticMesh>(M4FrostArcane::IceShardTrailMeshPath);
    UMaterialInterface* TrailMat = LoadCachedOrSync<UMaterialInterface>(M4FrostArcane::IceShardTrailMaterialPath);

    if (ShardSM && ShardMesh)
    {
        ShardMesh->SetStaticMesh(ShardSM);
        if (ShardMat)
        {
            ShardMID = UMaterialInstanceDynamic::Create(ShardMat, this);
            ShardMesh->SetMaterial(0, ShardMID);
            ShardMID->SetScalarParameterValue(TEXT("GlowBoost"), 1.35f);
        }
        ShardMesh->SetVisibility(!bFinished, false);
    }

    if (TrailSM && TrailMesh)
    {
        TrailMesh->SetStaticMesh(TrailSM);
        if (TrailMat)
        {
            TrailMID = UMaterialInstanceDynamic::Create(TrailMat, this);
            TrailMesh->SetMaterial(0, TrailMID);
            TrailMID->SetScalarParameterValue(TEXT("TrailAlpha"), 1.0f);
            TrailMID->SetScalarParameterValue(TEXT("GlowBoost"), 1.35f);
        }
        TrailMesh->SetVisibility(true, false);
    }

    if (GlowLight)
        GlowLight->SetVisibility(!bFinished);

    bVisualsReady = true;
}

void AM4FrostIceShardProjectile::ApplyFlightVisualTransform(const FVector& HeadLocation, float InTraveledCM)
{
    if (GetNetMode() == NM_DedicatedServer)
        return;

    const FRotator AimRot = FlightDirection.Rotation();
    SetActorLocationAndRotation(HeadLocation, AimRot);

    if (ShardMesh && !bFinished)
    {
        const float EmergeScale = FMath::Lerp(0.68f, 1.08f, FMath::SmoothStep(0.f, 0.035f, FlightAge));
        ShardMesh->SetRelativeRotation(FRotator(0.f, 0.f, SpinAngleDeg));
        ShardMesh->SetRelativeScale3D(FVector(EmergeScale));
    }

    if (TrailMesh)
    {
        const float TrailLenScale = FMath::Clamp(InTraveledCM / 100.f, 0.08f, MaxTrailLengthCM / 100.f);
        TrailMesh->SetRelativeLocation(FVector::ZeroVector);
        TrailMesh->SetRelativeRotation(FRotator::ZeroRotator);
        TrailMesh->SetRelativeScale3D(FVector(TrailLenScale, 1.08f, 1.08f));
    }
}

void AM4FrostIceShardProjectile::OnRep_Flight()
{
    if (NetFlight.Range <= 0.f)
        return;

    const FVector SafeDir = FVector(NetFlight.Direction).GetSafeNormal();
    FlightDirection = SafeDir.IsNearlyZero() ? FVector::ForwardVector : SafeDir;
    SpeedCM = FMath::Max(400.f, NetFlight.Speed);
    MaxRangeCM = FMath::Max(100.f, NetFlight.Range);

    const double Now = ServerClock();
    FlightAge = static_cast<float>(FMath::Max(0., Now - NetFlight.StartedAt));

    if (!bInitialized)
    {
        bInitialized = true;
        TraveledCM = FMath::Clamp(SpeedCM * FlightAge, 0.f, MaxRangeCM);
        CurrentLocation = FVector(NetFlight.Origin) + FlightDirection * TraveledCM;
        InitClientVisuals();
        ApplyFlightVisualTransform(CurrentLocation, TraveledCM);
    }

    if (NetFlight.FinishedAt >= 0. && !bFinished)
    {
        bFinished = true;
        ImpactAge = static_cast<float>(FMath::Max(0., Now - NetFlight.FinishedAt));
        CachedImpactPoint = FVector(NetFlight.ImpactPoint);
        CachedImpactNormal = FVector(NetFlight.ImpactNormal).GetSafeNormal();
        if (CachedImpactNormal.IsNearlyZero())
            CachedImpactNormal = -FlightDirection;
        bCachedEnemyImpact = NetFlight.bHitEnemy;
        bCachedSurfaceImpact = NetFlight.bSurfaceHit;
        TraveledCM = FVector::Distance(FVector(NetFlight.Origin), CachedImpactPoint);
        CurrentLocation = CachedImpactPoint;
        ApplyFlightVisualTransform(CachedImpactPoint, TraveledCM);
        // Late-join / relevancy re-entry guard: skip spawning stale shatter bursts for impacts older than 0.35s.
        if (ImpactAge <= 0.35f)
            BeginClientImpactEffect(CachedImpactPoint, CachedImpactNormal, bCachedEnemyImpact, bCachedSurfaceImpact);
        else
        {
            bImpactFxStarted = true;
            if (ShardMesh) ShardMesh->SetVisibility(false, false);
            if (GlowLight) GlowLight->SetVisibility(false);
        }
    }
}

void AM4FrostIceShardProjectile::AdvanceAuthority(float StepDistanceCM)
{
    if (bFinished || StepDistanceCM <= 0.f)
        return;

    const FVector Start = CurrentLocation;
    const FVector End = Start + FlightDirection * StepDistanceCM;
    FFPSAttackQuery Query(SCENE_QUERY_STAT(M4FrostIceShard), false, GetOwner());
    Query.AddIgnoredActor(this);

    FHitResult BestEnemyHit;
    bool bFoundEnemy = false;
    float BestEnemyTime = 2.f;

    FHitResult BestWallHit;
    bool bFoundWall = false;
    float BestWallTime = 2.f;

    // Repeat sweep past non-enemy bodies (teammates/companions/corpses) so friendlies never block our ice shard.
    for (int32 Guard = 0; Guard < 8; ++Guard)
    {
        TArray<FHitResult> Hits;
        bool bSkipNonEnemyBody = false;
        RangedAttackQuery::SweepMulti(GetWorld(), GetOwner(), Hits, Start, End, FQuat::Identity,
            ECC_Visibility, FCollisionShape::MakeSphere(ShardSweepRadiusCM), Query);

        for (const FHitResult& Hit : Hits)
        {
            AActor* Target = Hit.GetActor();
            const bool bBody = Target && (Target->IsA<APawn>() || Target->FindComponentByClass<UMonsterCombatComponent>());
            if (bBody)
            {
                const bool bIsEnemy = UFPSMeleeLightningComponent::IsEnemy(Target, GetOwner());
                const UMonsterCombatComponent* Combat = Target->FindComponentByClass<UMonsterCombatComponent>();
                const bool bAlive = !Combat || !Combat->IsDead();
                if (bIsEnemy && bAlive)
                {
                    if (Hit.Time < BestEnemyTime)
                    {
                        BestEnemyTime = Hit.Time;
                        BestEnemyHit = Hit;
                        bFoundEnemy = true;
                    }
                }
                else
                {
                    Query.AddIgnoredActor(Target);
                    bSkipNonEnemyBody |= Hit.bBlockingHit;
                }
            }
            else if (Hit.bBlockingHit)
            {
                if (Hit.Time < BestWallTime)
                {
                    BestWallTime = Hit.Time;
                    BestWallHit = Hit;
                    bFoundWall = true;
                }
            }
        }
        if (!bSkipNonEnemyBody || bFoundEnemy)
            break;
    }

    if (bFoundEnemy && (!bFoundWall || BestEnemyTime <= BestWallTime))
    {
        AActor* Victim = BestEnemyHit.GetActor();
        const FVector ImpactLoc = BestEnemyHit.ImpactPoint.IsNearlyZero()
            ? FMath::Lerp(Start, End, FMath::Clamp(BestEnemyTime, 0.f, 1.f))
            : BestEnemyHit.ImpactPoint;
        const FVector ImpactNrm = BestEnemyHit.ImpactNormal.IsNearlyZero() ? -FlightDirection : BestEnemyHit.ImpactNormal.GetSafeNormal();

        if(ShadowPlate::Intercept(BestEnemyHit,GetOwner(),FlightDirection,ShardDamage,ShadowPlate::EKind::Ice,SpeedCM))
        {
            CurrentLocation=ImpactLoc;
            FinishFlight(ImpactLoc,ImpactNrm,false,true);
            return;
        }
        BestEnemyHit.TraceStart = FVector(NetFlight.Origin);
        FWeaponDamageResult DamageResult;
        const float Applied = ColdSteelSkills::ApplyHit(GetOwner(), BestEnemyHit, ShardDamage, FlightDirection, ShardShot, &DamageResult);

        // Apply 5 stacks of 寒冷 (Chill) to live hit target (automatically replicates via FPSStatusReplicationComponent).
        if (Applied > 0.f && !DamageResult.bKilled && IsValid(Victim))
        {
            if (UCombatStatusFormula* Status = UCombatStatusFormula::GetOrAdd(Victim))
                Status->AddChill(M4FrostArcane::IceShardChillStacks, M4FrostArcane::IceShardChillSeconds, true);
        }

        // Notify shooter UI (hitmarker / floating damage numbers / kill indicator) on both Host and Remote Client!
        if (Applied > 0.f || DamageResult.bKilled)
        {
            if (AFPSGAMECharacter* Character = Cast<AFPSGAMECharacter>(GetOwner()))
            {
                if (Character->IsLocallyControlled())
                {
                    Character->NotifyConfirmedWeaponHit(Victim, Applied, &DamageResult, true);
                }
                else if (AColdSteelPlayerState* PS = Character->GetPlayerState<AColdSteelPlayerState>())
                {
                    FColdSteelNetHitReceipt Receipt;
                    Receipt.Target = Victim;
                    Receipt.Applied = Applied;
                    Receipt.MagicApplied = DamageResult.Applied.MagicPortion(Applied);
                    Receipt.bCritical = DamageResult.bCritical;
                    Receipt.bKilled = DamageResult.bKilled;
                    PS->ClientConfirmHit(Receipt);
                }
            }
        }

        TraveledCM += StepDistanceCM * FMath::Clamp(BestEnemyTime, 0.f, 1.f);
        CurrentLocation = ImpactLoc;
        FinishFlight(ImpactLoc, ImpactNrm, true, false);
        return;
    }

    if (bFoundWall)
    {
        const FVector ImpactLoc = BestWallHit.ImpactPoint.IsNearlyZero()
            ? FMath::Lerp(Start, End, FMath::Clamp(BestWallTime, 0.f, 1.f))
            : BestWallHit.ImpactPoint;
        const FVector ImpactNrm = BestWallHit.ImpactNormal.IsNearlyZero() ? -FlightDirection : BestWallHit.ImpactNormal.GetSafeNormal();
        TraveledCM += StepDistanceCM * FMath::Clamp(BestWallTime, 0.f, 1.f);
        CurrentLocation = ImpactLoc;
        FinishFlight(ImpactLoc, ImpactNrm, false, true);
        return;
    }

    CurrentLocation = End;
    TraveledCM += StepDistanceCM;
    if (TraveledCM >= MaxRangeCM - UE_KINDA_SMALL_NUMBER)
    {
        FinishFlight(CurrentLocation, -FlightDirection, false, false);
        return;
    }

    ApplyFlightVisualTransform(CurrentLocation, TraveledCM);
}

void AM4FrostIceShardProjectile::FinishFlight(const FVector& HitPoint, const FVector& HitNormal, bool bEnemyImpact, bool bSurfaceImpact)
{
    if (bFinished)
        return;

    bFinished = true;
    ImpactAge = 0.f;
    CachedImpactPoint = HitPoint;
    CachedImpactNormal = HitNormal.IsNearlyZero() ? -FlightDirection : HitNormal.GetSafeNormal();
    bCachedEnemyImpact = bEnemyImpact;
    bCachedSurfaceImpact = bSurfaceImpact;

    if (HasAuthority())
    {
        NetFlight.ImpactPoint = HitPoint;
        NetFlight.ImpactNormal = CachedImpactNormal;
        NetFlight.FinishedAt = ServerClock();
        NetFlight.bHitEnemy = bEnemyImpact;
        NetFlight.bSurfaceHit = bSurfaceImpact;
        ForceNetUpdate();
    }

    ApplyFlightVisualTransform(HitPoint, TraveledCM);
    BeginClientImpactEffect(HitPoint, CachedImpactNormal, bEnemyImpact, bSurfaceImpact);
}

void AM4FrostIceShardProjectile::BeginClientImpactEffect(const FVector& HitPoint, const FVector& HitNormal, bool bEnemyImpact, bool bSurfaceImpact)
{
    if (bImpactFxStarted || GetNetMode() == NM_DedicatedServer)
        return;

    bImpactFxStarted = true;
    InitClientVisuals();

    if (ShardMesh)
        ShardMesh->SetVisibility(false, false);
    if (GlowLight)
        GlowLight->SetVisibility(false);

    // Spawn decoupled client-only shatter effect on real target or hard-surface impacts so full 1.45s / 2.45s
    // shatter + bouncing shards + frost shockwave + embedded hard-surface crystal spikes play cleanly on all clients!
    if ((bEnemyImpact || bSurfaceImpact) && GetWorld())
    {
        FActorSpawnParameters Spawn;
        Spawn.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
        Spawn.ObjectFlags = RF_Transient;
        if (AM4FrostIceShatterEffect* Shatter = GetWorld()->SpawnActor<AM4FrostIceShatterEffect>(HitPoint, FRotator::ZeroRotator, Spawn))
            Shatter->InitializeShatter(HitPoint, HitNormal, FlightDirection, bEnemyImpact, bSurfaceImpact);
    }
}

void AM4FrostIceShardProjectile::TickClientTrailFade(float DeltaSeconds)
{
    if (GetNetMode() == NM_DedicatedServer)
        return;

    const float T = FMath::Clamp(ImpactAge / TrailFadeSeconds, 0.f, 1.f);
    const float InvT = 1.f - T;
    if (TrailMID)
    {
        TrailMID->SetScalarParameterValue(TEXT("TrailAlpha"), FMath::Pow(InvT, 1.4f));
        TrailMID->SetScalarParameterValue(TEXT("GlowBoost"), FMath::Lerp(1.65f, 0.15f, T));
    }
}

void AM4FrostIceShardProjectile::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);
    if (!bInitialized)
        return;

    FlightAge += DeltaSeconds;
    SpinAngleDeg = FMath::Fmod(SpinAngleDeg + ShardSpinDegPerSec * DeltaSeconds, 360.f);

    if (!bFinished)
    {
        if (HasAuthority())
        {
            const float Remaining = FMath::Max(0.f, MaxRangeCM - TraveledCM);
            AdvanceAuthority(FMath::Min(Remaining, SpeedCM * DeltaSeconds));
        }
        else
        {
            const float Step = FMath::Min(FMath::Max(0.f, MaxRangeCM - TraveledCM), SpeedCM * DeltaSeconds);
            TraveledCM += Step;
            CurrentLocation = FVector(NetFlight.Origin) + FlightDirection * TraveledCM;
            ApplyFlightVisualTransform(CurrentLocation, TraveledCM);
            // Wait for authoritative NetFlight.FinishedAt on range expiry so a late server impact packet
            // arriving 1 frame after client extrapolation still triggers full crystal shatter VFX.
            if (TraveledCM >= MaxRangeCM - UE_KINDA_SMALL_NUMBER && FlightAge >= (MaxRangeCM / SpeedCM) + 0.35f)
            {
                bFinished = true;
                ImpactAge = 0.f;
                BeginClientImpactEffect(CurrentLocation, -FlightDirection, false, false);
            }
        }
        return;
    }

    ImpactAge += DeltaSeconds;
    TickClientTrailFade(DeltaSeconds);

    if (HasAuthority())
    {
        const float DestroyDelay = (GetNetMode() == NM_DedicatedServer)
            ? DedicatedServerCleanupGrace
            : (TrailFadeSeconds + 0.06f);
        if (ImpactAge >= DestroyDelay)
            Destroy();
    }
}

void AM4FrostIceShardProjectile::EndPlay(EEndPlayReason::Type Reason)
{
    Super::EndPlay(Reason);
}
