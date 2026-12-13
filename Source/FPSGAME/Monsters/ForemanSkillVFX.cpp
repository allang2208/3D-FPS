#include "ForemanSkillVFX.h"
#include "Components/CapsuleComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/Character.h"
#include "GameFramework/PlayerController.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"

namespace ForemanVFXPaths
{
    constexpr const TCHAR* PlaneMesh = TEXT("/Engine/BasicShapes/Plane.Plane");
    constexpr const TCHAR* RallyWaveMat = TEXT("/Game/Monsters/ForemanZombie/VFX/M_ForemanRallyWave.M_ForemanRallyWave");
    constexpr const TCHAR* InspireFootMat = TEXT("/Game/Monsters/ForemanZombie/VFX/M_ForemanInspireFootRing.M_ForemanInspireFootRing");
    constexpr const TCHAR* SummonFissureMat = TEXT("/Game/Monsters/ForemanZombie/VFX/M_ForemanSummonFissure.M_ForemanSummonFissure");
    constexpr const TCHAR* SummonSmokeMat = TEXT("/Game/Monsters/ForemanZombie/VFX/M_ForemanSummonBlackSmoke.M_ForemanSummonBlackSmoke");

    static FQuat GroundAlignedQuat(const FVector& Normal)
    {
        const FVector Up = Normal.GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);
        return FQuat::FindBetweenNormals(FVector::UpVector, Up);
    }
}

// ============================================================================
// 1. AForemanRallyWaveVFX — Horizontal Expanding Red-White Shockwave Ring
// ============================================================================
AForemanRallyWaveVFX::AForemanRallyWaveVFX()
{
    PrimaryActorTick.bCanEverTick = true;
    bReplicates = false;
    SetActorEnableCollision(false);

    Root = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
    SetRootComponent(Root);

    WavePlane = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("WavePlane"));
    WavePlane->SetupAttachment(Root);
    WavePlane->SetMobility(EComponentMobility::Movable);
    WavePlane->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    WavePlane->SetGenerateOverlapEvents(false);
    WavePlane->SetCastShadow(false);
    WavePlane->bReceivesDecals = false;
    WavePlane->SetCanEverAffectNavigation(false);
    WavePlane->bAffectDistanceFieldLighting = false;
    WavePlane->bVisibleInRayTracing = false;
    WavePlane->SetCullDistance(6000.f);
    WavePlane->SetTranslucentSortPriority(3);
    if (UStaticMesh* Plane = LoadObject<UStaticMesh>(nullptr, ForemanVFXPaths::PlaneMesh))
        WavePlane->SetStaticMesh(Plane);
}

void AForemanRallyWaveVFX::InitializeWave(const FVector& GroundLocation, const FVector& GroundNormal, float MaxRadiusCM, float DurationSeconds)
{
    if (GetNetMode() == NM_DedicatedServer)
    {
        Destroy();
        return;
    }
    Duration = FMath::Max(0.25f, DurationSeconds);
    StartRadius = 75.f;
    EndRadius = FMath::Max(200.f, MaxRadiusCM);
    Elapsed = 0.f;
    bPreviewLocked = false;

    const FVector Up = GroundNormal.GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);
    SetActorLocationAndRotation(GroundLocation + Up * 5.5f, ForemanVFXPaths::GroundAlignedQuat(Up));

    if (UMaterialInterface* Base = LoadObject<UMaterialInterface>(nullptr, ForemanVFXPaths::RallyWaveMat))
    {
        WaveMID = UMaterialInstanceDynamic::Create(Base, this);
        WavePlane->SetMaterial(0, WaveMID);
        WaveMID->SetScalarParameterValue(TEXT("Progress"), 0.f);
        WaveMID->SetScalarParameterValue(TEXT("WaveTime"), 0.f);
        WaveMID->SetScalarParameterValue(TEXT("OpacityScale"), 0.64f);
    }
    // Engine BasicShapes/Plane is 100x100 cm (radius = 50 cm) -> Scale = Radius / 50
    const float InitScale = StartRadius / 50.f;
    WavePlane->SetRelativeScale3D(FVector(InitScale, InitScale, 1.f));
    SetLifeSpan(Duration + 0.15f);
}

void AForemanRallyWaveVFX::SetPreviewProgress(float Progress01, float MaxRadiusCM)
{
    bPreviewLocked = true;
    SetLifeSpan(0.f);
    SetActorTickEnabled(false);
    EndRadius = FMath::Max(200.f, MaxRadiusCM);
    const float P = FMath::Clamp(Progress01, 0.f, 1.f);
    const float Eased = 1.f - FMath::Pow(1.f - P, 2.2f);
    const float CurR = FMath::Lerp(StartRadius, EndRadius, Eased);
    if (!WaveMID)
    {
        if (UMaterialInterface* Base = LoadObject<UMaterialInterface>(nullptr, ForemanVFXPaths::RallyWaveMat))
        {
            WaveMID = UMaterialInstanceDynamic::Create(Base, this);
            WavePlane->SetMaterial(0, WaveMID);
        }
    }
    if (WaveMID)
    {
        WaveMID->SetScalarParameterValue(TEXT("Progress"), P);
        WaveMID->SetScalarParameterValue(TEXT("WaveTime"), P * Duration);
        WaveMID->SetScalarParameterValue(TEXT("OpacityScale"), 0.64f);
    }
    const float S = CurR / 50.f;
    WavePlane->SetRelativeScale3D(FVector(S, S, 1.f));
    WavePlane->SetVisibility(true);
}

void AForemanRallyWaveVFX::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);
    if (bPreviewLocked) return;
    Elapsed += DeltaSeconds;
    const float P = FMath::Clamp(Elapsed / FMath::Max(0.1f, Duration), 0.f, 1.f);
    // Crisp energetic expansion: fast launch, sweeping outward momentum across battlefield!
    const float Eased = 1.f - FMath::Pow(1.f - P, 2.25f);
    const float CurR = FMath::Lerp(StartRadius, EndRadius, Eased);
    const float S = CurR / 50.f;
    WavePlane->SetRelativeScale3D(FVector(S, S, 1.f));
    if (WaveMID)
    {
        WaveMID->SetScalarParameterValue(TEXT("Progress"), P);
        WaveMID->SetScalarParameterValue(TEXT("WaveTime"), Elapsed);
    }
    if (Elapsed >= Duration)
        Destroy();
}

// ============================================================================
// 2. UForemanInspireAuraComponent — Continuously Expanding Red-White Foot Rings
// ============================================================================
UForemanInspireAuraComponent::UForemanInspireAuraComponent()
{
    PrimaryComponentTick.bCanEverTick = true;
    PrimaryComponentTick.bStartWithTickEnabled = false;
}

void UForemanInspireAuraComponent::EnsureVisualCreated()
{
    if (FootRingMesh || GetNetMode() == NM_DedicatedServer || !GetOwner()) return;
    USceneComponent* OwnerRoot = GetOwner()->GetRootComponent();
    if (!OwnerRoot) return;

    float CapR = 32.f;
    if (const auto* Ch = Cast<ACharacter>(GetOwner()); Ch && Ch->GetCapsuleComponent())
    {
        CapR = Ch->GetCapsuleComponent()->GetScaledCapsuleRadius();
        CachedFootOffsetZ = -Ch->GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
    }
    RingRadiusCM = FMath::Clamp(CapR * 3.45f, 102.f, 165.f);

    FootRingMesh = NewObject<UStaticMeshComponent>(GetOwner(), NAME_None, RF_Transient);
    GetOwner()->AddInstanceComponent(FootRingMesh);
    FootRingMesh->SetupAttachment(OwnerRoot);
    FootRingMesh->SetAbsolute(true, true, true);
    FootRingMesh->SetMobility(EComponentMobility::Movable);
    FootRingMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    FootRingMesh->SetGenerateOverlapEvents(false);
    FootRingMesh->SetCastShadow(false);
    FootRingMesh->bReceivesDecals = false;
    FootRingMesh->SetCanEverAffectNavigation(false);
    FootRingMesh->bAffectDistanceFieldLighting = false;
    FootRingMesh->bVisibleInRayTracing = false;
    FootRingMesh->SetCullDistance(4500.f);
    FootRingMesh->SetTranslucentSortPriority(2);
    if (UStaticMesh* Plane = LoadObject<UStaticMesh>(nullptr, ForemanVFXPaths::PlaneMesh))
        FootRingMesh->SetStaticMesh(Plane);
    if (UMaterialInterface* Base = LoadObject<UMaterialInterface>(nullptr, ForemanVFXPaths::InspireFootMat))
    {
        FootRingMID = UMaterialInstanceDynamic::Create(Base, this);
        FootRingMesh->SetMaterial(0, FootRingMID);
        FootRingMID->SetScalarParameterValue(TEXT("WaveTime"), 0.f);
        FootRingMID->SetScalarParameterValue(TEXT("Fade"), 0.f);
        FootRingMID->SetScalarParameterValue(TEXT("OpacityScale"), 0.68f);
    }
    const float S = RingRadiusCM / 50.f;
    FootRingMesh->SetWorldScale3D(FVector(S, S, 1.f));
    FootRingMesh->RegisterComponent();
    UpdateGroundTransform(0.f, true);
}

void UForemanInspireAuraComponent::SetInspired(bool bInInspired)
{
    if (GetNetMode() == NM_DedicatedServer) return;
    bPreviewMode = false;
    if (bInInspired && !bInspired)
    {
        EnsureVisualCreated();
        if (FootRingMesh) FootRingMesh->SetVisibility(true);
    }
    bInspired = bInInspired;
    SetComponentTickEnabled(bInspired || FadeAlpha > 0.002f);
}

void UForemanInspireAuraComponent::PreviewInspireAt(float InWaveTime, float InFade)
{
    if (GetNetMode() == NM_DedicatedServer) return;
    bPreviewMode = true;
    bInspired = true;
    EnsureVisualCreated();
    UpdateGroundTransform(0.f, true);
    FadeAlpha = FMath::Clamp(InFade, 0.f, 1.f);
    WaveClock = InWaveTime;
    if (FootRingMesh)
    {
        FootRingMesh->SetVisibility(FadeAlpha > 0.002f);
        const float S = RingRadiusCM / 50.f;
        FootRingMesh->SetWorldScale3D(FVector(S, S, 1.f));
    }
    if (FootRingMID)
    {
        FootRingMID->SetScalarParameterValue(TEXT("WaveTime"), WaveClock);
        FootRingMID->SetScalarParameterValue(TEXT("Fade"), FadeAlpha);
        FootRingMID->SetScalarParameterValue(TEXT("OpacityScale"), 0.68f);
    }
    SetComponentTickEnabled(false);
}

void UForemanInspireAuraComponent::UpdateGroundTransform(float DeltaTime, bool bForceTrace)
{
    if (!FootRingMesh || !GetOwner()) return;
    const FVector OwnerLoc = GetOwner()->GetActorLocation();
    TraceCooldown -= DeltaTime;
    if (bForceTrace || TraceCooldown <= 0.f)
    {
        TraceCooldown = 0.14f;
        FVector GroundPos = OwnerLoc + FVector(0.f, 0.f, CachedFootOffsetZ);
        FVector GroundNorm = FVector::UpVector;
        if (UWorld* World = GetWorld())
        {
            FHitResult Hit;
            FCollisionQueryParams Params(SCENE_QUERY_STAT(ForemanInspireGround), false, GetOwner());
            const FVector TraceStart = OwnerLoc + FVector(0.f, 0.f, 35.f);
            const FVector TraceEnd = OwnerLoc + FVector(0.f, 0.f, CachedFootOffsetZ - 160.f);
            bool bHitGround = World->LineTraceSingleByChannel(Hit, TraceStart, TraceEnd, ECC_WorldStatic, Params);
            if (!bHitGround)
            {
                bHitGround = World->LineTraceSingleByChannel(Hit, TraceStart, TraceEnd, ECC_Visibility, Params)
                    && (!Hit.GetActor() || !Hit.GetActor()->IsA<APawn>());
            }
            if (bHitGround)
            {
                GroundPos = Hit.ImpactPoint;
                if (Hit.ImpactNormal.Z > 0.55f)
                    GroundNorm = Hit.ImpactNormal;
            }
        }
        CachedFootOffsetZ = float(GroundPos.Z - OwnerLoc.Z);
        CachedGroundQuat = ForemanVFXPaths::GroundAlignedQuat(GroundNorm);
    }
    const FVector TargetLoc = OwnerLoc + FVector(0.f, 0.f, CachedFootOffsetZ + 4.2f);
    FootRingMesh->SetWorldLocationAndRotation(TargetLoc, CachedGroundQuat);
}

void UForemanInspireAuraComponent::TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction)
{
    Super::TickComponent(DeltaTime, TickType, ThisTickFunction);
    if (bPreviewMode || GetNetMode() == NM_DedicatedServer) return;

    const float Target = bInspired ? 1.f : 0.f;
    const float Speed = bInspired ? 4.5f : 2.2f;
    FadeAlpha = FMath::FInterpConstantTo(FadeAlpha, Target, DeltaTime, Speed);
    WaveClock += DeltaTime;

    if (FootRingMesh)
    {
        const bool bShow = FadeAlpha > 0.002f;
        FootRingMesh->SetVisibility(bShow);
        if (bShow)
        {
            if (FootRingMesh->WasRecentlyRendered(0.5f))
                UpdateGroundTransform(DeltaTime, false);
            if (FootRingMID)
            {
                FootRingMID->SetScalarParameterValue(TEXT("WaveTime"), WaveClock);
                FootRingMID->SetScalarParameterValue(TEXT("Fade"), FadeAlpha);
            }
        }
        else if (!bInspired)
        {
            SetComponentTickEnabled(false);
        }
    }
}

void UForemanInspireAuraComponent::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
    if (FootRingMesh)
    {
        FootRingMesh->DestroyComponent();
        FootRingMesh = nullptr;
    }
    Super::EndPlay(EndPlayReason);
}

// ============================================================================
// 3. AForemanSummonSmokeVFX — Underground Emergence Fissure + Black Coal Smoke
// ============================================================================
AForemanSummonSmokeVFX::AForemanSummonSmokeVFX()
{
    PrimaryActorTick.bCanEverTick = true;
    PrimaryActorTick.TickInterval = 1.f / 30.f; // 30 Hz billow update: silky smooth smoke at half CPU/PCIe cost across 5 pits!
    bReplicates = false;
    SetActorEnableCollision(false);

    Root = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
    SetRootComponent(Root);

    UStaticMesh* Plane = LoadObject<UStaticMesh>(nullptr, ForemanVFXPaths::PlaneMesh);

    FissurePlane = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("FissurePlane"));
    FissurePlane->SetupAttachment(Root);
    FissurePlane->SetMobility(EComponentMobility::Movable);
    FissurePlane->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    FissurePlane->SetGenerateOverlapEvents(false);
    FissurePlane->SetCastShadow(false);
    FissurePlane->bReceivesDecals = false;
    FissurePlane->SetCanEverAffectNavigation(false);
    FissurePlane->bAffectDistanceFieldLighting = false;
    FissurePlane->bVisibleInRayTracing = false;
    FissurePlane->SetCullDistance(4800.f);
    FissurePlane->SetTranslucentSortPriority(1);
    if (Plane) FissurePlane->SetStaticMesh(Plane);

    SmokeClouds = CreateDefaultSubobject<UInstancedStaticMeshComponent>(TEXT("SmokeClouds"));
    SmokeClouds->SetupAttachment(Root);
    SmokeClouds->SetMobility(EComponentMobility::Movable);
    SmokeClouds->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    SmokeClouds->SetGenerateOverlapEvents(false);
    SmokeClouds->SetCastShadow(false);
    SmokeClouds->bReceivesDecals = false;
    SmokeClouds->SetCanEverAffectNavigation(false);
    SmokeClouds->bAffectDistanceFieldLighting = false;
    SmokeClouds->bVisibleInRayTracing = false;
    SmokeClouds->SetCullDistance(4800.f);
    SmokeClouds->SetTranslucentSortPriority(4);
    SmokeClouds->SetNumCustomDataFloats(3);
    if (Plane) SmokeClouds->SetStaticMesh(Plane);
}

void AForemanSummonSmokeVFX::BuildPuffSeeds(uint32 SeedVal)
{
    constexpr int32 RisingCount = 36;
    constexpr int32 SkirtCount = 16;
    constexpr int32 Total = RisingCount + SkirtCount;
    Puffs.Reset(Total);
    PuffTransforms.Init(FTransform(FQuat::Identity, FVector::ZeroVector, FVector::ZeroVector), Total);

    FRandomStream Rng(int32(SeedVal ? SeedVal : 1337u));
    // 36 dense rising subterranean coal-smoke billows swirling up around the climbing zombie
    for (int32 I = 0; I < RisingCount; ++I)
    {
        FSmokePuff& P = Puffs.AddDefaulted_GetRef();
        const float Frac = float(I) / float(RisingCount);
        P.Delay = Frac * (ActiveDuration * 0.88f) + Rng.FRandRange(-0.08f, 0.08f);
        P.Delay = FMath::Max(0.f, P.Delay);
        P.Lifetime = Rng.FRandRange(1.55f, 2.35f);
        P.Angle = I * 2.399963f + Rng.FRandRange(-0.25f, 0.25f);
        P.StartRadius = Rng.FRandRange(10.f, BasePitRadius * 0.56f);
        P.SpreadRadius = Rng.FRandRange(34.f, BasePitRadius * 0.92f);
        P.RiseHeight = Rng.FRandRange(115.f, 205.f);
        P.SizeStart = Rng.FRandRange(44.f, 66.f);
        P.SizeEnd = Rng.FRandRange(118.f, 168.f);
        P.PeakAlpha = Rng.FRandRange(0.56f, 0.78f);
        P.SwirlRate = Rng.FRandRange(0.45f, 1.05f) * ((I & 1) ? 1.f : -1.f);
        P.Seed = Rng.FRand();
        P.bGroundSkirt = false;
    }
    // 16 low ground-hugging coal-mist skirt puffs hugging the pit rim around hands & knees
    for (int32 I = 0; I < SkirtCount; ++I)
    {
        FSmokePuff& P = Puffs.AddDefaulted_GetRef();
        const float Frac = float(I) / float(SkirtCount);
        P.Delay = Frac * (ActiveDuration * 0.72f);
        P.Lifetime = Rng.FRandRange(1.85f, 2.55f);
        P.Angle = Frac * 2.f * PI + Rng.FRandRange(-0.18f, 0.18f);
        P.StartRadius = Rng.FRandRange(18.f, BasePitRadius * 0.52f);
        P.SpreadRadius = Rng.FRandRange(68.f, BasePitRadius * 1.28f);
        P.RiseHeight = Rng.FRandRange(22.f, 52.f);
        P.SizeStart = Rng.FRandRange(54.f, 76.f);
        P.SizeEnd = Rng.FRandRange(132.f, 185.f);
        P.PeakAlpha = Rng.FRandRange(0.62f, 0.82f);
        P.SwirlRate = Rng.FRandRange(0.25f, 0.55f) * ((I & 1) ? 1.f : -1.f);
        P.Seed = Rng.FRand();
        P.bGroundSkirt = true;
    }

    SmokeClouds->ClearInstances();
    SmokeClouds->PreAllocateInstancesMemory(Total);
    SmokeClouds->AddInstances(PuffTransforms, false, false, false);
}

void AForemanSummonSmokeVFX::InitializeEruption(const FVector& GroundLocation, const FVector& GroundNormal, float EmergeDurationSeconds, float PitRadiusCM)
{
    if (GetNetMode() == NM_DedicatedServer)
    {
        Destroy();
        return;
    }
    ActiveDuration = FMath::Max(1.2f, EmergeDurationSeconds);
    TotalLifetime = ActiveDuration + 2.35f;
    BasePitRadius = FMath::Clamp(PitRadiusCM, 55.f, 160.f);
    Age = 0.f;
    bPreviewLocked = false;

    const FVector Up = GroundNormal.GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);
    SetActorLocationAndRotation(GroundLocation + Up * 3.5f, ForemanVFXPaths::GroundAlignedQuat(Up));

    if (UMaterialInterface* FisMat = LoadObject<UMaterialInterface>(nullptr, ForemanVFXPaths::SummonFissureMat))
    {
        FissureMID = UMaterialInstanceDynamic::Create(FisMat, this);
        FissurePlane->SetMaterial(0, FissureMID);
    }
    if (UMaterialInterface* SmkMat = LoadObject<UMaterialInterface>(nullptr, ForemanVFXPaths::SummonSmokeMat))
    {
        SmokeClouds->SetMaterial(0, SmkMat);
    }

    const uint32 SeedVal = uint32(GetUniqueID()) ^ uint32(FMath::RoundToInt(GroundLocation.X * 13.f + GroundLocation.Y * 29.f));
    BuildPuffSeeds(SeedVal);
    SetLifeSpan(TotalLifetime + 0.15f);
    EvaluateVisuals(0.02f, ResolveActiveCameraLocation());
}

void AForemanSummonSmokeVFX::SetPreviewAge(float InAgeSeconds, const FVector& CameraWorldLocation)
{
    bPreviewLocked = true;
    SetLifeSpan(0.f);
    SetActorTickEnabled(false);
    if (Puffs.IsEmpty())
        BuildPuffSeeds(407u);
    if (!FissureMID)
    {
        if (UMaterialInterface* FisMat = LoadObject<UMaterialInterface>(nullptr, ForemanVFXPaths::SummonFissureMat))
        {
            FissureMID = UMaterialInstanceDynamic::Create(FisMat, this);
            FissurePlane->SetMaterial(0, FissureMID);
        }
    }
    if (!SmokeClouds->GetMaterial(0))
    {
        if (UMaterialInterface* SmkMat = LoadObject<UMaterialInterface>(nullptr, ForemanVFXPaths::SummonSmokeMat))
            SmokeClouds->SetMaterial(0, SmkMat);
    }
    Age = FMath::Clamp(InAgeSeconds, 0.f, TotalLifetime);
    EvaluateVisuals(Age, CameraWorldLocation);
}

FVector AForemanSummonSmokeVFX::ResolveActiveCameraLocation() const
{
    if (const UWorld* World = GetWorld())
    {
        for (FConstPlayerControllerIterator It = World->GetPlayerControllerIterator(); It; ++It)
        {
            if (const APlayerController* PC = It->Get(); PC && PC->IsLocalController())
            {
                FVector ViewLoc;
                FRotator ViewRot;
                PC->GetPlayerViewPoint(ViewLoc, ViewRot);
                return ViewLoc;
            }
        }
    }
    return GetActorLocation() + FVector(380.f, 0.f, 165.f);
}

void AForemanSummonSmokeVFX::EvaluateVisuals(float CurrentAge, const FVector& CameraWorldLocation)
{
    // 1) Subterranean ground fissure aperture: pops open fast, holds through climb, fades out smoothly after zombie rises
    const float FissureOpen = FMath::SmoothStep(0.f, 0.28f, CurrentAge);
    const float FissureFade = FissureOpen * (1.f - FMath::SmoothStep(ActiveDuration + 0.35f, ActiveDuration + 1.65f, CurrentAge));
    const float CurPitR = BasePitRadius * (0.45f + 0.55f * FissureOpen);
    FissurePlane->SetRelativeScale3D(FVector(CurPitR / 50.f, CurPitR / 50.f, 1.f));
    FissurePlane->SetVisibility(FissureFade > 0.005f);
    if (FissureMID)
    {
        FissureMID->SetScalarParameterValue(TEXT("WaveTime"), CurrentAge);
        FissureMID->SetScalarParameterValue(TEXT("Fade"), FissureFade);
    }

    // 2) Billowing 3D camera-facing black subterranean smoke puffs!
    const FTransform InvActor = GetActorTransform().Inverse();
    const FVector LocalCam = InvActor.TransformPosition(CameraWorldLocation);
    const int32 Count = Puffs.Num();
    for (int32 I = 0; I < Count; ++I)
    {
        const FSmokePuff& P = Puffs[I];
        const float LocalAge = CurrentAge - P.Delay;
        if (LocalAge < 0.f || LocalAge >= P.Lifetime)
        {
            PuffTransforms[I] = FTransform(FQuat::Identity, FVector::ZeroVector, FVector::ZeroVector);
            SmokeClouds->SetCustomDataValue(I, 0, 0.f, false);
            SmokeClouds->SetCustomDataValue(I, 1, 1.f, false);
            SmokeClouds->SetCustomDataValue(I, 2, P.Seed, false);
            continue;
        }
        const float Life = FMath::Clamp(LocalAge / FMath::Max(0.1f, P.Lifetime), 0.f, 1.f);
        const float EasedRise = P.bGroundSkirt ? FMath::Sqrt(Life) : FMath::Pow(Life, 0.78f);
        const float CurAng = P.Angle + P.SwirlRate * LocalAge;
        const float Rad = FMath::Lerp(P.StartRadius, P.SpreadRadius, FMath::Sqrt(Life));
        const float Z = (P.bGroundSkirt ? 10.f : 14.f) + P.RiseHeight * EasedRise;
        const FVector LocalPos(FMath::Cos(CurAng) * Rad, FMath::Sin(CurAng) * Rad, Z);

        // Orient BasicShapes/Plane (+Z normal!) directly toward camera for crisp volumetric billow from every angle
        const FVector ToCam = (LocalCam - LocalPos).GetSafeNormal(UE_SMALL_NUMBER, FVector::ForwardVector);
        FVector Right = FVector::CrossProduct(FVector::UpVector, ToCam);
        if (Right.SizeSquared() < 1e-4f) Right = FVector::RightVector;
        Right.Normalize();
        const FVector UpCam = FVector::CrossProduct(ToCam, Right).GetSafeNormal();
        const FQuat BillQ = FRotationMatrix::MakeFromXZ(Right, ToCam).ToQuat();
        (void)UpCam;

        const float Size = FMath::Lerp(P.SizeStart, P.SizeEnd, FMath::Pow(Life, 0.72f));
        const float Scale = Size / 100.f; // Plane is 100x100 cm
        const float AlphaEnv = FMath::SmoothStep(0.f, 0.16f, Life) * (1.f - FMath::SmoothStep(0.54f, 1.f, Life));

        PuffTransforms[I] = FTransform(BillQ, LocalPos, FVector(Scale, Scale, 1.f));
        SmokeClouds->SetCustomDataValue(I, 0, P.PeakAlpha * AlphaEnv, false);
        SmokeClouds->SetCustomDataValue(I, 1, Life, false);
        SmokeClouds->SetCustomDataValue(I, 2, P.Seed, false);
    }
    SmokeClouds->BatchUpdateInstancesTransforms(0, PuffTransforms, false, true, true);
}

void AForemanSummonSmokeVFX::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);
    if (bPreviewLocked) return;
    Age += DeltaSeconds;
    if (Age >= TotalLifetime)
    {
        Destroy();
        return;
    }
    const FVector CamLoc = ResolveActiveCameraLocation();
    if (FVector::DistSquared(CamLoc, GetActorLocation()) > FMath::Square(5200.f))
        return;
    EvaluateVisuals(Age, CamLoc);
}
