#include "ArcaneGlassShieldComponent.h"

#include "Components/InstancedStaticMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/GameInstance.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/Actor.h"
#include "HAL/IConsoleManager.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"

namespace ArcaneGlassShieldConst
{
    constexpr const TCHAR* SphereMeshPath = TEXT("/Engine/BasicShapes/Sphere.Sphere");
    constexpr const TCHAR* FallbackMasterMatPath = TEXT("/Game/Monsters/MineZombies/SharedVFX/M_ArcaneGlassShield.M_ArcaneGlassShield");
    constexpr float BasicSphereRadiusCM = 50.f;
    static const FName HitParamNames[4] = {
        TEXT("Hit0"), TEXT("Hit1"), TEXT("Hit2"), TEXT("Hit3")
    };
}

static TAutoConsoleVariable<int32> CVarArcaneShieldEnable(
    TEXT("fps.ArcaneShield.Enable"),
    1,
    TEXT("Enable refractive glass-energy passive shield dome & shatter shards (1=On, 0=Off)."),
    ECVF_Default);

static TAutoConsoleVariable<int32> CVarArcaneShieldPreset(
    TEXT("fps.ArcaneShield.Preset"),
    0,
    TEXT("ArcaneGlassShield shader preset: 0=R(L+O+G)+#4Crack(Default), 1=LiquidGlass(L), 2=CausticWeb(O), 3=AuroraCurtain(P), 4=HighCrackShowcase(#4)."),
    ECVF_Default);

UArcaneGlassShieldComponent::UArcaneGlassShieldComponent()
{
    PrimaryComponentTick.bCanEverTick = true;
    PrimaryComponentTick.bStartWithTickEnabled = true;
    SetIsReplicatedByDefault(false);
}

bool UArcaneGlassShieldComponent::IsDedicatedServerRuntime() const
{
    if (IsRunningDedicatedServer()) return true;
    if (GetNetMode() == NM_DedicatedServer) return true;
    if (const UWorld* W = GetWorld())
    {
        if (W->GetNetMode() == NM_DedicatedServer) return true;
        if (const UGameInstance* GI = W->GetGameInstance(); GI && GI->IsDedicatedServerInstance()) return true;
    }
    return false;
}

void UArcaneGlassShieldComponent::GatherAssetPaths(TArray<FSoftObjectPath>& Out, const FArcaneGlassShieldConfig& InConfig)
{
    Out.AddUnique(FSoftObjectPath(ArcaneGlassShieldConst::SphereMeshPath));
    Out.AddUnique(FSoftObjectPath(ArcaneGlassShieldConst::FallbackMasterMatPath));
    if (InConfig.ShieldMaterialPath.IsValid()) Out.AddUnique(InConfig.ShieldMaterialPath);
    if (InConfig.ShardMeshPath.IsValid()) Out.AddUnique(InConfig.ShardMeshPath);
    if (InConfig.ShardMaterialPath.IsValid()) Out.AddUnique(InConfig.ShardMaterialPath);
    if (InConfig.ImpactSoundPath.IsValid()) Out.AddUnique(InConfig.ImpactSoundPath);
}

void UArcaneGlassShieldComponent::Configure(const FArcaneGlassShieldConfig& InConfig)
{
    Config = InConfig;
    LastAppliedScaleMult = -1.f;
    if (bVisualsBuilt && ShieldDomeMesh)
    {
        UpdateDomeTransform(1.f);
    }
}

void UArcaneGlassShieldComponent::BeginPlay()
{
    Super::BeginPlay();
    if (IsDedicatedServerRuntime())
    {
        SetComponentTickEnabled(false);
        return;
    }
    EnsureVisualsBuilt();
}

void UArcaneGlassShieldComponent::EndPlay(const EEndPlayReason::Type Reason)
{
    ClearImmediately();
    if (ShieldDomeMesh)
    {
        ShieldDomeMesh->DestroyComponent();
        ShieldDomeMesh = nullptr;
    }
    if (ShardsISM)
    {
        ShardsISM->DestroyComponent();
        ShardsISM = nullptr;
    }
    ShieldMID = nullptr;
    Super::EndPlay(Reason);
}

void UArcaneGlassShieldComponent::EnsureVisualsBuilt()
{
    if (bVisualsBuilt || IsDedicatedServerRuntime()) return;
    AActor* Owner = GetOwner();
    if (!Owner || !Owner->GetRootComponent()) return;

    UStaticMesh* SphereSM = LoadObject<UStaticMesh>(nullptr, ArcaneGlassShieldConst::SphereMeshPath);
    UMaterialInterface* ShieldMat = Config.ShieldMaterialPath.IsValid()
        ? LoadObject<UMaterialInterface>(nullptr, *Config.ShieldMaterialPath.ToString())
        : nullptr;
    if (!ShieldMat)
    {
        ShieldMat = LoadObject<UMaterialInterface>(nullptr, ArcaneGlassShieldConst::FallbackMasterMatPath);
    }
    if (!SphereSM || !ShieldMat)
    {
        return;
    }

    ShieldDomeMesh = NewObject<UStaticMeshComponent>(Owner, TEXT("ArcaneGlassShieldDome"));
    if (ShieldDomeMesh)
    {
        ShieldDomeMesh->SetupAttachment(Owner->GetRootComponent());
        // World-aligned rotation so owner spins (e.g., Great Whirlwind) never twist impact ripples/cracks
        // and unit-sphere LocalPoint aligns 1:1 with ComputeImpactLocalUnitDir().
        ShieldDomeMesh->SetAbsolute(false, true, true);
        ShieldDomeMesh->SetStaticMesh(SphereSM);
        ShieldDomeMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        ShieldDomeMesh->SetCollisionResponseToAllChannels(ECR_Ignore);
        ShieldDomeMesh->SetCanEverAffectNavigation(false);
        ShieldDomeMesh->SetGenerateOverlapEvents(false);
        ShieldDomeMesh->SetCastShadow(false);
        ShieldDomeMesh->SetVisibleInRayTracing(false);
        ShieldDomeMesh->bAffectDistanceFieldLighting = false;
        ShieldDomeMesh->bAffectDynamicIndirectLighting = false;
        ShieldDomeMesh->bReceivesDecals = false;
        ShieldDomeMesh->SetCullDistance(Config.CullDistanceCM);
        ShieldDomeMesh->SetTranslucentSortPriority(Config.TranslucentSortPriority);
        ShieldDomeMesh->SetVisibility(false, true);
        ShieldDomeMesh->RegisterComponent();

        ShieldMID = ShieldDomeMesh->CreateDynamicMaterialInstance(0, ShieldMat);
        if (ShieldMID)
        {
            for (const FName& Name : ArcaneGlassShieldConst::HitParamNames)
            {
                ShieldMID->SetVectorParameterValue(Name, FLinearColor(0.f, 0.f, 0.f, -10.f));
            }
            ShieldMID->SetScalarParameterValue(TEXT("ShieldTime"), ShieldTime);
            ShieldMID->SetScalarParameterValue(TEXT("ShieldRatio"), SmoothedRatio);
            ShieldMID->SetScalarParameterValue(TEXT("DamageRatio"), 1.f - SmoothedRatio);
            ShieldMID->SetScalarParameterValue(TEXT("RegenPulse"), 0.f);
            ShieldMID->SetScalarParameterValue(TEXT("BreakFlash"), 0.f);
            ShieldMID->SetScalarParameterValue(TEXT("FadeAlpha"), FadeAlpha);
            LastAppliedShieldRatio = SmoothedRatio;
            LastAppliedDamageRatio = 1.f - SmoothedRatio;
            LastAppliedRegenPulse = 0.f;
            LastAppliedBreakFlash = 0.f;
            LastAppliedFadeAlpha = FadeAlpha;
            LastAppliedEmissiveScale = -1.f;
        }
        LastAppliedScaleMult = -1.f;
        UpdateDomeTransform(1.f);
    }

    // Pooled 1-draw-call shell-peel shard ISM (kept hidden with 0 draw cost while idle)
    if (Config.ShardMeshPath.IsValid())
    {
        if (UStaticMesh* ShardSM = LoadObject<UStaticMesh>(nullptr, *Config.ShardMeshPath.ToString()))
        {
            ShardsISM = NewObject<UInstancedStaticMeshComponent>(Owner, TEXT("ArcaneGlassShieldShardsISM"));
            if (ShardsISM)
            {
                ShardsISM->SetupAttachment(Owner->GetRootComponent());
                ShardsISM->SetAbsolute(true, true, true);
                ShardsISM->SetStaticMesh(ShardSM);
                if (Config.ShardMaterialPath.IsValid())
                {
                    if (UMaterialInterface* ShardMat = LoadObject<UMaterialInterface>(nullptr, *Config.ShardMaterialPath.ToString()))
                    {
                        ShardsISM->SetMaterial(0, ShardMat);
                    }
                }
                ShardsISM->SetCollisionEnabled(ECollisionEnabled::NoCollision);
                ShardsISM->SetCollisionResponseToAllChannels(ECR_Ignore);
                ShardsISM->SetCanEverAffectNavigation(false);
                ShardsISM->SetGenerateOverlapEvents(false);
                ShardsISM->SetCastShadow(false);
                ShardsISM->SetVisibleInRayTracing(false);
                ShardsISM->bAffectDistanceFieldLighting = false;
                ShardsISM->bAffectDynamicIndirectLighting = false;
                ShardsISM->bReceivesDecals = false;
                ShardsISM->SetCullDistances(2600, 3600);
                ShardsISM->SetVisibility(false, true);
                ShardsISM->RegisterComponent();

                ShardPool.SetNum(MaxShardPool);
                ShardsISM->ClearInstances();
                for (int32 i = 0; i < MaxShardPool; ++i)
                {
                    ShardsISM->AddInstance(FTransform(FRotator::ZeroRotator, FVector::ZeroVector, FVector::ZeroVector), true);
                }
            }
        }
    }

    if (Config.ImpactSoundPath.IsValid())
    {
        ImpactSoundAsset = LoadObject<USoundBase>(nullptr, *Config.ImpactSoundPath.ToString());
        ImpactSoundAttenuation = NewObject<USoundAttenuation>(this);
        if (ImpactSoundAttenuation)
        {
            ImpactSoundAttenuation->Attenuation.bAttenuate = true;
            ImpactSoundAttenuation->Attenuation.bSpatialize = true;
            ImpactSoundAttenuation->Attenuation.FalloffDistance = 2400.f;
            ImpactSoundAttenuation->Attenuation.AttenuationShapeExtents = FVector(220.f, 0.f, 0.f);
        }
    }

    bVisualsBuilt = true;
    LastAppliedPreset = -1;
}

FVector UArcaneGlassShieldComponent::GetShieldWorldCenter() const
{
    const AActor* Owner = GetOwner();
    return Owner ? (Owner->GetActorLocation() + Config.RelativeOffsetCM) : FVector::ZeroVector;
}

bool UArcaneGlassShieldComponent::OwnsMeshComponent(const UPrimitiveComponent* Comp) const
{
    return Comp != nullptr && (Comp == ShieldDomeMesh.Get() || Comp == ShardsISM.Get());
}

FVector UArcaneGlassShieldComponent::ComputeImpactLocalUnitDir(const FVector& WorldImpactPoint) const
{
    const FVector Axes(
        FMath::Max(10.f, Config.EllipsoidAxesCM.X),
        FMath::Max(10.f, Config.EllipsoidAxesCM.Y),
        FMath::Max(10.f, Config.EllipsoidAxesCM.Z));
    const FVector Delta = WorldImpactPoint - GetShieldWorldCenter();
    const FVector Scaled(Delta.X / Axes.X, Delta.Y / Axes.Y, Delta.Z / Axes.Z);
    return Scaled.GetSafeNormal(UE_SMALL_NUMBER, FVector::ForwardVector);
}

void UArcaneGlassShieldComponent::UpdateDomeTransform(float ScaleMultiplier)
{
    if (!ShieldDomeMesh) return;
    const float ClampedMult = FMath::Max(0.1f, ScaleMultiplier);
    if (FMath::IsNearlyEqual(ClampedMult, LastAppliedScaleMult, 1e-4f)) return;
    LastAppliedScaleMult = ClampedMult;
    const FVector Axes = Config.EllipsoidAxesCM * ClampedMult;
    ShieldDomeMesh->SetRelativeLocation(Config.RelativeOffsetCM);
    ShieldDomeMesh->SetWorldRotation(FRotator::ZeroRotator);
    ShieldDomeMesh->SetWorldScale3D(Axes / ArcaneGlassShieldConst::BasicSphereRadiusCM);
}

void UArcaneGlassShieldComponent::SetShieldState(float CurrentShield, float MaxShield, bool bOwnerActive)
{
    bOwnerActiveFlag = bOwnerActive;
    const float SafeMax = FMath::Max(1.f, MaxShield);
    const float NewRatio = bOwnerActive ? FMath::Clamp(CurrentShield / SafeMax, 0.f, 1.f) : 0.f;

    if (!bHasInitializedRatio)
    {
        bHasInitializedRatio = true;
        SmoothedRatio = NewRatio;
        PrevReportedShield = CurrentShield;
    }
    else if (bOwnerActive && CurrentShield > PrevReportedShield + 0.35f)
    {
        // Detect active regeneration on both authority and replicated clients (zero extra RPCs!)
        RegenPulse = FMath::Min(1.f, RegenPulse + 0.45f);
    }

    PrevReportedShield = CurrentShield;
    TargetRatio = NewRatio;

    if (!bOwnerActive)
    {
        BreakBurstRemaining = 0.f;
        RegenPulse = 0.f;
    }
    else if ((NewRatio > 0.008f || SmoothedRatio > 0.008f) && !IsComponentTickEnabled() && !IsDedicatedServerRuntime())
    {
        SetComponentTickEnabled(true);
    }
}

void UArcaneGlassShieldComponent::NotifyShieldImpact(const FVector& LocalUnitDir, float Intensity)
{
    if (IsDedicatedServerRuntime()) return;
    if (CVarArcaneShieldEnable.GetValueOnGameThread() == 0) return;
    if (!IsComponentTickEnabled()) SetComponentTickEnabled(true);
    EnsureVisualsBuilt();
    if (!ShieldMID) return;

    const FVector Dir = LocalUnitDir.GetSafeNormal(UE_SMALL_NUMBER, FVector::ForwardVector);
    LastImpactLocalDir = Dir;

    ShieldMID->SetVectorParameterValue(
        ArcaneGlassShieldConst::HitParamNames[HitRingSlot],
        FLinearColor(Dir.X, Dir.Y, Dir.Z, ShieldTime));
    HitRingSlot = (HitRingSlot + 1) % UE_ARRAY_COUNT(ArcaneGlassShieldConst::HitParamNames);

    // Peel 5..8 small glowing glass splinters cleanly off the ellipsoid impact spot
    const int32 ShardCount = FMath::Clamp(FMath::RoundToInt(4.f + 3.5f * Intensity), 4, 8);
    SpawnImpactShards(Dir, ShardCount, FMath::Clamp(Intensity, 0.65f, 1.45f));

    // Soft throttled crystal-glass impact chime (prevents rapid-fire audio clipping)
    if (ImpactSoundAsset && (ShieldTime - LastImpactSoundTime >= 0.095f))
    {
        LastImpactSoundTime = ShieldTime;
        const FVector WorldSpot = GetShieldWorldCenter() + Dir * Config.EllipsoidAxesCM;
        const float Pitch = FMath::FRandRange(1.22f, 1.44f);
        const float Vol = FMath::Clamp(0.32f + 0.16f * Intensity, 0.28f, 0.52f);
        UGameplayStatics::PlaySoundAtLocation(this, ImpactSoundAsset, WorldSpot, Vol, Pitch, 0.f, ImpactSoundAttenuation);
    }
}

void UArcaneGlassShieldComponent::NotifyShieldBreak(const FVector& LastHitLocalDir)
{
    if (IsDedicatedServerRuntime()) return;
    if (CVarArcaneShieldEnable.GetValueOnGameThread() == 0) return;
    if (!IsComponentTickEnabled()) SetComponentTickEnabled(true);
    EnsureVisualsBuilt();

    const FVector Dir = LastHitLocalDir.GetSafeNormal(UE_SMALL_NUMBER, LastImpactLocalDir);
    LastImpactLocalDir = Dir;
    BreakBurstRemaining = BreakBurstDuration;
    TargetRatio = 0.f;
    RegenPulse = 0.f;

    if (ShieldMID)
    {
        ShieldMID->SetVectorParameterValue(
            ArcaneGlassShieldConst::HitParamNames[HitRingSlot],
            FLinearColor(Dir.X, Dir.Y, Dir.Z, ShieldTime));
        HitRingSlot = (HitRingSlot + 1) % UE_ARRAY_COUNT(ArcaneGlassShieldConst::HitParamNames);
    }

    SpawnBreakShellShards(Dir);
}

void UArcaneGlassShieldComponent::SetArcaneFadeAlpha(float Alpha)
{
    FadeAlpha = FMath::Clamp(Alpha, 0.f, 1.f);
    if (ShieldMID && !FMath::IsNearlyEqual(FadeAlpha, LastAppliedFadeAlpha, 1e-3f))
    {
        LastAppliedFadeAlpha = FadeAlpha;
        ShieldMID->SetScalarParameterValue(TEXT("FadeAlpha"), FadeAlpha);
    }
}

void UArcaneGlassShieldComponent::SetPhaseBoost(float Boost)
{
    PhaseBoost = FMath::Clamp(Boost, 0.5f, 2.0f);
}

void UArcaneGlassShieldComponent::ClearImmediately()
{
    TargetRatio = 0.f;
    SmoothedRatio = 0.f;
    RegenPulse = 0.f;
    BreakBurstRemaining = 0.f;
    bOwnerActiveFlag = false;
    if (ShieldDomeMesh)
    {
        ShieldDomeMesh->SetVisibility(false, true);
    }
    ClearShards();
    SetComponentTickEnabled(false);
}

void UArcaneGlassShieldComponent::ApplyPresetOverrides(int32 PresetIndex)
{
    if (!ShieldMID) return;
    LastAppliedPreset = PresetIndex;

    // 0: Default R(L+O+G) + #4 Cracks/Facets
    float WLiquid = 1.0f;
    float WCaustic = 1.0f;
    float WCurtain = 1.0f;
    float WAurora = 0.0f;
    float WCrack = 1.0f;
    float WFacet = 1.0f;

    if (PresetIndex == 1) // Pure Liquid Glass (L)
    {
        WLiquid = 1.20f; WCaustic = 0.18f; WCurtain = 0.25f; WAurora = 0.0f; WCrack = 0.75f; WFacet = 0.75f;
    }
    else if (PresetIndex == 2) // Strong Underwater Caustic Web (O)
    {
        WLiquid = 0.85f; WCaustic = 1.55f; WCurtain = 0.55f; WAurora = 0.0f; WCrack = 0.90f; WFacet = 0.90f;
    }
    else if (PresetIndex == 3) // Aurora Curtain (P)
    {
        WLiquid = 0.85f; WCaustic = 0.45f; WCurtain = 0.85f; WAurora = 1.15f; WCrack = 0.85f; WFacet = 0.85f;
    }
    else if (PresetIndex == 4) // High Crack & Glowing Broken Facets Showcase (#4)
    {
        WLiquid = 1.0f; WCaustic = 0.85f; WCurtain = 0.90f; WAurora = 0.0f; WCrack = 1.25f; WFacet = 1.35f;
    }

    ShieldMID->SetScalarParameterValue(TEXT("WeightLiquid"), WLiquid);
    ShieldMID->SetScalarParameterValue(TEXT("WeightCaustic"), WCaustic);
    ShieldMID->SetScalarParameterValue(TEXT("WeightCurtain"), WCurtain);
    ShieldMID->SetScalarParameterValue(TEXT("WeightAurora"), WAurora);
    ShieldMID->SetScalarParameterValue(TEXT("WeightCrack"), WCrack);
    ShieldMID->SetScalarParameterValue(TEXT("WeightFacetGlow"), WFacet);
}

void UArcaneGlassShieldComponent::SpawnImpactShards(const FVector& LocalUnitDir, int32 Count, float SpeedScale)
{
    if (!ShardsISM || ShardPool.Num() != MaxShardPool) return;
    const FVector Center = GetShieldWorldCenter();
    const FVector Axes = Config.EllipsoidAxesCM;

    const FVector RefUp = FMath::Abs(LocalUnitDir.Z) < 0.9f ? FVector::UpVector : FVector::ForwardVector;
    const FVector TangU = FVector::CrossProduct(RefUp, LocalUnitDir).GetSafeNormal();
    const FVector TangV = FVector::CrossProduct(LocalUnitDir, TangU).GetSafeNormal();

    for (int32 i = 0; i < Count; ++i)
    {
        FShellShard& S = ShardPool[NextShardSlot];
        NextShardSlot = (NextShardSlot + 1) % MaxShardPool;
        if (!S.bActive)
        {
            S.bActive = true;
            ++ActiveShardCount;
        }

        const float Ang = FMath::FRandRange(0.f, 2.f * PI);
        const float Spread = FMath::FRandRange(0.04f, 0.24f);
        const FVector Dir = (LocalUnitDir + (TangU * FMath::Cos(Ang) + TangV * FMath::Sin(Ang)) * Spread).GetSafeNormal();
        S.WorldPos = Center + Dir * Axes;
        const FVector OutVel = (Dir + FVector(0.f, 0.f, FMath::FRandRange(0.12f, 0.42f))).GetSafeNormal();
        S.Vel = OutVel * FMath::FRandRange(220.f, 440.f) * SpeedScale;
        S.Rot = FRotator(FMath::FRandRange(-180.f, 180.f), FMath::FRandRange(-180.f, 180.f), FMath::FRandRange(-180.f, 180.f));
        S.AngVel = FRotator(FMath::FRandRange(-520.f, 520.f), FMath::FRandRange(-520.f, 520.f), FMath::FRandRange(-520.f, 520.f));
        const float Sc = FMath::FRandRange(0.46f, 0.84f);
        S.BaseScale = FVector(Sc * 1.45f, Sc * 0.42f, Sc * 1.15f);
        S.Age = 0.f;
        S.Life = FMath::FRandRange(0.50f, 0.85f);
        S.bBounced = false;
    }
    if (!ShardsISM->IsVisible())
    {
        ShardsISM->SetVisibility(true, true);
    }
}

void UArcaneGlassShieldComponent::SpawnBreakShellShards(const FVector& LastHitLocalDir)
{
    if (!ShardsISM || ShardPool.Num() != MaxShardPool) return;
    const FVector Center = GetShieldWorldCenter();
    const FVector Axes = Config.EllipsoidAxesCM;

    // Golden-angle Fibonacci distribution across the entire ellipsoid dome for authentic shell shatter!
    constexpr int32 BurstCount = 32;
    constexpr float GoldenAngle = 2.39996323f;
    for (int32 i = 0; i < BurstCount; ++i)
    {
        FShellShard& S = ShardPool[NextShardSlot];
        NextShardSlot = (NextShardSlot + 1) % MaxShardPool;
        if (!S.bActive)
        {
            S.bActive = true;
            ++ActiveShardCount;
        }

        const float Y = 1.f - (2.f * (float(i) + 0.5f) / float(BurstCount));
        const float Rad = FMath::Sqrt(FMath::Max(0.f, 1.f - Y * Y));
        const float Theta = GoldenAngle * float(i);
        const FVector UnitDir(FMath::Cos(Theta) * Rad, FMath::Sin(Theta) * Rad, Y);

        S.WorldPos = Center + UnitDir * Axes;
        const float HitBias = 0.85f + 0.45f * FMath::Max(0.f, FVector::DotProduct(UnitDir, LastHitLocalDir));
        S.Vel = (UnitDir * FMath::FRandRange(340.f, 620.f) * HitBias) + FVector(0.f, 0.f, FMath::FRandRange(70.f, 210.f));
        S.Rot = UnitDir.Rotation() + FRotator(FMath::FRandRange(-45.f, 45.f), FMath::FRandRange(-45.f, 45.f), FMath::FRandRange(-45.f, 45.f));
        S.AngVel = FRotator(FMath::FRandRange(-620.f, 620.f), FMath::FRandRange(-620.f, 620.f), FMath::FRandRange(-620.f, 620.f));
        const float Sc = FMath::FRandRange(0.82f, 1.42f);
        S.BaseScale = FVector(Sc * 1.55f, Sc * 0.36f, Sc * 1.30f);
        S.Age = 0.f;
        S.Life = FMath::FRandRange(0.85f, 1.38f);
        S.bBounced = false;
    }
    if (!ShardsISM->IsVisible())
    {
        ShardsISM->SetVisibility(true, true);
    }
}

void UArcaneGlassShieldComponent::ClearShards()
{
    ActiveShardCount = 0;
    for (FShellShard& S : ShardPool) S.bActive = false;
    if (ShardsISM)
    {
        for (int32 i = 0; i < ShardsISM->GetInstanceCount(); ++i)
        {
            ShardsISM->UpdateInstanceTransform(i, FTransform(FRotator::ZeroRotator, FVector::ZeroVector, FVector::ZeroVector), true, false, true);
        }
        ShardsISM->MarkRenderStateDirty();
        ShardsISM->SetVisibility(false, true);
    }
}

void UArcaneGlassShieldComponent::TickShards(float DeltaTime)
{
    if (!ShardsISM || ActiveShardCount <= 0) return;

    const float FloorZ = GetOwner() ? (GetOwner()->GetActorLocation().Z - Config.EllipsoidAxesCM.Z * 0.72f) : -1e6f;
    bool bAnyDirty = false;
    int32 AliveNow = 0;

    for (int32 i = 0; i < ShardPool.Num(); ++i)
    {
        FShellShard& S = ShardPool[i];
        if (!S.bActive) continue;

        S.Age += DeltaTime;
        if (S.Age >= S.Life)
        {
            S.bActive = false;
            ShardsISM->UpdateInstanceTransform(i, FTransform(FRotator::ZeroRotator, FVector::ZeroVector, FVector::ZeroVector), true, false, true);
            bAnyDirty = true;
            continue;
        }

        S.Vel.Z -= 1180.f * DeltaTime;
        S.Vel *= FMath::Clamp(1.f - 1.15f * DeltaTime, 0.5f, 1.f);
        S.WorldPos += S.Vel * DeltaTime;
        if (!S.bBounced && S.WorldPos.Z < FloorZ)
        {
            S.bBounced = true;
            S.WorldPos.Z = FloorZ;
            S.Vel.Z = FMath::Abs(S.Vel.Z) * 0.34f;
            S.Vel.X *= 0.62f;
            S.Vel.Y *= 0.62f;
        }
        S.Rot += S.AngVel * DeltaTime;

        const float Alpha = S.Age / FMath::Max(0.05f, S.Life);
        const float Shrink = 1.f - FMath::SmoothStep(0.58f, 1.f, Alpha);
        ShardsISM->UpdateInstanceTransform(i, FTransform(S.Rot, S.WorldPos, S.BaseScale * Shrink), true, false, true);
        bAnyDirty = true;
        ++AliveNow;
    }

    ActiveShardCount = AliveNow;
    if (bAnyDirty)
    {
        ShardsISM->MarkRenderStateDirty();
    }
    if (ActiveShardCount == 0 && ShardsISM->IsVisible())
    {
        ShardsISM->SetVisibility(false, true);
    }
}

void UArcaneGlassShieldComponent::TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction)
{
    Super::TickComponent(DeltaTime, TickType, ThisTickFunction);
    if (IsDedicatedServerRuntime())
    {
        SetComponentTickEnabled(false);
        return;
    }

    const bool bEnabled = (CVarArcaneShieldEnable.GetValueOnGameThread() != 0);
    if (!bEnabled)
    {
        if (ShieldDomeMesh && ShieldDomeMesh->IsVisible()) ShieldDomeMesh->SetVisibility(false, true);
        if (ActiveShardCount > 0) ClearShards();
        return;
    }

    EnsureVisualsBuilt();
    ShieldTime += DeltaTime;

    if (ActiveShardCount > 0)
    {
        TickShards(DeltaTime);
    }

    if (!ShieldDomeMesh || !ShieldMID) return;

    // Smoothly track ratio & decay regeneration/break pulses
    SmoothedRatio = FMath::FInterpTo(SmoothedRatio, TargetRatio, DeltaTime, (TargetRatio > SmoothedRatio) ? 7.f : 14.f);
    RegenPulse = FMath::Max(0.f, RegenPulse - DeltaTime * 1.15f);

    float BreakFlash = 0.f;
    float ScaleMult = 1.f;
    if (BreakBurstRemaining > 0.f)
    {
        BreakBurstRemaining = FMath::Max(0.f, BreakBurstRemaining - DeltaTime);
        const float T = 1.f - (BreakBurstRemaining / FMath::Max(0.05f, BreakBurstDuration));
        BreakFlash = FMath::Sin(FMath::Clamp(T, 0.f, 1.f) * PI);
        ScaleMult = FMath::Lerp(1.f, 1.16f, FMath::SmoothStep(0.f, 1.f, T));
    }

    const bool bShouldShow = bOwnerActiveFlag && (FadeAlpha < 0.985f) && (SmoothedRatio > 0.008f || BreakBurstRemaining > 0.f);
    if (ShieldDomeMesh->IsVisible() != bShouldShow)
    {
        ShieldDomeMesh->SetVisibility(bShouldShow, true);
    }
    if (!bShouldShow)
    {
        if (ActiveShardCount == 0 && BreakBurstRemaining <= 0.f && (!bOwnerActiveFlag || (TargetRatio <= 0.008f && SmoothedRatio <= 0.008f)))
        {
            SetComponentTickEnabled(false);
        }
        return;
    }

    UpdateDomeTransform(ScaleMult);

    const int32 Preset = FMath::Clamp(CVarArcaneShieldPreset.GetValueOnGameThread(), 0, 4);
    if (Preset != LastAppliedPreset)
    {
        ApplyPresetOverrides(Preset);
    }

    float EffectiveDamage = FMath::Clamp(1.f - SmoothedRatio, 0.f, 1.f);
    if (Preset == 4)
    {
        // High-crack showcase mode lets user immediately inspect Video 2 #4 fractured facets at full HP
        EffectiveDamage = FMath::Max(EffectiveDamage, 0.80f);
    }
    const float DesiredEmissive = 1.10f * PhaseBoost;

    ShieldMID->SetScalarParameterValue(TEXT("ShieldTime"), ShieldTime);
    if (!FMath::IsNearlyEqual(SmoothedRatio, LastAppliedShieldRatio, 1e-3f))
    {
        LastAppliedShieldRatio = SmoothedRatio;
        ShieldMID->SetScalarParameterValue(TEXT("ShieldRatio"), SmoothedRatio);
    }
    if (!FMath::IsNearlyEqual(EffectiveDamage, LastAppliedDamageRatio, 1e-3f))
    {
        LastAppliedDamageRatio = EffectiveDamage;
        ShieldMID->SetScalarParameterValue(TEXT("DamageRatio"), EffectiveDamage);
    }
    if (!FMath::IsNearlyEqual(RegenPulse, LastAppliedRegenPulse, 1e-3f))
    {
        LastAppliedRegenPulse = RegenPulse;
        ShieldMID->SetScalarParameterValue(TEXT("RegenPulse"), RegenPulse);
    }
    if (!FMath::IsNearlyEqual(BreakFlash, LastAppliedBreakFlash, 1e-3f))
    {
        LastAppliedBreakFlash = BreakFlash;
        ShieldMID->SetScalarParameterValue(TEXT("BreakFlash"), BreakFlash);
    }
    if (!FMath::IsNearlyEqual(FadeAlpha, LastAppliedFadeAlpha, 1e-3f))
    {
        LastAppliedFadeAlpha = FadeAlpha;
        ShieldMID->SetScalarParameterValue(TEXT("FadeAlpha"), FadeAlpha);
    }
    if (!FMath::IsNearlyEqual(DesiredEmissive, LastAppliedEmissiveScale, 1e-3f))
    {
        LastAppliedEmissiveScale = DesiredEmissive;
        ShieldMID->SetScalarParameterValue(TEXT("EmissiveScale"), DesiredEmissive);
    }
}
