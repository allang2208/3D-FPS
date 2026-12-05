#include "ShieldImpactFXSubsystem.h"
#include "../FPSImpactFXSubsystem.h"
#include "../../WorldGeneration/FluidPresentationSubsystem.h"
#include "Camera/CameraComponent.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/CapsuleComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/AssetManager.h"
#include "Engine/GameInstance.h"
#include "Engine/StaticMesh.h"
#include "Engine/StreamableManager.h"
#include "Engine/World.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/WorldSettings.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "PhysicalMaterials/PhysicalMaterial.h"

namespace ShieldFXAssets
{
    inline constexpr float MaxVisibleDistanceCM = 2800.f;
    inline constexpr float MaxVortexVisibleDistanceCM = 4800.f;
    inline const FSoftObjectPath FanArcMeshPath(TEXT("/Game/Weapons/Shields/WoodenBuckler20261128/FX/SM_ShieldSlam_FanArc.SM_ShieldSlam_FanArc"));
    inline const FSoftObjectPath BashDomeMeshPath(TEXT("/Game/Weapons/Shields/WoodenBuckler20261128/FX/SM_ShieldBash_Dome.SM_ShieldBash_Dome"));
    inline const FSoftObjectPath ChargeWakeMeshPath(TEXT("/Game/Weapons/Shields/WoodenBuckler20261128/FX/SM_ShieldCharge_Wake.SM_ShieldCharge_Wake"));
    inline const FSoftObjectPath KineticWaveMatPath(TEXT("/Game/Weapons/Shields/WoodenBuckler20261128/FX/M_ShieldKineticWave.M_ShieldKineticWave"));
    inline const FSoftObjectPath LeapGroundWaveMeshPath(TEXT("/Game/Weapons/SteelWarhammer20261014/LeapStrikeV2/SM_LeapGroundWave.SM_LeapGroundWave"));
    inline const FSoftObjectPath PlanePath(TEXT("/Engine/BasicShapes/Plane.Plane"));
    inline const FSoftObjectPath DustMatPath(TEXT("/Game/Weapons/SteelWarhammer20261014/SlamFXV2/M_WarhammerDust.M_WarhammerDust"));
    inline const FSoftObjectPath DebrisMeshPath(TEXT("/Game/Weapons/SteelWarhammer20261014/SlamFXV2/SM_WarhammerDebris.SM_WarhammerDebris"));
    inline const FSoftObjectPath DebrisMatPath(TEXT("/Game/Weapons/SteelWarhammer20261014/SlamFXV2/M_WarhammerDebris.M_WarhammerDebris"));

    enum class EShieldContactMat : uint8 { Flesh, Armored, Metal, Stone, Wood, Dirt, Glass };

    static EShieldContactMat ClassifySurface(const FHitResult& Hit, bool bWorld)
    {
        const UPrimitiveComponent* Comp = Hit.GetComponent();
        const AActor* Actor = Hit.GetActor();
        auto HasAnyTag = [&](const TCHAR* A, const TCHAR* B) -> bool
        {
            return (Comp && (Comp->ComponentHasTag(A) || Comp->ComponentHasTag(B)))
                || (Actor && (Actor->ActorHasTag(A) || Actor->ActorHasTag(B)));
        };
        if (HasAnyTag(TEXT("Impact.Metal"), TEXT("Metal"))) return EShieldContactMat::Metal;
        if (HasAnyTag(TEXT("Impact.Wood"), TEXT("Wood"))) return EShieldContactMat::Wood;
        if (HasAnyTag(TEXT("Impact.Stone"), TEXT("Stone"))) return EShieldContactMat::Stone;
        if (HasAnyTag(TEXT("Impact.Dirt"), TEXT("Dirt"))) return EShieldContactMat::Dirt;
        if (HasAnyTag(TEXT("Impact.Glass"), TEXT("Glass"))) return EShieldContactMat::Glass;
        if (!bWorld)
        {
            // Distinguish armored/metallic enemies from soft-flesh enemies so sparks only fly on metal/armor.
            if (Actor && (Actor->ActorHasTag(TEXT("Armored")) || Actor->ActorHasTag(TEXT("Boss"))))
                return EShieldContactMat::Armored;
            return EShieldContactMat::Flesh;
        }
        auto MatchName = [](const FString& Name) -> EShieldContactMat
        {
            const FString S = Name.ToLower();
            if (S.Contains(TEXT("metal")) || S.Contains(TEXT("steel")) || S.Contains(TEXT("iron"))) return EShieldContactMat::Metal;
            if (S.Contains(TEXT("wood")) || S.Contains(TEXT("timber")) || S.Contains(TEXT("plank")) || S.Contains(TEXT("bark"))) return EShieldContactMat::Wood;
            if (S.Contains(TEXT("glass"))) return EShieldContactMat::Glass;
            if (S.Contains(TEXT("dirt")) || S.Contains(TEXT("soil")) || S.Contains(TEXT("grass")) || S.Contains(TEXT("mud")) || S.Contains(TEXT("landscape"))) return EShieldContactMat::Dirt;
            return EShieldContactMat::Stone;
        };
        if (Hit.PhysMaterial.IsValid()) return MatchName(Hit.PhysMaterial->GetName());
        if (Comp)
        {
            if (Comp->GetNumMaterials() > 0 && Comp->GetMaterial(0))
                return MatchName(Comp->GetMaterial(0)->GetName());
            return MatchName(Comp->GetName());
        }
        return EShieldContactMat::Stone;
    }
    bool IsFXDedicatedSuppressed(const UWorld* World)
    {
        if (!World || World->GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer()) return true;
        if (const UGameInstance* GI = World->GetGameInstance(); GI && GI->IsDedicatedServerInstance()) return true;
        return false;
    }
}

bool UShieldImpactFXSubsystem::DoesSupportWorldType(EWorldType::Type Type) const
{
    return Type == EWorldType::Game || Type == EWorldType::PIE;
}

void UShieldImpactFXSubsystem::OnWorldBeginPlay(UWorld& World)
{
    Super::OnWorldBeginPlay(World);
    if (ShieldFXAssets::IsFXDedicatedSuppressed(&World)) return;
    AssetLoad = UAssetManager::GetStreamableManager().RequestAsyncLoad(TArray<FSoftObjectPath>{
        ShieldFXAssets::FanArcMeshPath,
        ShieldFXAssets::BashDomeMeshPath,
        ShieldFXAssets::ChargeWakeMeshPath,
        ShieldFXAssets::KineticWaveMatPath,
        ShieldFXAssets::LeapGroundWaveMeshPath,
        ShieldFXAssets::PlanePath,
        ShieldFXAssets::DustMatPath,
        ShieldFXAssets::DebrisMeshPath,
        ShieldFXAssets::DebrisMatPath,
    });
}

bool UShieldImpactFXSubsystem::EnsurePoolsReady()
{
    if (bPoolsReady) return true;
    UWorld* World = GetWorld();
    if (ShieldFXAssets::IsFXDedicatedSuppressed(World)) return false;

    auto ResolveOrLoad = [](const FSoftObjectPath& Path) -> UObject*
    {
        if (UObject* Obj = Path.ResolveObject()) return Obj;
        if (IsRunningCommandlet() || GIsAutomationTesting) return Path.TryLoad();
        return nullptr;
    };

    auto* FanMesh = Cast<UStaticMesh>(ResolveOrLoad(ShieldFXAssets::FanArcMeshPath));
    auto* DomeMesh = Cast<UStaticMesh>(ResolveOrLoad(ShieldFXAssets::BashDomeMeshPath));
    auto* WakeMesh = Cast<UStaticMesh>(ResolveOrLoad(ShieldFXAssets::ChargeWakeMeshPath));
    auto* WaveMat = Cast<UMaterialInterface>(ResolveOrLoad(ShieldFXAssets::KineticWaveMatPath));
    auto* Plane = Cast<UStaticMesh>(ResolveOrLoad(ShieldFXAssets::PlanePath));
    auto* DustMat = Cast<UMaterialInterface>(ResolveOrLoad(ShieldFXAssets::DustMatPath));
    auto* DebrisMesh = Cast<UStaticMesh>(ResolveOrLoad(ShieldFXAssets::DebrisMeshPath));
    auto* DebrisMat = Cast<UMaterialInterface>(ResolveOrLoad(ShieldFXAssets::DebrisMatPath));
    if (!FanMesh || !DomeMesh || !WaveMat || !Plane || !DustMat) return false;

    UObject* Outer = World->GetWorldSettings() ? static_cast<UObject*>(World->GetWorldSettings()) : static_cast<UObject*>(this);
    auto MakeMeshPool = [&](int32 Count, UStaticMesh* Mesh, TArray<TObjectPtr<UStaticMeshComponent>>& OutMeshes,
        TArray<TObjectPtr<UMaterialInstanceDynamic>>& OutMats, bool bDome, bool bWake)
    {
        OutMeshes.Reserve(Count);
        OutMats.Reserve(Count);
        for (int32 I = 0; I < Count; ++I)
        {
            auto* Comp = NewObject<UStaticMeshComponent>(Outer);
            Comp->SetMobility(EComponentMobility::Movable);
            Comp->SetStaticMesh(Mesh);
            Comp->SetMaterial(0, WaveMat);
            Comp->SetCollisionEnabled(ECollisionEnabled::NoCollision);
            Comp->SetGenerateOverlapEvents(false);
            Comp->SetCanEverAffectNavigation(false);
            Comp->SetCastShadow(false);
            Comp->bReceivesDecals = false;
            Comp->bAffectDistanceFieldLighting = false;
            Comp->SetVisibility(false);
            Comp->RegisterComponentWithWorld(World);
            auto* MID = Comp->CreateDynamicMaterialInstance(0, WaveMat);
            if (MID)
            {
                MID->SetScalarParameterValue(TEXT("ModeDome"), bDome ? 1.f : 0.f);
                MID->SetScalarParameterValue(TEXT("ModeWake"), bWake ? 1.f : 0.f);
                MID->SetScalarParameterValue(TEXT("Fade"), 0.f);
            }
            Comp->PrecachePSOs();
            OutMeshes.Add(Comp);
            OutMats.Add(MID);
        }
    };

    MakeMeshPool(FanArcCapacity, FanMesh, FanArcMeshes, FanArcMaterials, false, false);
    MakeMeshPool(DomeCapacity, DomeMesh, DomeMeshes, DomeMaterials, true, false);
    if (WakeMesh) MakeMeshPool(ChargeWakeCapacity, WakeMesh, ChargeWakeMeshes, ChargeWakeMaterials, false, true);

    if (auto* LeapWaveMesh = Cast<UStaticMesh>(ResolveOrLoad(ShieldFXAssets::LeapGroundWaveMeshPath)))
    {
        VortexWaveMeshes.Reserve(VortexWaveCapacity);
        VortexWaveMaterials.Reserve(VortexWaveCapacity);
        for (int32 I = 0; I < VortexWaveCapacity; ++I)
        {
            auto* Comp = NewObject<UStaticMeshComponent>(Outer);
            Comp->SetMobility(EComponentMobility::Movable);
            Comp->SetStaticMesh(LeapWaveMesh);
            if (UMaterialInterface* BaseWaveMat = LeapWaveMesh->GetMaterial(0))
                Comp->SetMaterial(0, BaseWaveMat);
            Comp->SetCollisionEnabled(ECollisionEnabled::NoCollision);
            Comp->SetGenerateOverlapEvents(false);
            Comp->SetCanEverAffectNavigation(false);
            Comp->SetCastShadow(false);
            Comp->bReceivesDecals = false;
            Comp->bAffectDistanceFieldLighting = false;
            Comp->SetVisibility(false);
            Comp->RegisterComponentWithWorld(World);
            auto* MID = Comp->CreateDynamicMaterialInstance(0);
            if (MID) MID->SetScalarParameterValue(TEXT("Opacity"), 0.f);
            Comp->PrecachePSOs();
            VortexWaveMeshes.Add(Comp);
            VortexWaveMaterials.Add(MID);
        }
    }

    if (!VortexFlashLight)
    {
        VortexFlashLight = NewObject<UPointLightComponent>(Outer);
        VortexFlashLight->SetMobility(EComponentMobility::Movable);
        VortexFlashLight->SetCastShadows(false);
        VortexFlashLight->bAffectTranslucentLighting = false;
        VortexFlashLight->SetLightColor(FLinearColor(1.f, 0.86f, 0.54f));
        VortexFlashLight->SetAttenuationRadius(650.f);
        VortexFlashLight->SetIntensity(0.f);
        VortexFlashLight->SetVisibility(false);
        VortexFlashLight->RegisterComponentWithWorld(World);
    }

    auto MakeISM = [&](UStaticMesh* Mesh, UMaterialInterface* Mat, int32 Capacity, int32 CustomFloats,
        TArray<FTransform>& OutTransforms) -> UInstancedStaticMeshComponent*
    {
        if (!Mesh || !Mat) return nullptr;
        auto* ISM = NewObject<UInstancedStaticMeshComponent>(Outer);
        ISM->SetMobility(EComponentMobility::Movable);
        ISM->SetStaticMesh(Mesh);
        ISM->SetMaterial(0, Mat);
        ISM->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        ISM->SetGenerateOverlapEvents(false);
        ISM->SetCanEverAffectNavigation(false);
        ISM->SetCastShadow(false);
        ISM->bReceivesDecals = false;
        ISM->bAffectDistanceFieldLighting = false;
        ISM->SetNumCustomDataFloats(CustomFloats);
        ISM->PreAllocateInstancesMemory(Capacity);
        OutTransforms.Init(FTransform(FQuat::Identity, FVector::ZeroVector, FVector::ZeroVector), Capacity);
        ISM->AddInstances(OutTransforms, false, false, false);
        ISM->SetVisibility(false);
        ISM->RegisterComponentWithWorld(World);
        ISM->PrecachePSOs();
        return ISM;
    };

    DustISM = MakeISM(Plane, DustMat, DustCapacity, 3, DustTransforms);
    DebrisISM = MakeISM(DebrisMesh, DebrisMat, DebrisCapacity, 0, DebrisTransforms);
    bPoolsReady = (DustISM != nullptr && FanArcMeshes.Num() == FanArcCapacity && DomeMeshes.Num() == DomeCapacity);
    return bPoolsReady;
}

bool UShieldImpactFXSubsystem::PrepareBackground()
{
    if (!EnsurePoolsReady()) return false;
    for (const auto& Comp : FanArcMeshes) if (Comp && Comp->IsPSOPrecaching()) return false;
    for (const auto& Comp : DomeMeshes) if (Comp && Comp->IsPSOPrecaching()) return false;
    for (const auto& Comp : ChargeWakeMeshes) if (Comp && Comp->IsPSOPrecaching()) return false;
    for (const auto& Comp : VortexWaveMeshes) if (Comp && Comp->IsPSOPrecaching()) return false;
    if (DustISM && DustISM->IsPSOPrecaching()) return false;
    if (DebrisISM && DebrisISM->IsPSOPrecaching()) return false;
    return true;
}

void UShieldImpactFXSubsystem::SpawnDustPuff(const FVector& Pos, const FVector& Vel, float Delay, float Life,
    float StartSize, float EndSize, float VerticalAspect, float Opacity)
{
    if (!DustISM) return;
    const int32 Slot = DustCursor;
    DustCursor = (DustCursor + 1) % DustCapacity;
    FDustParticle& P = DustParticles[Slot];
    P.bActive = true;
    P.Age = 0.f;
    P.Delay = FMath::Max(0.f, Delay);
    P.Life = FMath::Max(0.08f, Life);
    P.StartSize = StartSize;
    P.EndSize = EndSize;
    P.VerticalAspect = VerticalAspect;
    P.Opacity = Opacity;
    P.Seed = Random.FRand();
    P.Drag = 4.2f;
    P.Position = Pos;
    P.Velocity = Vel;
    DustISM->SetVisibility(true);
}

void UShieldImpactFXSubsystem::SpawnDebrisChunk(const FVector& Pos, const FVector& Vel, float FloorZ, float Size, float Life)
{
    if (!DebrisISM) return;
    const int32 Slot = DebrisCursor;
    DebrisCursor = (DebrisCursor + 1) % DebrisCapacity;
    FDebrisParticle& D = DebrisParticles[Slot];
    D.bActive = true;
    D.Age = 0.f;
    D.Life = FMath::Max(0.15f, Life);
    D.FloorZ = FloorZ;
    D.Size = Size;
    D.SpinSpeed = Random.FRandRange(6.f, 14.f);
    D.Position = Pos;
    D.Velocity = Vel;
    D.SpinAxis = Random.VRand().GetSafeNormal();
    D.BaseRotation = Random.VRand().Rotation().Quaternion();
    DebrisISM->SetVisibility(true);
}

int32 UShieldImpactFXSubsystem::EmitShieldSlamSweep(const FVector& Origin, const FVector& Forward, float RangeCM,
    float HalfAngleDeg, UCameraComponent* ViewCamera, bool bLocalFirstPerson)
{
    UWorld* World = GetWorld();
    if (!World || World->GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer()) return INDEX_NONE;
    if (!EnsurePoolsReady()) return INDEX_NONE;

    FVector CamLoc = FVector::ZeroVector;
    if (IsValid(ViewCamera))
    {
        LastCamera = ViewCamera;
        CamLoc = ViewCamera->GetComponentLocation();
    }
    else if (auto* CamMgr = UGameplayStatics::GetPlayerCameraManager(this, 0))
    {
        CamLoc = CamMgr->GetCameraLocation();
    }
    if (!CamLoc.IsZero() && FVector::DistSquared(CamLoc, Origin) > FMath::Square(ShieldFXAssets::MaxVisibleDistanceCM))
        return INDEX_NONE;

    const FVector Fwd2D = Forward.GetSafeNormal2D(SMALL_NUMBER, FVector::ForwardVector);
    const int32 Slot = FanArcCursor;
    FanArcCursor = (FanArcCursor + 1) % FanArcCapacity;

    FFanArcSlot& Arc = FanArcs[Slot];
    Arc.bActive = true;
    Arc.Age = 0.f;
    Arc.Duration = 0.29f;
    Arc.RangeCM = FMath::Clamp(RangeCM, 180.f, 460.f);
    Arc.HalfAngleDeg = FMath::Clamp(HalfAngleDeg, 35.f, 75.f);
    Arc.BaseRefraction = bLocalFirstPerson ? 0.068f : 0.060f;
    Arc.BaseEdge = bLocalFirstPerson ? 0.56f : 0.48f;
    Arc.ImpactBoost = 0.f;
    Arc.Seed = Random.FRand();
    Arc.bLocalFirstPerson = bLocalFirstPerson;
    Arc.Origin = Origin + FVector(0.f, 0.f, bLocalFirstPerson ? 6.f : 4.f);
    Arc.Forward = Fwd2D;

    if (UStaticMeshComponent* Comp = FanArcMeshes[Slot])
    {
        Comp->SetWorldLocationAndRotation(Arc.Origin, Fwd2D.Rotation());
        Comp->SetWorldScale3D(FVector(0.32f, 0.32f, 0.72f));
        Comp->SetVisibility(true);
    }
    if (UMaterialInstanceDynamic* MID = FanArcMaterials[Slot])
    {
        MID->SetScalarParameterValue(TEXT("ModeDome"), 0.f);
        MID->SetScalarParameterValue(TEXT("Seed"), Arc.Seed);
        MID->SetScalarParameterValue(TEXT("SweepHead"), 0.05f);
        MID->SetScalarParameterValue(TEXT("AgeNorm"), 0.f);
        MID->SetScalarParameterValue(TEXT("Fade"), 0.f);
        MID->SetScalarParameterValue(TEXT("RefractionStrength"), Arc.BaseRefraction);
        MID->SetScalarParameterValue(TEXT("EdgeStrength"), Arc.BaseEdge);
    }

    // Ground-skimming fan wake dust (at most ONE single floor trace per cast!).
    auto* Budget = World->GetSubsystem<UFluidPresentationSubsystem>();
    const int32 WantedDust = Budget ? Budget->AllocateDetail(Origin, 7, true) : 7;
    if (WantedDust >= 2)
    {
        FHitResult Ground;
        FCollisionQueryParams FloorQuery(SCENE_QUERY_STAT(ShieldSlamFloorDust), false);
        const FVector ProbeStart = Origin + Fwd2D * 85.f + FVector(0.f, 0.f, 20.f);
        const bool bFoundFloor = World->LineTraceSingleByChannel(
            Ground, ProbeStart, ProbeStart - FVector(0.f, 0.f, 240.f), ECC_Visibility, FloorQuery)
            && Ground.bBlockingHit && Ground.ImpactNormal.Z > 0.45f;
        if (bFoundFloor)
        {
            const float FloorZ = static_cast<float>(Ground.ImpactPoint.Z);
            const int32 PuffCount = FMath::Clamp(WantedDust, 4, 8);
            for (int32 I = 0; I < PuffCount; ++I)
            {
                const float Frac = float(I) / FMath::Max(1, PuffCount - 1);
                // Sweep staggered right (+HalfAngle) -> center -> outer-left (-HalfAngle) matching the 74 ms buckler whip!
                const float AngleDeg = FMath::Lerp(HalfAngleDeg * 0.88f, -HalfAngleDeg * 0.88f, Frac)
                    + Random.FRandRange(-4.f, 4.f);
                const FVector Ray = Fwd2D.RotateAngleAxis(AngleDeg, FVector::UpVector);
                const float StartDist = Random.FRandRange(64.f, 108.f);
                const FVector SpawnPos(
                    Origin.X + Ray.X * StartDist,
                    Origin.Y + Ray.Y * StartDist,
                    FloorZ + Random.FRandRange(12.f, 22.f));
                const float PushSpeed = FMath::Clamp(RangeCM * Random.FRandRange(1.45f, 2.05f), 360.f, 760.f);
                const FVector Vel = Ray * PushSpeed + FVector(0.f, 0.f, Random.FRandRange(18.f, 46.f));
                const float Delay = 0.015f + Frac * 0.045f;
                SpawnDustPuff(
                    SpawnPos, Vel, Delay,
                    Random.FRandRange(0.46f, 0.72f),
                    Random.FRandRange(34.f, 48.f),
                    Random.FRandRange(78.f, 114.f),
                    0.58f,
                    bLocalFirstPerson ? 0.38f : 0.34f);
            }
        }
    }

    RefreshActiveCount();
    return Slot;
}

void UShieldImpactFXSubsystem::NotifyShieldSlamImpact(int32 SlotIndex, int32 HitCount)
{
    if (SlotIndex < 0 || SlotIndex >= FanArcCapacity || HitCount <= 0) return;
    FFanArcSlot& Arc = FanArcs[SlotIndex];
    if (!Arc.bActive) return;
    Arc.ImpactBoost = FMath::Clamp(0.22f + 0.08f * float(HitCount - 1), 0.22f, 0.42f);
}

void UShieldImpactFXSubsystem::EmitShieldBashImpact(const FHitResult& Hit, const FVector& StrikeDir, bool bWorld,
    float Scale, UCameraComponent* ViewCamera)
{
    UWorld* World = GetWorld();
    if (!World || World->GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer()) return;
    if (!EnsurePoolsReady()) return;

    const FVector Point = Hit.ImpactPoint.IsNearlyZero() ? FVector(Hit.Location) : FVector(Hit.ImpactPoint);
    FVector CamLoc = FVector::ZeroVector;
    if (IsValid(ViewCamera))
    {
        LastCamera = ViewCamera;
        CamLoc = ViewCamera->GetComponentLocation();
    }
    else if (auto* CamMgr = UGameplayStatics::GetPlayerCameraManager(this, 0))
    {
        CamLoc = CamMgr->GetCameraLocation();
    }
    if (!CamLoc.IsZero() && FVector::DistSquared(CamLoc, Point) > FMath::Square(ShieldFXAssets::MaxVisibleDistanceCM))
        return;

    const FVector Axis = StrikeDir.GetSafeNormal(SMALL_NUMBER,
        Hit.ImpactNormal.IsNearlyZero() ? FVector::ForwardVector : -FVector(Hit.ImpactNormal).GetSafeNormal());
    const FVector FaceNormal = Hit.ImpactNormal.IsNearlyZero() ? -Axis : FVector(Hit.ImpactNormal).GetSafeNormal();

    // 1. Directional 3D concussive air-compression dome (replaces static flat M_BellowPressureWave sticker).
    const int32 Slot = DomeCursor;
    DomeCursor = (DomeCursor + 1) % DomeCapacity;
    FDomeSlot& Dome = Domes[Slot];
    Dome.bActive = true;
    Dome.Age = 0.f;
    Dome.Duration = bWorld ? 0.14f : 0.17f;
    Dome.MaxRadiusCM = (bWorld ? 52.f : 72.f) * FMath::Clamp(Scale, 0.65f, 1.45f);
    Dome.TravelCM = (bWorld ? 8.f : 24.f) * FMath::Clamp(Scale, 0.7f, 1.35f);
    Dome.Refraction = bWorld ? 0.052f : 0.062f;
    Dome.Edge = bWorld ? 0.46f : 0.54f;
    Dome.Seed = Random.FRand();
    Dome.Origin = Point + FaceNormal * 4.f;
    Dome.Axis = bWorld ? FaceNormal : Axis;

    if (UStaticMeshComponent* Comp = DomeMeshes[Slot])
    {
        Comp->SetWorldLocationAndRotation(Dome.Origin, Dome.Axis.Rotation());
        Comp->SetWorldScale3D(FVector(0.20f));
        Comp->SetVisibility(true);
    }
    if (UMaterialInstanceDynamic* MID = DomeMaterials[Slot])
    {
        MID->SetScalarParameterValue(TEXT("ModeDome"), 1.f);
        MID->SetScalarParameterValue(TEXT("SweepHead"), 2.f);
        MID->SetScalarParameterValue(TEXT("Seed"), Dome.Seed);
        MID->SetScalarParameterValue(TEXT("AgeNorm"), 0.f);
        MID->SetScalarParameterValue(TEXT("Fade"), 1.f);
        MID->SetScalarParameterValue(TEXT("RefractionStrength"), Dome.Refraction);
        MID->SetScalarParameterValue(TEXT("EdgeStrength"), Dome.Edge);
    }

    // 2. Surface-authentic physical contact particles (ZERO welding sparks on unarmored flesh or wood!).
    const ShieldFXAssets::EShieldContactMat Mat = ShieldFXAssets::ClassifySurface(Hit, bWorld);
    FVector Tangent, Bitangent;
    FaceNormal.FindBestAxisVectors(Tangent, Bitangent);

    // Compact muffled kinetic air-dust puff around the buckler strike ring.
    const int32 DustCount = bWorld ? 3 : 2;
    for (int32 I = 0; I < DustCount; ++I)
    {
        const float Angle = I * 2.f * PI / DustCount + Random.FRandRange(-0.4f, 0.4f);
        const FVector Radial = Tangent * FMath::Cos(Angle) + Bitangent * FMath::Sin(Angle);
        const FVector Vel = Radial * Random.FRandRange(95.f, 165.f) + FaceNormal * Random.FRandRange(30.f, 75.f);
        SpawnDustPuff(
            Point + FaceNormal * 3.f + Radial * 5.f,
            Vel, 0.f,
            Random.FRandRange(0.26f, 0.42f),
            Random.FRandRange(18.f, 26.f) * Scale,
            Random.FRandRange(44.f, 64.f) * Scale,
            0.85f,
            bWorld ? 0.36f : 0.30f);
    }

    // Physical stone/wood/dirt micro-chips ONLY on solid world hits.
    if (bWorld && (Mat == ShieldFXAssets::EShieldContactMat::Stone || Mat == ShieldFXAssets::EShieldContactMat::Wood
        || Mat == ShieldFXAssets::EShieldContactMat::Dirt))
    {
        const int32 ChipCount = 5;
        const float FloorZ = static_cast<float>(Point.Z) - 95.f;
        for (int32 I = 0; I < ChipCount; ++I)
        {
            const FVector Dir = Random.VRandCone(FaceNormal, 0.95f);
            const FVector Vel = Dir * Random.FRandRange(140.f, 270.f) + FVector(0.f, 0.f, Random.FRandRange(65.f, 145.f));
            SpawnDebrisChunk(Point + FaceNormal * 2.5f, Vel, FloorZ, Random.FRandRange(1.1f, 2.3f), Random.FRandRange(0.38f, 0.62f));
        }
    }

    // Crisp restrained iron-boss sparks ONLY when iron rim genuinely strikes metal, stone, or armored foes!
    if (Mat == ShieldFXAssets::EShieldContactMat::Metal || Mat == ShieldFXAssets::EShieldContactMat::Armored
        || (bWorld && Mat == ShieldFXAssets::EShieldContactMat::Stone))
    {
        if (auto* LegacyFX = World->GetSubsystem<UFPSImpactFXSubsystem>())
        {
            const int32 SparkCount = Mat == ShieldFXAssets::EShieldContactMat::Metal ? 7
                : (Mat == ShieldFXAssets::EShieldContactMat::Armored ? 5 : 4);
            LegacyFX->SpawnShieldRimSparks(Point, FaceNormal, SparkCount, ViewCamera);
        }
    }

    RefreshActiveCount();
}

void UShieldImpactFXSubsystem::EmitKnockbackWake(AActor* Victim, const FVector& PushDir, float KnockbackCM,
    UCameraComponent* ViewCamera)
{
    if (!IsValid(Victim) || KnockbackCM < 60.f) return;
    UWorld* World = GetWorld();
    if (!World || World->GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer()) return;
    if (!EnsurePoolsReady()) return;

    const FVector Loc = Victim->GetActorLocation();
    float HalfH = 88.f;
    if (const auto* Cap = Victim->FindComponentByClass<UCapsuleComponent>())
        HalfH = Cap->GetScaledCapsuleHalfHeight();
    const float FootZ = static_cast<float>(Loc.Z) - HalfH + 14.f;
    const FVector Dir2D = PushDir.GetSafeNormal2D(SMALL_NUMBER, FVector::ForwardVector);
    if (IsValid(ViewCamera)) LastCamera = ViewCamera;

    // Zero-raycast 2-stage skidding dust wake under the blasted enemy's boots.
    const float SkidDist = FMath::Min(KnockbackCM * 0.34f, 115.f);
    SpawnDustPuff(
        FVector(Loc.X, Loc.Y, FootZ),
        Dir2D * Random.FRandRange(180.f, 280.f) + FVector(0.f, 0.f, Random.FRandRange(22.f, 44.f)),
        0.01f, Random.FRandRange(0.38f, 0.56f),
        24.f, 64.f, 0.58f, 0.36f);
    SpawnDustPuff(
        FVector(Loc.X + Dir2D.X * SkidDist, Loc.Y + Dir2D.Y * SkidDist, FootZ),
        Dir2D * Random.FRandRange(110.f, 195.f) + FVector(0.f, 0.f, Random.FRandRange(16.f, 36.f)),
        0.075f, Random.FRandRange(0.42f, 0.62f),
        28.f, 74.f, 0.56f, 0.32f);

    RefreshActiveCount();
}

void UShieldImpactFXSubsystem::EmitWallSlamImpact(const FVector& Point, const FVector& WallNormal, float Strength)
{
    UWorld* World = GetWorld();
    if (!World || World->GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer()) return;
    if (!EnsurePoolsReady()) return;

    FVector CamLoc = FVector::ZeroVector;
    if (LastCamera.IsValid()) CamLoc = LastCamera->GetComponentLocation();
    else if (auto* CamMgr = UGameplayStatics::GetPlayerCameraManager(this, 0)) CamLoc = CamMgr->GetCameraLocation();
    if (!CamLoc.IsZero() && FVector::DistSquared(CamLoc, Point) > FMath::Square(ShieldFXAssets::MaxVisibleDistanceCM))
        return;

    const float S = FMath::Clamp(Strength, 0.55f, 1.45f);
    const FVector N = WallNormal.GetSafeNormal(SMALL_NUMBER, FVector::ForwardVector);
    FVector Tangent, Bitangent;
    N.FindBestAxisVectors(Tangent, Bitangent);

    // Compact wall-rebound dust ring + physical wall chips (single-draw-call pooled DustISM & DebrisISM).
    const int32 DustCount = 3;
    for (int32 I = 0; I < DustCount; ++I)
    {
        const float Angle = I * 2.f * PI / DustCount + Random.FRandRange(-0.45f, 0.45f);
        const FVector Radial = Tangent * FMath::Cos(Angle) + Bitangent * FMath::Sin(Angle);
        const FVector Vel = Radial * Random.FRandRange(105.f, 175.f) * S + N * Random.FRandRange(40.f, 85.f);
        SpawnDustPuff(
            Point + N * 4.f + Radial * 6.f,
            Vel, 0.f,
            Random.FRandRange(0.30f, 0.48f),
            Random.FRandRange(22.f, 30.f) * S,
            Random.FRandRange(54.f, 78.f) * S,
            0.82f,
            0.34f);
    }

    const int32 ChipCount = 4;
    const float FloorZ = static_cast<float>(Point.Z) - 90.f;
    for (int32 I = 0; I < ChipCount; ++I)
    {
        const FVector Dir = Random.VRandCone(N, 1.0f);
        const FVector Vel = Dir * Random.FRandRange(130.f, 240.f) * S + FVector(0.f, 0.f, Random.FRandRange(55.f, 130.f));
        SpawnDebrisChunk(Point + N * 3.f, Vel, FloorZ, Random.FRandRange(1.0f, 2.0f), Random.FRandRange(0.36f, 0.58f));
    }

    RefreshActiveCount();
}

void UShieldImpactFXSubsystem::EmitShieldChargePrep(const FVector& Origin, const FVector& Forward, float FloorZ,
    UCameraComponent* ViewCamera)
{
    UWorld* World = GetWorld();
    if (!World || World->GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer()) return;
    if (!EnsurePoolsReady()) return;

    FVector CamLoc = FVector::ZeroVector;
    if (IsValid(ViewCamera))
    {
        LastCamera = ViewCamera;
        CamLoc = ViewCamera->GetComponentLocation();
    }
    else if (auto* CamMgr = UGameplayStatics::GetPlayerCameraManager(this, 0))
    {
        CamLoc = CamMgr->GetCameraLocation();
    }
    if (!CamLoc.IsZero() && FVector::DistSquared(CamLoc, Origin) > FMath::Square(ShieldFXAssets::MaxVisibleDistanceCM))
        return;

    const FVector Fwd2D = Forward.GetSafeNormal2D(SMALL_NUMBER, FVector::ForwardVector);
    const FVector Right2D = FVector::CrossProduct(FVector::UpVector, Fwd2D).GetSafeNormal();

    // Grounded 0.00-0.20s guard-brace crouch foot-plant scuff (zero floating air rings).
    for (int32 I = 0; I < 2; ++I)
    {
        const float Side = (I == 0) ? -1.f : 1.f;
        const FVector Pos(
            Origin.X - Fwd2D.X * (16.f + 8.f * float(I)) + Right2D.X * (Side * 18.f),
            Origin.Y - Fwd2D.Y * (16.f + 8.f * float(I)) + Right2D.Y * (Side * 18.f),
            FloorZ + Random.FRandRange(8.f, 13.f));
        const FVector Vel = (-Fwd2D * Random.FRandRange(45.f, 82.f))
            + Right2D * (Side * Random.FRandRange(28.f, 52.f))
            + FVector(0.f, 0.f, Random.FRandRange(10.f, 22.f));
        SpawnDustPuff(Pos, Vel, 0.02f * float(I), Random.FRandRange(0.28f, 0.40f),
            Random.FRandRange(16.f, 22.f), Random.FRandRange(38.f, 52.f), 0.56f, 0.25f);
    }

    RefreshActiveCount();
}

int32 UShieldImpactFXSubsystem::BeginShieldChargeWake(AActor* Charger, const FVector& Forward, float FloorOffsetZ,
    UCameraComponent* ViewCamera, bool bLocalFirstPerson)
{
    UWorld* World = GetWorld();
    if (!World || !IsValid(Charger) || World->GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer())
        return INDEX_NONE;
    if (!EnsurePoolsReady()) return INDEX_NONE;

    const FVector Loc = Charger->GetActorLocation();
    FVector CamLoc = FVector::ZeroVector;
    if (IsValid(ViewCamera))
    {
        LastCamera = ViewCamera;
        CamLoc = ViewCamera->GetComponentLocation();
    }
    else if (auto* CamMgr = UGameplayStatics::GetPlayerCameraManager(this, 0))
    {
        CamLoc = CamMgr->GetCameraLocation();
    }
    if (!CamLoc.IsZero() && FVector::DistSquared(CamLoc, Loc) > FMath::Square(ShieldFXAssets::MaxVisibleDistanceCM))
        return INDEX_NONE;

    const FVector Fwd2D = Forward.GetSafeNormal2D(SMALL_NUMBER, FVector::ForwardVector);
    const FVector Right2D = FVector::CrossProduct(FVector::UpVector, Fwd2D).GetSafeNormal();
    const float SafeFloorOffset = FMath::Clamp(FloorOffsetZ, 40.f, 140.f);
    const float FloorZ = static_cast<float>(Loc.Z) - SafeFloorOffset;

    // 1. Crisp rear-boot launch traction kick-off strictly behind the pushing feet (NO phantom dust 2m ahead!).
    for (int32 I = 0; I < 3; ++I)
    {
        const float Side = (I == 0) ? 1.f : ((I == 1) ? -1.f : 0.35f);
        const FVector Pos(
            Loc.X - Fwd2D.X * (14.f + 11.f * float(I)) + Right2D.X * (Side * 18.f),
            Loc.Y - Fwd2D.Y * (14.f + 11.f * float(I)) + Right2D.Y * (Side * 18.f),
            FloorZ + Random.FRandRange(9.f, 15.f));
        const FVector Vel = (-Fwd2D * Random.FRandRange(165.f, 255.f))
            + Right2D * (Side * Random.FRandRange(48.f, 92.f))
            + FVector(0.f, 0.f, Random.FRandRange(18.f, 38.f));
        SpawnDustPuff(Pos, Vel, 0.012f * float(I), Random.FRandRange(0.36f, 0.52f),
            Random.FRandRange(20.f, 28.f), Random.FRandRange(52.f, 74.f), 0.56f,
            bLocalFirstPerson ? 0.32f : 0.36f);
    }
    for (int32 I = 0; I < 3; ++I)
    {
        const float Side = (I % 2 == 0) ? 1.f : -1.f;
        const FVector Pos(Loc.X - Fwd2D.X * 18.f + Right2D.X * (Side * 14.f),
            Loc.Y - Fwd2D.Y * 18.f + Right2D.Y * (Side * 14.f), FloorZ + 6.f);
        const FVector Vel = (-Fwd2D * Random.FRandRange(150.f, 240.f))
            + Right2D * (Side * Random.FRandRange(35.f, 85.f))
            + FVector(0.f, 0.f, Random.FRandRange(65.f, 130.f));
        SpawnDebrisChunk(Pos, Vel, FloorZ + 1.5f, Random.FRandRange(0.9f, 1.7f), Random.FRandRange(0.32f, 0.48f));
    }

    // 2. Attach live speed-coupled aerodynamic bow-shroud (SM_ShieldCharge_Wake) hugging the buckler rim.
    if (ChargeWakeMeshes.Num() < ChargeWakeCapacity)
    {
        RefreshActiveCount();
        return INDEX_NONE;
    }
    const int32 Slot = ChargeWakeCursor;
    ChargeWakeCursor = (ChargeWakeCursor + 1) % ChargeWakeCapacity;
    FChargeWakeSlot& Wake = ChargeWakes[Slot];
    Wake.bActive = true;
    Wake.bEnding = false;
    Wake.bTrackedActor = true;
    Wake.bLocalFirstPerson = bLocalFirstPerson;
    Wake.Age = 0.f;
    Wake.EndAge = 0.f;
    Wake.EndDuration = 0.16f;
    Wake.MaxLife = 1.65f;
    Wake.SpeedAlpha = 0.14f;
    Wake.TargetSpeedAlpha = 0.14f;
    Wake.FlowPhase = 0.f;
    Wake.FloorOffsetZ = SafeFloorOffset;
    Wake.DistanceSinceDust = 0.f;
    Wake.Seed = Random.FRand();
    Wake.StepSign = 1;
    Wake.Charger = Charger;
    Wake.LastLoc = Loc;
    Wake.Forward = Fwd2D;
    Wake.Origin = Loc + FVector(0.f, 0.f, bLocalFirstPerson ? 34.f : 42.f) + Fwd2D * (bLocalFirstPerson ? 30.f : 36.f);

    if (UStaticMeshComponent* Comp = ChargeWakeMeshes[Slot])
    {
        Comp->SetWorldLocationAndRotation(Wake.Origin, Fwd2D.Rotation());
        Comp->SetWorldScale3D(FVector(0.42f, 0.78f, 0.78f));
        Comp->SetVisibility(true);
    }
    if (UMaterialInstanceDynamic* MID = ChargeWakeMaterials[Slot])
    {
        MID->SetScalarParameterValue(TEXT("ModeDome"), 0.f);
        MID->SetScalarParameterValue(TEXT("ModeWake"), 1.f);
        MID->SetScalarParameterValue(TEXT("Seed"), Wake.Seed);
        MID->SetScalarParameterValue(TEXT("SweepHead"), Wake.SpeedAlpha);
        MID->SetScalarParameterValue(TEXT("AgeNorm"), 0.f);
        MID->SetScalarParameterValue(TEXT("Fade"), 0.f);
        MID->SetScalarParameterValue(TEXT("RefractionStrength"), 0.036f);
        MID->SetScalarParameterValue(TEXT("EdgeStrength"), 0.28f);
    }

    RefreshActiveCount();
    return Slot;
}

void UShieldImpactFXSubsystem::UpdateShieldChargeWake(int32 SlotIndex, float SpeedAlpha)
{
    if (SlotIndex < 0 || SlotIndex >= ChargeWakeCapacity) return;
    FChargeWakeSlot& Wake = ChargeWakes[SlotIndex];
    if (!Wake.bActive || Wake.bEnding) return;
    Wake.TargetSpeedAlpha = FMath::Clamp(SpeedAlpha, 0.10f, 1.0f);
}

void UShieldImpactFXSubsystem::EndShieldChargeWake(int32 SlotIndex, bool bHardArrest)
{
    if (SlotIndex < 0 || SlotIndex >= ChargeWakeCapacity) return;
    FChargeWakeSlot& Wake = ChargeWakes[SlotIndex];
    if (!Wake.bActive || Wake.bEnding) return;
    Wake.bEnding = true;
    Wake.EndAge = 0.f;
    Wake.EndDuration = bHardArrest ? 0.11f : 0.17f;

    // Unobstructed terminal boot-plant brake: kick forward-skidding dust & micro-gravel strictly when grounded.
    const auto* BrakeChar = Cast<ACharacter>(Wake.Charger.Get());
    const bool bBrakeGrounded = !BrakeChar || !BrakeChar->GetCharacterMovement() || BrakeChar->GetCharacterMovement()->IsMovingOnGround();
    if (!bHardArrest && Wake.Charger.IsValid() && bBrakeGrounded)
    {
        const FVector Loc = Wake.Charger->GetActorLocation();
        const FVector Fwd2D = Wake.Forward;
        const FVector Right2D = FVector::CrossProduct(FVector::UpVector, Fwd2D).GetSafeNormal();
        const float FloorZ = static_cast<float>(Loc.Z) - Wake.FloorOffsetZ;
        for (int32 I = 0; I < 3; ++I)
        {
            const float Side = (I == 0) ? -1.f : ((I == 1) ? 1.f : -0.4f);
            const FVector Pos(
                Loc.X + Fwd2D.X * (16.f + 10.f * float(I)) + Right2D.X * (Side * 18.f),
                Loc.Y + Fwd2D.Y * (16.f + 10.f * float(I)) + Right2D.Y * (Side * 18.f),
                FloorZ + Random.FRandRange(9.f, 15.f));
            const FVector Vel = Fwd2D * Random.FRandRange(145.f, 235.f)
                + Right2D * (Side * Random.FRandRange(45.f, 88.f))
                + FVector(0.f, 0.f, Random.FRandRange(16.f, 34.f));
            SpawnDustPuff(Pos, Vel, 0.015f * float(I), Random.FRandRange(0.38f, 0.56f),
                Random.FRandRange(22.f, 30.f), Random.FRandRange(58.f, 82.f), 0.56f, 0.34f);
        }
        for (int32 I = 0; I < 2; ++I)
        {
            const float Side = (I == 0) ? -1.f : 1.f;
            const FVector Pos(Loc.X + Fwd2D.X * 22.f + Right2D.X * (Side * 14.f),
                Loc.Y + Fwd2D.Y * 22.f + Right2D.Y * (Side * 14.f), FloorZ + 6.f);
            const FVector Vel = Fwd2D * Random.FRandRange(160.f, 240.f)
                + Right2D * (Side * Random.FRandRange(35.f, 75.f))
                + FVector(0.f, 0.f, Random.FRandRange(55.f, 110.f));
            SpawnDebrisChunk(Pos, Vel, FloorZ + 1.5f, Random.FRandRange(0.9f, 1.6f), Random.FRandRange(0.30f, 0.45f));
        }
    }
    RefreshActiveCount();
}

void UShieldImpactFXSubsystem::EmitShieldChargeBurst(const FVector& Origin, const FVector& Forward, float FloorZ,
    UCameraComponent* ViewCamera, bool bLocalFirstPerson)
{
    UWorld* World = GetWorld();
    if (!World || World->GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer()) return;
    if (!EnsurePoolsReady()) return;

    FVector CamLoc = FVector::ZeroVector;
    if (IsValid(ViewCamera))
    {
        LastCamera = ViewCamera;
        CamLoc = ViewCamera->GetComponentLocation();
    }
    else if (auto* CamMgr = UGameplayStatics::GetPlayerCameraManager(this, 0))
    {
        CamLoc = CamMgr->GetCameraLocation();
    }
    if (!CamLoc.IsZero() && FVector::DistSquared(CamLoc, Origin) > FMath::Square(ShieldFXAssets::MaxVisibleDistanceCM))
        return;

    const FVector Fwd2D = Forward.GetSafeNormal2D(SMALL_NUMBER, FVector::ForwardVector);
    const FVector Right2D = FVector::CrossProduct(FVector::UpVector, Fwd2D).GetSafeNormal();

    // Standalone aerodynamic slipstream wake pulse (no detached floating O-ring!).
    if (ChargeWakeMeshes.Num() == ChargeWakeCapacity)
    {
        const int32 Slot = ChargeWakeCursor;
        ChargeWakeCursor = (ChargeWakeCursor + 1) % ChargeWakeCapacity;
        FChargeWakeSlot& Wake = ChargeWakes[Slot];
        Wake.bActive = true;
        Wake.bEnding = false;
        Wake.bTrackedActor = false;
        Wake.bLocalFirstPerson = bLocalFirstPerson;
        Wake.Age = 0.f;
        Wake.EndAge = 0.f;
        Wake.EndDuration = 0.14f;
        Wake.MaxLife = 0.28f;
        Wake.SpeedAlpha = 0.28f;
        Wake.TargetSpeedAlpha = 0.72f;
        Wake.FlowPhase = 0.f;
        Wake.FloorOffsetZ = FMath::Max(40.f, static_cast<float>(Origin.Z) - FloorZ);
        Wake.DistanceSinceDust = 0.f;
        Wake.Seed = Random.FRand();
        Wake.StepSign = 1;
        Wake.Charger.Reset();
        Wake.Origin = Origin;
        Wake.LastLoc = Origin;
        Wake.Forward = Fwd2D;

        if (UStaticMeshComponent* Comp = ChargeWakeMeshes[Slot])
        {
            Comp->SetWorldLocationAndRotation(Wake.Origin, Fwd2D.Rotation());
            Comp->SetWorldScale3D(FVector(0.55f, 0.84f, 0.84f));
            Comp->SetVisibility(true);
        }
        if (UMaterialInstanceDynamic* MID = ChargeWakeMaterials[Slot])
        {
            MID->SetScalarParameterValue(TEXT("ModeDome"), 0.f);
            MID->SetScalarParameterValue(TEXT("ModeWake"), 1.f);
            MID->SetScalarParameterValue(TEXT("Seed"), Wake.Seed);
            MID->SetScalarParameterValue(TEXT("SweepHead"), Wake.SpeedAlpha);
            MID->SetScalarParameterValue(TEXT("AgeNorm"), 0.f);
            MID->SetScalarParameterValue(TEXT("Fade"), 0.45f);
            MID->SetScalarParameterValue(TEXT("RefractionStrength"), 0.048f);
            MID->SetScalarParameterValue(TEXT("EdgeStrength"), 0.42f);
        }
    }

    // Grounded rear-boot traction launch dust strictly behind the push-off point.
    for (int32 I = 0; I < 3; ++I)
    {
        const float Side = (I == 0) ? -1.f : ((I == 1) ? 1.f : 0.3f);
        const FVector SpawnPos(
            Origin.X - Fwd2D.X * (18.f + 12.f * float(I)) + Right2D.X * (Side * 20.f),
            Origin.Y - Fwd2D.Y * (18.f + 12.f * float(I)) + Right2D.Y * (Side * 20.f),
            FloorZ + Random.FRandRange(10.f, 16.f));
        const FVector Vel = (-Fwd2D * Random.FRandRange(150.f, 235.f))
            + Right2D * (Side * Random.FRandRange(52.f, 95.f))
            + FVector(0.f, 0.f, Random.FRandRange(18.f, 38.f));
        SpawnDustPuff(
            SpawnPos, Vel, 0.015f * float(I),
            Random.FRandRange(0.36f, 0.54f),
            Random.FRandRange(22.f, 30.f),
            Random.FRandRange(56.f, 78.f),
            0.58f,
            bLocalFirstPerson ? 0.32f : 0.34f);
    }

    RefreshActiveCount();
}

void UShieldImpactFXSubsystem::EmitShieldChargeEarthshatter(const FVector& Origin, float FloorZ, float RadiusCM,
    bool bArrestUpgraded, UCameraComponent* ViewCamera)
{
    if (!EnsurePoolsReady()) return;
    UWorld* World = GetWorld();
    if (!World) return;
    if (ViewCamera) LastCamera = ViewCamera;

    FVector CamLoc = FVector::ZeroVector;
    if (ViewCamera) CamLoc = ViewCamera->GetComponentLocation();
    else if (APlayerCameraManager* CamMgr = UGameplayStatics::GetPlayerCameraManager(World, 0)) CamLoc = CamMgr->GetCameraLocation();
    if (!CamLoc.IsZero() && FVector::DistSquared(CamLoc, Origin) > FMath::Square(ShieldFXAssets::MaxVisibleDistanceCM))
        return;

    const float SafeR = FMath::Clamp(RadiusCM, 220.f, 520.f);
    // Upward-expanding 360-deg compressed air shockwave dome anchored to the ground slam point.
    const int32 Slot = DomeCursor;
    DomeCursor = (DomeCursor + 1) % DomeCapacity;
    FDomeSlot& Dome = Domes[Slot];
    Dome.bActive = true;
    Dome.Age = 0.f;
    Dome.Duration = bArrestUpgraded ? 0.30f : 0.24f;
    Dome.MaxRadiusCM = SafeR * 0.48f;
    Dome.TravelCM = bArrestUpgraded ? 42.f : 28.f;
    Dome.Refraction = bArrestUpgraded ? 0.082f : 0.068f;
    Dome.Edge = bArrestUpgraded ? 0.68f : 0.56f;
    Dome.Seed = Random.FRand();
    Dome.Origin = FVector(Origin.X, Origin.Y, FloorZ + 22.f);
    Dome.Axis = FVector::UpVector;

    if (UStaticMeshComponent* Comp = DomeMeshes[Slot])
    {
        Comp->SetWorldLocationAndRotation(Dome.Origin, FRotator(90.f, 0.f, 0.f));
        Comp->SetWorldScale3D(FVector(0.35f));
        Comp->SetVisibility(true);
    }
    if (UMaterialInstanceDynamic* MID = DomeMaterials[Slot])
    {
        MID->SetScalarParameterValue(TEXT("ModeDome"), 1.f);
        MID->SetScalarParameterValue(TEXT("SweepHead"), 2.f);
        MID->SetScalarParameterValue(TEXT("Seed"), Dome.Seed);
        MID->SetScalarParameterValue(TEXT("AgeNorm"), 0.f);
        MID->SetScalarParameterValue(TEXT("Fade"), 1.f);
        MID->SetScalarParameterValue(TEXT("RefractionStrength"), Dome.Refraction);
        MID->SetScalarParameterValue(TEXT("EdgeStrength"), Dome.Edge);
    }

    // 360-degree radial ground-skimming shock dust ring (10 puffs) + popped stone chips (6 chunks).
    const int32 PuffCount = bArrestUpgraded ? 10 : 8;
    for (int32 I = 0; I < PuffCount; ++I)
    {
        const float Angle = (2.f * PI * float(I)) / float(PuffCount) + Random.FRandRange(-0.18f, 0.18f);
        const FVector Dir(FMath::Cos(Angle), FMath::Sin(Angle), 0.f);
        const FVector Pos(Origin.X + Dir.X * 52.f, Origin.Y + Dir.Y * 52.f, FloorZ + Random.FRandRange(10.f, 20.f));
        const float OutSpeed = SafeR * Random.FRandRange(0.72f, 1.05f);
        SpawnDustPuff(
            Pos,
            Dir * OutSpeed + FVector(0.f, 0.f, Random.FRandRange(22.f, 52.f)),
            Random.FRandRange(0.f, 0.035f),
            Random.FRandRange(0.50f, 0.72f),
            Random.FRandRange(34.f, 48.f),
            Random.FRandRange(88.f, bArrestUpgraded ? 132.f : 112.f),
            0.55f,
            bArrestUpgraded ? 0.44f : 0.36f);
    }
    const int32 ChipCount = bArrestUpgraded ? 7 : 5;
    for (int32 I = 0; I < ChipCount; ++I)
    {
        const float Angle = (2.f * PI * float(I)) / float(ChipCount) + Random.FRandRange(-0.22f, 0.22f);
        const FVector Dir(FMath::Cos(Angle), FMath::Sin(Angle), 0.f);
        const FVector Pos(Origin.X + Dir.X * 36.f, Origin.Y + Dir.Y * 36.f, FloorZ + 12.f);
        const FVector Vel = Dir * Random.FRandRange(160.f, bArrestUpgraded ? 340.f : 260.f)
            + FVector(0.f, 0.f, Random.FRandRange(180.f, bArrestUpgraded ? 310.f : 240.f));
        SpawnDebrisChunk(Pos, Vel, FloorZ + 2.f, Random.FRandRange(1.4f, bArrestUpgraded ? 2.6f : 2.1f), Random.FRandRange(0.48f, 0.68f));
    }

    RefreshActiveCount();
}

void UShieldImpactFXSubsystem::EmitShieldChargeCounterShock(const FVector& Origin, float RadiusCM, UCameraComponent* ViewCamera)
{
    if (!EnsurePoolsReady()) return;
    UWorld* World = GetWorld();
    if (!World) return;
    if (ViewCamera) LastCamera = ViewCamera;

    FVector CamLoc = FVector::ZeroVector;
    if (ViewCamera) CamLoc = ViewCamera->GetComponentLocation();
    else if (APlayerCameraManager* CamMgr = UGameplayStatics::GetPlayerCameraManager(World, 0)) CamLoc = CamMgr->GetCameraLocation();
    if (!CamLoc.IsZero() && FVector::DistSquared(CamLoc, Origin) > FMath::Square(ShieldFXAssets::MaxVisibleDistanceCM))
        return;

    const int32 Slot = DomeCursor;
    DomeCursor = (DomeCursor + 1) % DomeCapacity;
    FDomeSlot& Dome = Domes[Slot];
    Dome.bActive = true;
    Dome.Age = 0.f;
    Dome.Duration = 0.20f;
    Dome.MaxRadiusCM = FMath::Clamp(RadiusCM * 0.46f, 80.f, 180.f);
    Dome.TravelCM = 12.f;
    Dome.Refraction = 0.062f;
    Dome.Edge = 0.58f;
    Dome.Seed = Random.FRand();
    Dome.Origin = Origin;
    Dome.Axis = FVector::UpVector;

    if (UStaticMeshComponent* Comp = DomeMeshes[Slot])
    {
        Comp->SetWorldLocationAndRotation(Dome.Origin, FRotator(90.f, 0.f, 0.f));
        Comp->SetWorldScale3D(FVector(0.28f));
        Comp->SetVisibility(true);
    }
    if (UMaterialInstanceDynamic* MID = DomeMaterials[Slot])
    {
        MID->SetScalarParameterValue(TEXT("ModeDome"), 1.f);
        MID->SetScalarParameterValue(TEXT("SweepHead"), 2.f);
        MID->SetScalarParameterValue(TEXT("Seed"), Dome.Seed);
        MID->SetScalarParameterValue(TEXT("AgeNorm"), 0.f);
        MID->SetScalarParameterValue(TEXT("Fade"), 1.f);
        MID->SetScalarParameterValue(TEXT("RefractionStrength"), Dome.Refraction);
        MID->SetScalarParameterValue(TEXT("EdgeStrength"), Dome.Edge);
    }

    RefreshActiveCount();
}

void UShieldImpactFXSubsystem::EmitJudgmentVortex(const FVector& Origin, float RadiusCM, bool bBankEmpowered,
    UCameraComponent* ViewCamera)
{
    UWorld* World = GetWorld();
    if (!World || ShieldFXAssets::IsFXDedicatedSuppressed(World)) return;
    if (!EnsurePoolsReady()) return;
    if (IsValid(ViewCamera)) LastCamera = ViewCamera;

    FVector CamLoc = FVector::ZeroVector;
    if (IsValid(ViewCamera)) CamLoc = ViewCamera->GetComponentLocation();
    else if (APlayerCameraManager* CamMgr = UGameplayStatics::GetPlayerCameraManager(World, 0)) CamLoc = CamMgr->GetCameraLocation();
    if (!CamLoc.IsZero() && FVector::DistSquared(CamLoc, Origin) > FMath::Square(ShieldFXAssets::MaxVortexVisibleDistanceCM))
        return;

    const float SafeR = FMath::Clamp(RadiusCM, 260.f, 560.f);

    // Lazily finish VortexWaveMeshes if SM_LeapGroundWave completed async streaming after initial pool creation.
    if (VortexWaveMeshes.IsEmpty())
    {
        if (auto* LeapWaveMesh = Cast<UStaticMesh>(ShieldFXAssets::LeapGroundWaveMeshPath.ResolveObject()))
        {
            UObject* Outer = World->GetWorldSettings() ? static_cast<UObject*>(World->GetWorldSettings()) : static_cast<UObject*>(this);
            VortexWaveMeshes.Reserve(VortexWaveCapacity);
            VortexWaveMaterials.Reserve(VortexWaveCapacity);
            for (int32 I = 0; I < VortexWaveCapacity; ++I)
            {
                auto* Comp = NewObject<UStaticMeshComponent>(Outer);
                Comp->SetMobility(EComponentMobility::Movable);
                Comp->SetStaticMesh(LeapWaveMesh);
                if (UMaterialInterface* BaseWaveMat = LeapWaveMesh->GetMaterial(0))
                    Comp->SetMaterial(0, BaseWaveMat);
                Comp->SetCollisionEnabled(ECollisionEnabled::NoCollision);
                Comp->SetGenerateOverlapEvents(false);
                Comp->SetCanEverAffectNavigation(false);
                Comp->SetCastShadow(false);
                Comp->bReceivesDecals = false;
                Comp->bAffectDistanceFieldLighting = false;
                Comp->SetVisibility(false);
                Comp->RegisterComponentWithWorld(World);
                auto* MID = Comp->CreateDynamicMaterialInstance(0);
                if (MID) MID->SetScalarParameterValue(TEXT("Opacity"), 0.f);
                VortexWaveMeshes.Add(Comp);
                VortexWaveMaterials.Add(MID);
            }
        }
    }

    // 1. Single downward ground trace so ground rings, sculpted crest, dust & debris hug the real terrain!
    FVector FloorPos(Origin.X, Origin.Y, Origin.Z - 90.f);
    FVector FloorNorm = FVector::UpVector;
    {
        FHitResult GroundHit;
        FCollisionQueryParams GroundQ(SCENE_QUERY_STAT(ShieldVortexGround), false);
        const FVector TraceStart = Origin + FVector(0.f, 0.f, 24.f);
        const FVector TraceEnd = Origin - FVector(0.f, 0.f, 280.f);
        FCollisionObjectQueryParams StaticObj;
        StaticObj.AddObjectTypesToQuery(ECC_WorldStatic);
        if (World->LineTraceSingleByObjectType(GroundHit, TraceStart, TraceEnd, StaticObj, GroundQ)
            && GroundHit.bBlockingHit && GroundHit.ImpactNormal.Z > 0.45f)
        {
            FloorPos = GroundHit.ImpactPoint;
            FloorNorm = GroundHit.ImpactNormal.GetSafeNormal();
        }
        else if (World->LineTraceSingleByChannel(GroundHit, TraceStart, TraceEnd, ECC_Visibility, GroundQ)
            && GroundHit.bBlockingHit && GroundHit.ImpactNormal.Z > 0.45f
            && (!GroundHit.GetActor() || !GroundHit.GetActor()->IsA<APawn>()))
        {
            FloorPos = GroundHit.ImpactPoint;
            FloorNorm = GroundHit.ImpactNormal.GetSafeNormal();
        }
    }

    // 2. Triple HDR 360-deg glowing shockwave rings + optical pressure ring + 28/42 explosive radial spark streaks!
    if (auto* LegacyFX = World->GetSubsystem<UFPSImpactFXSubsystem>())
    {
        LegacyFX->SpawnShieldVortexBurst(Origin, FloorPos, FloorNorm, SafeR, bBankEmpowered, ViewCamera);
    }

    // 3. Sculpted 3D expanding ground shockwave crest (SM_LeapGroundWave) sweeping the full blast radius.
    if (VortexWaveMeshes.Num() == VortexWaveCapacity)
    {
        const int32 WSlot = VortexWaveCursor;
        VortexWaveCursor = (VortexWaveCursor + 1) % VortexWaveCapacity;
        FVortexWaveSlot& Wave = VortexWaves[WSlot];
        Wave.bActive = true;
        Wave.Age = 0.f;
        Wave.Duration = bBankEmpowered ? 0.44f : 0.38f;
        Wave.MaxRadiusCM = SafeR * 1.08f;
        Wave.ZScale = bBankEmpowered ? 1.85f : 1.48f;
        Wave.Origin = FloorPos + FloorNorm * 4.5f;
        Wave.Rotation = FQuat::FindBetweenNormals(FVector::UpVector, FloorNorm);
        if (UStaticMeshComponent* Comp = VortexWaveMeshes[WSlot])
        {
            Comp->SetWorldLocationAndRotation(Wave.Origin, Wave.Rotation);
            Comp->SetWorldScale3D(FVector(0.75f, 0.75f, Wave.ZScale));
            Comp->SetVisibility(true);
        }
        if (VortexWaveMaterials.IsValidIndex(WSlot) && VortexWaveMaterials[WSlot])
        {
            VortexWaveMaterials[WSlot]->SetScalarParameterValue(TEXT("Opacity"), 1.f);
        }
    }

    // 4. Dual 3D concussive air-refraction domes:
    //    (a) Full-radius ground-anchored upward shock hemisphere (0.92 * R)
    //    (b) Fast chest-height blast-front shell aimed toward the viewer for immediate mid-air punch!
    auto SpawnVortexDome = [&](const FVector& Pos, const FVector& Axis, float MaxR, float Travel, float Dur, float Refr, float Edge)
    {
        const int32 Slot = DomeCursor;
        DomeCursor = (DomeCursor + 1) % DomeCapacity;
        FDomeSlot& Dome = Domes[Slot];
        Dome.bActive = true;
        Dome.Age = 0.f;
        Dome.Duration = Dur;
        Dome.MaxRadiusCM = MaxR;
        Dome.TravelCM = Travel;
        Dome.Refraction = Refr;
        Dome.Edge = Edge;
        Dome.Seed = Random.FRand();
        Dome.Origin = Pos;
        Dome.Axis = Axis.GetSafeNormal(SMALL_NUMBER, FVector::UpVector);
        if (UStaticMeshComponent* Comp = DomeMeshes[Slot])
        {
            Comp->SetWorldLocationAndRotation(Dome.Origin, Dome.Axis.Rotation());
            Comp->SetWorldScale3D(FVector(0.45f));
            Comp->SetVisibility(true);
        }
        if (UMaterialInstanceDynamic* MID = DomeMaterials[Slot])
        {
            MID->SetScalarParameterValue(TEXT("ModeDome"), 1.f);
            MID->SetScalarParameterValue(TEXT("ModeWake"), 0.f);
            MID->SetScalarParameterValue(TEXT("SweepHead"), 2.f);
            MID->SetScalarParameterValue(TEXT("Seed"), Dome.Seed);
            MID->SetScalarParameterValue(TEXT("AgeNorm"), 0.f);
            MID->SetScalarParameterValue(TEXT("Fade"), 1.f);
            MID->SetScalarParameterValue(TEXT("RefractionStrength"), Dome.Refraction);
            MID->SetScalarParameterValue(TEXT("EdgeStrength"), Dome.Edge);
        }
    };
    SpawnVortexDome(FloorPos + FloorNorm * 18.f, FloorNorm, SafeR * 0.92f, bBankEmpowered ? 56.f : 42.f,
        bBankEmpowered ? 0.40f : 0.34f, bBankEmpowered ? 0.118f : 0.098f, bBankEmpowered ? 1.15f : 0.95f);
    const FVector ToEye = !CamLoc.IsZero() ? (CamLoc - Origin).GetSafeNormal(SMALL_NUMBER, FVector::UpVector) : FVector::UpVector;
    SpawnVortexDome(Origin, ToEye, SafeR * 0.64f, 36.f,
        bBankEmpowered ? 0.28f : 0.23f, bBankEmpowered ? 0.105f : 0.088f, bBankEmpowered ? 1.18f : 1.02f);

    // 5. Pooled zero-shadow high-energy impact flash light (0.24 s crisp exponential decay).
    if (VortexFlashLight)
    {
        VortexFlash.bActive = true;
        VortexFlash.Age = 0.f;
        VortexFlash.Duration = bBankEmpowered ? 0.28f : 0.24f;
        VortexFlash.PeakIntensity = bBankEmpowered ? 38000.f : 24000.f;
        VortexFlashLight->SetWorldLocation(Origin + FVector(0.f, 0.f, 22.f));
        VortexFlashLight->SetLightColor(bBankEmpowered ? FLinearColor(1.f, 0.66f, 0.24f) : FLinearColor(1.f, 0.86f, 0.52f));
        VortexFlashLight->SetAttenuationRadius(SafeR * 1.65f);
        VortexFlashLight->SetIntensity(VortexFlash.PeakIntensity);
        VortexFlashLight->SetVisibility(true);
    }

    // 6. High-velocity 360-deg ground shock dust ring (14/18 puffs) + flying debris chunks (10/14).
    const float FloorZ = static_cast<float>(FloorPos.Z);
    const int32 PuffCount = bBankEmpowered ? 18 : 14;
    for (int32 I = 0; I < PuffCount; ++I)
    {
        const float Angle = (2.f * PI * float(I)) / float(PuffCount) + Random.FRandRange(-0.14f, 0.14f);
        const FVector Dir(FMath::Cos(Angle), FMath::Sin(Angle), 0.f);
        const FVector Pos(FloorPos.X + Dir.X * 58.f, FloorPos.Y + Dir.Y * 58.f, FloorZ + Random.FRandRange(12.f, 26.f));
        const float OutSpeed = SafeR * Random.FRandRange(1.12f, 1.55f);
        SpawnDustPuff(
            Pos,
            Dir * OutSpeed + FVector(0.f, 0.f, Random.FRandRange(34.f, 76.f)),
            Random.FRandRange(0.f, 0.028f),
            Random.FRandRange(0.56f, 0.82f),
            Random.FRandRange(44.f, 62.f),
            Random.FRandRange(112.f, bBankEmpowered ? 168.f : 142.f),
            0.54f,
            bBankEmpowered ? 0.56f : 0.48f);
    }
    const int32 ChipCount = bBankEmpowered ? 14 : 10;
    for (int32 I = 0; I < ChipCount; ++I)
    {
        const float Angle = (2.f * PI * float(I)) / float(ChipCount) + Random.FRandRange(-0.18f, 0.18f);
        const FVector Dir(FMath::Cos(Angle), FMath::Sin(Angle), 0.f);
        const FVector Pos(FloorPos.X + Dir.X * 42.f, FloorPos.Y + Dir.Y * 42.f, FloorZ + 14.f);
        const FVector Vel = Dir * Random.FRandRange(220.f, bBankEmpowered ? 440.f : 350.f)
            + FVector(0.f, 0.f, Random.FRandRange(220.f, bBankEmpowered ? 380.f : 310.f));
        SpawnDebrisChunk(Pos, Vel, FloorZ + 2.f, Random.FRandRange(1.7f, bBankEmpowered ? 3.1f : 2.6f), Random.FRandRange(0.55f, 0.80f));
    }

    RefreshActiveCount();
}

void UShieldImpactFXSubsystem::RefreshActiveCount()
{
    int32 Count = 0;
    for (const auto& A : FanArcs) if (A.bActive) ++Count;
    for (const auto& D : Domes) if (D.bActive) ++Count;
    for (const auto& W : ChargeWakes) if (W.bActive) ++Count;
    for (const auto& V : VortexWaves) if (V.bActive) ++Count;
    if (VortexFlash.bActive) ++Count;
    for (const auto& P : DustParticles) if (P.bActive) ++Count;
    for (const auto& C : DebrisParticles) if (C.bActive) ++Count;
    ActiveCount = Count;
}

void UShieldImpactFXSubsystem::Tick(float DeltaTime)
{
    if (!bPoolsReady || ActiveCount <= 0) return;
    const float SafeDelta = FMath::Clamp(DeltaTime, 0.f, 0.05f);

    FVector Eye = FVector::ZeroVector;
    if (LastCamera.IsValid()) Eye = LastCamera->GetComponentLocation();
    else if (auto* CamMgr = UGameplayStatics::GetPlayerCameraManager(this, 0)) Eye = CamMgr->GetCameraLocation();

    // 1. Update swept 120-deg FanArc shells (1 draw call per active cast).
    for (int32 I = 0; I < FanArcCapacity; ++I)
    {
        FFanArcSlot& Arc = FanArcs[I];
        if (!Arc.bActive) continue;
        Arc.Age += SafeDelta;
        if (Arc.Age >= Arc.Duration)
        {
            Arc.bActive = false;
            if (FanArcMeshes.IsValidIndex(I) && FanArcMeshes[I]) FanArcMeshes[I]->SetVisibility(false);
            continue;
        }
        const float U = FMath::Clamp(Arc.Age / Arc.Duration, 0.f, 1.f);
        // SweepHead races 0 -> 1.18 across the first 78 ms right in sync with the 74 ms buckler whip!
        const float SweepHead = FMath::Clamp(Arc.Age / 0.078f, 0.f, 1.f) * 1.24f;
        // Outward radial surge across RangeCM (unit mesh outer radius = 100 cm):
        // starts snug around the swinging shield (0.48 m) and pushes swiftly out to ~72% of RangeCM!
        const float Expand = 1.f - FMath::Pow(1.f - U, 2.4f);
        const float TargetScaleXY = FMath::Lerp(0.46f, (Arc.RangeCM * 0.72f) / 100.f, Expand);
        const float TargetScaleZ = FMath::Lerp(0.82f, 1.28f, Expand);
        const float AngleRatio = FMath::Clamp(Arc.HalfAngleDeg / 60.f, 0.75f, 1.25f);
        const float ForwardPush = Expand * 34.f;
        const float Fade = FMath::SmoothStep(0.f, 0.07f, U) * (1.f - FMath::SmoothStep(0.28f, 1.f, U));
        const float Boost = 1.f + Arc.ImpactBoost;

        if (UStaticMeshComponent* Comp = FanArcMeshes[I])
        {
            Comp->SetWorldLocationAndRotation(Arc.Origin + Arc.Forward * ForwardPush, Arc.Forward.Rotation());
            Comp->SetWorldScale3D(FVector(TargetScaleXY, TargetScaleXY * AngleRatio, TargetScaleZ));
        }
        if (UMaterialInstanceDynamic* MID = FanArcMaterials[I])
        {
            MID->SetScalarParameterValue(TEXT("SweepHead"), SweepHead);
            MID->SetScalarParameterValue(TEXT("AgeNorm"), U);
            MID->SetScalarParameterValue(TEXT("Fade"), Fade);
            MID->SetScalarParameterValue(TEXT("RefractionStrength"), Arc.BaseRefraction * Boost);
            MID->SetScalarParameterValue(TEXT("EdgeStrength"), Arc.BaseEdge * Boost);
        }
    }

    // 2. Update 3D directional concussive BashDomes.
    for (int32 I = 0; I < DomeCapacity; ++I)
    {
        FDomeSlot& Dome = Domes[I];
        if (!Dome.bActive) continue;
        Dome.Age += SafeDelta;
        if (Dome.Age >= Dome.Duration)
        {
            Dome.bActive = false;
            if (DomeMeshes.IsValidIndex(I) && DomeMeshes[I]) DomeMeshes[I]->SetVisibility(false);
            continue;
        }
        const float U = FMath::Clamp(Dome.Age / Dome.Duration, 0.f, 1.f);
        const float Expand = 1.f - FMath::Pow(1.f - U, 2.8f);
        const float RadiusScale = FMath::Lerp(0.22f, Dome.MaxRadiusCM / 100.f, Expand);
        const float AxialScale = RadiusScale * FMath::Lerp(0.75f, 1.15f, Expand);
        const float Fade = FMath::SmoothStep(0.f, 0.08f, U) * (1.f - FMath::SmoothStep(0.22f, 1.f, U));

        if (UStaticMeshComponent* Comp = DomeMeshes[I])
        {
            Comp->SetWorldLocationAndRotation(Dome.Origin + Dome.Axis * (Dome.TravelCM * Expand), Dome.Axis.Rotation());
            Comp->SetWorldScale3D(FVector(AxialScale, RadiusScale, RadiusScale));
        }
        if (UMaterialInstanceDynamic* MID = DomeMaterials[I])
        {
            MID->SetScalarParameterValue(TEXT("AgeNorm"), U);
            MID->SetScalarParameterValue(TEXT("Fade"), Fade);
            MID->SetScalarParameterValue(TEXT("RefractionStrength"), Dome.Refraction);
            MID->SetScalarParameterValue(TEXT("EdgeStrength"), Dome.Edge);
        }
    }

    // 2b. Update live speed-coupled Shield Charge aerodynamic bow-shrouds + real-displacement boot-kick dust.
    for (int32 I = 0; I < ChargeWakeCapacity; ++I)
    {
        FChargeWakeSlot& Wake = ChargeWakes[I];
        if (!Wake.bActive) continue;
        Wake.Age += SafeDelta;
        if (Wake.bEnding)
        {
            Wake.EndAge += SafeDelta;
            if (Wake.EndAge >= Wake.EndDuration)
            {
                Wake.bActive = false;
                if (ChargeWakeMeshes.IsValidIndex(I) && ChargeWakeMeshes[I]) ChargeWakeMeshes[I]->SetVisibility(false);
                continue;
            }
        }
        else if (Wake.Age >= Wake.MaxLife || (Wake.bTrackedActor && !Wake.Charger.IsValid()))
        {
            Wake.bEnding = true;
            Wake.EndAge = 0.f;
            Wake.EndDuration = 0.14f;
        }

        if (Wake.bTrackedActor && Wake.Charger.IsValid())
        {
            const FVector CurLoc = Wake.Charger->GetActorLocation();
            const float StepMoved = static_cast<float>(FVector::Dist2D(CurLoc, Wake.LastLoc));
            if (SafeDelta > SMALL_NUMBER && StepMoved < 260.f && !Wake.bEnding)
            {
                // Auto-derive speed ratio on remote observers where UpdateShieldChargeWake is not explicitly ticked.
                const float RealSpeedRatio = FMath::Clamp((StepMoved / SafeDelta) / 1450.f, 0.12f, 1.0f);
                const float Desired = FMath::Max(Wake.TargetSpeedAlpha, RealSpeedRatio);
                Wake.SpeedAlpha = FMath::FInterpTo(Wake.SpeedAlpha, Desired, SafeDelta, 16.f);

                // Emit grounded alternating boot-kick dust strictly behind REAL footsteps when grounded (skip while airborne over drops!).
                const auto* WakeChar = Cast<ACharacter>(Wake.Charger.Get());
                const bool bWakeGrounded = !WakeChar || !WakeChar->GetCharacterMovement() || WakeChar->GetCharacterMovement()->IsMovingOnGround();
                if (bWakeGrounded)
                {
                    Wake.DistanceSinceDust += StepMoved;
                    if (Wake.DistanceSinceDust >= 108.f)
                    {
                        Wake.DistanceSinceDust = FMath::Fmod(Wake.DistanceSinceDust, 108.f);
                        Wake.StepSign = -Wake.StepSign;
                        const FVector Right2D = FVector::CrossProduct(FVector::UpVector, Wake.Forward).GetSafeNormal();
                        const float FloorZ = static_cast<float>(CurLoc.Z) - Wake.FloorOffsetZ;
                        const float Spd = Wake.SpeedAlpha;
                        const FVector BootPos(
                            CurLoc.X - Wake.Forward.X * 18.f + Right2D.X * (float(Wake.StepSign) * 19.f),
                            CurLoc.Y - Wake.Forward.Y * 18.f + Right2D.Y * (float(Wake.StepSign) * 19.f),
                            FloorZ + Random.FRandRange(9.f, 15.f));
                        const FVector BootVel = (-Wake.Forward * FMath::Lerp(115.f, 280.f, Spd))
                            + Right2D * (float(Wake.StepSign) * Random.FRandRange(42.f, 82.f))
                            + FVector(0.f, 0.f, Random.FRandRange(16.f, 36.f));
                        SpawnDustPuff(BootPos, BootVel, 0.f,
                            Random.FRandRange(0.34f, 0.50f),
                            FMath::Lerp(20.f, 30.f, Spd),
                            FMath::Lerp(48.f, 82.f, Spd),
                            0.56f,
                            FMath::Lerp(0.24f, 0.36f, Spd));
                    }
                }
            }
            Wake.LastLoc = CurLoc;
            Wake.Origin = CurLoc + FVector(0.f, 0.f, Wake.bLocalFirstPerson ? 34.f : 42.f)
                + Wake.Forward * (Wake.bLocalFirstPerson ? 30.f : 36.f);
        }
        else
        {
            Wake.SpeedAlpha = FMath::FInterpTo(Wake.SpeedAlpha, Wake.TargetSpeedAlpha, SafeDelta, 12.f);
            Wake.Origin += Wake.Forward * (FMath::Lerp(180.f, 520.f, Wake.SpeedAlpha) * SafeDelta);
        }

        const float Spd = FMath::Clamp(Wake.SpeedAlpha, 0.10f, 1.0f);
        Wake.FlowPhase += SafeDelta * FMath::Lerp(0.95f, 3.80f, Spd);
        const float RiseFade = FMath::SmoothStep(0.f, 0.065f, Wake.Age);
        const float TailFade = Wake.bEnding ? (1.f - FMath::SmoothStep(0.f, Wake.EndDuration, Wake.EndAge)) : 1.f;
        const float SpeedFade = FMath::Lerp(0.60f, 1.0f, Spd);
        const float Fade = RiseFade * TailFade * SpeedFade;
        const float BaseScaleX = FMath::Lerp(0.52f, 1.08f, Spd);
        const float BaseScaleYZ = Wake.bLocalFirstPerson ? FMath::Lerp(0.98f, 1.14f, Spd) : FMath::Lerp(0.84f, 1.02f, Spd);
        const float ScaleX = BaseScaleX * (Wake.bEnding ? FMath::Lerp(1.f, 1.24f, Wake.EndAge / Wake.EndDuration) : 1.f);
        const float ScaleYZ = BaseScaleYZ * (Wake.bEnding ? FMath::Lerp(1.f, 1.14f, Wake.EndAge / Wake.EndDuration) : 1.f);
        const float Refr = FMath::Lerp(0.042f, Wake.bLocalFirstPerson ? 0.068f : 0.064f, Spd);
        const float Edge = Wake.bLocalFirstPerson ? FMath::Lerp(0.28f, 0.44f, Spd) : FMath::Lerp(0.36f, 0.56f, Spd);

        if (ChargeWakeMeshes.IsValidIndex(I) && ChargeWakeMeshes[I])
        {
            ChargeWakeMeshes[I]->SetWorldLocationAndRotation(Wake.Origin, Wake.Forward.Rotation());
            ChargeWakeMeshes[I]->SetWorldScale3D(FVector(ScaleX, ScaleYZ, ScaleYZ));
        }
        if (ChargeWakeMaterials.IsValidIndex(I) && ChargeWakeMaterials[I])
        {
            ChargeWakeMaterials[I]->SetScalarParameterValue(TEXT("ModeDome"), 0.f);
            ChargeWakeMaterials[I]->SetScalarParameterValue(TEXT("ModeWake"), 1.f);
            ChargeWakeMaterials[I]->SetScalarParameterValue(TEXT("SweepHead"), Spd);
            ChargeWakeMaterials[I]->SetScalarParameterValue(TEXT("AgeNorm"), Wake.FlowPhase);
            ChargeWakeMaterials[I]->SetScalarParameterValue(TEXT("Fade"), Fade);
            ChargeWakeMaterials[I]->SetScalarParameterValue(TEXT("RefractionStrength"), Refr);
            ChargeWakeMaterials[I]->SetScalarParameterValue(TEXT("EdgeStrength"), Edge);
        }
    }

    // 2c. Update sculpted 3D Judgment Vortex ground shockwave crests & pooled zero-shadow flash light.
    for (int32 I = 0; I < VortexWaveCapacity; ++I)
    {
        FVortexWaveSlot& Wave = VortexWaves[I];
        if (!Wave.bActive) continue;
        Wave.Age += SafeDelta;
        if (Wave.Age >= Wave.Duration)
        {
            Wave.bActive = false;
            if (VortexWaveMeshes.IsValidIndex(I) && VortexWaveMeshes[I]) VortexWaveMeshes[I]->SetVisibility(false);
            continue;
        }
        const float U = FMath::Clamp(Wave.Age / Wave.Duration, 0.f, 1.f);
        const float Expand = 1.f - FMath::Pow(1.f - U, 2.5f);
        const float Radius = FMath::Lerp(38.f, Wave.MaxRadiusCM, Expand);
        const float ScaleXY = Radius / 50.f;
        const float ScaleZ = Wave.ZScale * FMath::Lerp(1.15f, 0.55f, U);
        if (VortexWaveMeshes.IsValidIndex(I) && VortexWaveMeshes[I])
        {
            VortexWaveMeshes[I]->SetWorldScale3D(FVector(ScaleXY, ScaleXY, ScaleZ));
        }
        if (VortexWaveMaterials.IsValidIndex(I) && VortexWaveMaterials[I])
        {
            VortexWaveMaterials[I]->SetScalarParameterValue(TEXT("Opacity"), FMath::Pow(1.f - U, 1.15f));
        }
    }
    if (VortexFlash.bActive)
    {
        VortexFlash.Age += SafeDelta;
        if (VortexFlash.Age >= VortexFlash.Duration || !VortexFlashLight)
        {
            VortexFlash.bActive = false;
            if (VortexFlashLight)
            {
                VortexFlashLight->SetIntensity(0.f);
                VortexFlashLight->SetVisibility(false);
            }
        }
        else
        {
            const float TailFade = FMath::Clamp((VortexFlash.Duration - VortexFlash.Age) / 0.06f, 0.f, 1.f);
            const float Intensity = VortexFlash.PeakIntensity * FMath::Exp(-VortexFlash.Age * 15.f) * TailFade;
            VortexFlashLight->SetIntensity(Intensity);
            VortexFlashLight->SetVisibility(Intensity > 120.f);
        }
    }

    // 3. Batch update single-draw-call DustISM (ground fan wake + bash puff + knockback skid wake).
    if (DustISM)
    {
        bool bAnyDust = false;
        for (int32 I = 0; I < DustCapacity; ++I)
        {
            FDustParticle& P = DustParticles[I];
            if (!P.bActive) continue;
            P.Age += SafeDelta;
            const float ActiveAge = P.Age - P.Delay;
            if (ActiveAge < 0.f)
            {
                bAnyDust = true;
                DustTransforms[I].SetScale3D(FVector::ZeroVector);
                continue;
            }
            if (ActiveAge >= P.Life)
            {
                P.bActive = false;
                DustTransforms[I].SetScale3D(FVector::ZeroVector);
                continue;
            }
            bAnyDust = true;
            const float N = FMath::Clamp(ActiveAge / P.Life, 0.f, 1.f);
            const float Damping = FMath::Exp(-P.Drag * ActiveAge);
            const float Travel = (1.f - Damping) / FMath::Max(0.1f, P.Drag);
            const FVector Pos = P.Position + P.Velocity * Travel;
            const FVector Facing = Eye.IsZero() ? FVector::UpVector : (Eye - Pos).GetSafeNormal(SMALL_NUMBER, FVector::UpVector);
            const FQuat Rot = FRotationMatrix::MakeFromZY(Facing, FVector::UpVector).ToQuat();
            const float Spread = 1.f - FMath::Exp(-ActiveAge * 4.5f);
            const float Size = FMath::Lerp(P.StartSize, P.EndSize, Spread);
            DustTransforms[I] = FTransform(Rot, Pos, FVector(Size / 100.f, (Size * P.VerticalAspect) / 100.f, 1.f));

            const float NearFade = Eye.IsZero() ? 1.f : FMath::SmoothStep(38.f, 105.f, static_cast<float>(FVector::Dist(Eye, Pos)));
            const float Fade = FMath::SmoothStep(0.f, 0.10f, N) * (1.f - FMath::SmoothStep(0.28f, 1.f, N)) * NearFade * P.Opacity;
            const float Data[3] = { Fade, P.Seed, N };
            DustISM->SetCustomData(I, MakeArrayView(Data, 3), false);
        }
        if (bAnyDust)
        {
            DustISM->SetVisibility(true);
            DustISM->BatchUpdateInstancesTransforms(0, DustTransforms, false, true, true);
        }
        else if (DustISM->IsVisible())
        {
            DustISM->BatchUpdateInstancesTransforms(0, DustTransforms, false, true, true);
            DustISM->SetVisibility(false);
        }
    }

    // 4. Batch update single-draw-call DebrisISM (stone/wood world-impact chips).
    if (DebrisISM)
    {
        bool bAnyDebris = false;
        for (int32 I = 0; I < DebrisCapacity; ++I)
        {
            FDebrisParticle& D = DebrisParticles[I];
            if (!D.bActive) continue;
            D.Age += SafeDelta;
            if (D.Age >= D.Life)
            {
                D.bActive = false;
                DebrisTransforms[I].SetScale3D(FVector::ZeroVector);
                continue;
            }
            bAnyDebris = true;
            const float T = D.Age;
            FVector Pos = D.Position + D.Velocity * T;
            Pos.Z = FMath::Max(D.FloorZ, static_cast<float>(Pos.Z) - 490.f * T * T);
            const float Fade = 1.f - FMath::SmoothStep(D.Life * 0.68f, D.Life, T);
            const FQuat Rot = FQuat(D.SpinAxis, D.SpinSpeed * T) * D.BaseRotation;
            DebrisTransforms[I] = FTransform(Rot, Pos, FVector(D.Size * Fade));
        }
        if (bAnyDebris)
        {
            DebrisISM->SetVisibility(true);
            DebrisISM->BatchUpdateInstancesTransforms(0, DebrisTransforms, false, true, true);
        }
        else if (DebrisISM->IsVisible())
        {
            DebrisISM->BatchUpdateInstancesTransforms(0, DebrisTransforms, false, true, true);
            DebrisISM->SetVisibility(false);
        }
    }

    RefreshActiveCount();
}

TStatId UShieldImpactFXSubsystem::GetStatId() const
{
    RETURN_QUICK_DECLARE_CYCLE_STAT(ShieldImpactFX, STATGROUP_Tickables);
}

void UShieldImpactFXSubsystem::Deinitialize()
{
    for (const auto& Comp : FanArcMeshes) if (Comp) Comp->DestroyComponent();
    for (const auto& Comp : DomeMeshes) if (Comp) Comp->DestroyComponent();
    for (const auto& Comp : ChargeWakeMeshes) if (Comp) Comp->DestroyComponent();
    for (const auto& Comp : VortexWaveMeshes) if (Comp) Comp->DestroyComponent();
    if (VortexFlashLight) VortexFlashLight->DestroyComponent();
    if (DustISM) DustISM->DestroyComponent();
    if (DebrisISM) DebrisISM->DestroyComponent();
    FanArcMeshes.Reset();
    FanArcMaterials.Reset();
    DomeMeshes.Reset();
    DomeMaterials.Reset();
    ChargeWakeMeshes.Reset();
    ChargeWakeMaterials.Reset();
    VortexWaveMeshes.Reset();
    VortexWaveMaterials.Reset();
    VortexFlashLight = nullptr;
    VortexFlash.bActive = false;
    DustISM = nullptr;
    DebrisISM = nullptr;
    DustTransforms.Reset();
    DebrisTransforms.Reset();
    ActiveCount = 0;
    bPoolsReady = false;
    if (AssetLoad)
    {
        AssetLoad->CancelHandle();
        AssetLoad.Reset();
    }
    Super::Deinitialize();
}
