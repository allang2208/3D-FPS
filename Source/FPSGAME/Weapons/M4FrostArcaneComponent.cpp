#include "M4FrostArcaneComponent.h"
#include "M4FrostArcane.h"
#include "GunsmithSystem.h"
#include "../FPSGAMECharacter.h"
#include "../Characters/FPSPlayerBodyComponent.h"
#include "../Monsters/FPSCombatHealthComponent.h"
#include "../UI/ColdSteelInventoryTypes.h"
#include "../UI/ColdSteelStatusModel.h"
#include "Camera/CameraComponent.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/GameInstance.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "NiagaraComponent.h"
#include "NiagaraSystem.h"

namespace
{
constexpr int32 MaxFrostFluidWisps1P = 16;
constexpr int32 MaxFrostFluidWisps3PNear = 8;
constexpr int32 MaxFrostFluidWisps3PFar = 4;
constexpr float Mist3PNearDistCM = 1000.f;
constexpr float Mist3PCullDistCM = 2000.f;
constexpr int32 MistCustomDataFloats = 4; // [0]=Age01, [1]=Opacity, [2]=CoreGlow, [3]=PhaseAndFlip

FQuat BuildUprightBillboardQuat(const FVector& Pos, const FVector& CamLoc, float RollDeg)
{
    // Local +Z faces camera, local +Y aligns with camera-plane Up so 6-Way Top (+Z) / Bottom (-Z)
    // stay physically upright (bottom catches glowing blue cryo-core, top catches sky!).
    const FVector AxisZ = (CamLoc - Pos).GetSafeNormal();
    if (AxisZ.IsNearlyZero())
        return FQuat::Identity;
    FVector AxisX = FVector::CrossProduct(FVector::UpVector, AxisZ).GetSafeNormal();
    if (AxisX.IsNearlyZero())
        AxisX = FVector::RightVector;
    const FVector AxisY = FVector::CrossProduct(AxisZ, AxisX).GetSafeNormal();
    FMatrix M = FMatrix::Identity;
    M.SetAxes(&AxisX, &AxisY, &AxisZ);
    const FQuat BaseQ = M.ToQuat();
    return BaseQ * FQuat(FVector::ZAxisVector, FMath::DegreesToRadians(RollDeg));
}
}

UM4FrostArcaneComponent::UM4FrostArcaneComponent()
{
    PrimaryComponentTick.bCanEverTick = true;
    PrimaryComponentTick.bStartWithTickEnabled = false;
    PrimaryComponentTick.TickGroup = TG_PostUpdateWork;
}

void UM4FrostArcaneComponent::Configure(const UColdSteelStatusModel* InProfile)
{
    if (GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer())
    {
        SetComponentTickEnabled(false);
        return;
    }

    const FColdSteelItem* Item = InProfile && !InProfile->ActiveProductionTool() ? InProfile->ActiveFirearm() : nullptr;
    const UGunsmithSystem* Gunsmith = InProfile && InProfile->GetGameInstance()
        ? InProfile->GetGameInstance()->GetSubsystem<UGunsmithSystem>() : nullptr;

    const bool bNowEquipped = Item && M4FrostArcane::InstalledOnItem(*Item, Gunsmith);
    if (bNowEquipped != bLocalEquipped)
    {
        bLocalEquipped = bNowEquipped;
        FrostSurge = 0.f;
        SurgeCooldown = 0.f;
        bHasLastVentRoot = false;
        SmoothedRifleVel = FVector::ZeroVector;
        FirstPersonMIDs = FM4FrostMeshMIDSet();
        ThirdPersonMIDs.Reset();
        CachedWorldMeshes.Reset();
        bWorldMeshesDirty = true;
        if (bLocalEquipped)
        {
            if (bUseMuzzleSmokeCryoVFX) PrewarmCryoSmokeNiagara();
            else PrewarmMistISM();
        }
        else
            HideAllMist();
    }

    if (bLocalEquipped)
    {
        SetComponentTickInterval(0.f);
        SetComponentTickEnabled(true);
    }
}

void UM4FrostArcaneComponent::NotifyShot()
{
    if (GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer())
        return;
    FrostSurge = FMath::Min(1.f, FrostSurge + 0.26f);
    SurgeCooldown = 0.45f;
    MistSpawnAccum += 0.20f;
    SetComponentTickEnabled(true);
}

void UM4FrostArcaneComponent::NotifyWorldWeaponChanged()
{
    if (GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer())
    {
        SetComponentTickEnabled(false);
        return;
    }
    FirstPersonMIDs = FM4FrostMeshMIDSet();
    ThirdPersonMIDs.Reset();
    CachedWorldMeshes.Reset();
    bWorldMeshesDirty = true;
    bHasLastVentRoot = false;
    RefreshCachedWorldMeshes();

    const auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
    const bool bLocal1P = Char && Char->IsLocallyControlled() && M4FrostArcane::InstalledOn(Char->AKMViewmodel);
    const bool bAnyFrost = bLocal1P || bLocalEquipped || !CachedWorldMeshes.IsEmpty();
    if (bAnyFrost)
    {
        if (bUseMuzzleSmokeCryoVFX) PrewarmCryoSmokeNiagara();
        else PrewarmMistISM();
        SetComponentTickInterval(0.f);
        SetComponentTickEnabled(true);
    }
    else
    {
        HideAllMist();
        SetComponentTickEnabled(false);
    }
}

void UM4FrostArcaneComponent::HandleOwnerDeath()
{
    FrostSurge = 0.f;
    SurgeCooldown = 0.f;
    bHasLastVentRoot = false;
    HideAllMist();
    SetComponentTickEnabled(false);
}

void UM4FrostArcaneComponent::RefreshCachedWorldMeshes()
{
    CachedWorldMeshes.Reset();
    bWorldMeshesDirty = false;
    auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
    if (!Char || !Char->GetRootComponent())
        return;
    TArray<USceneComponent*> Children;
    Char->GetRootComponent()->GetChildrenComponents(true, Children);
    for (USceneComponent* Child : Children)
    {
        auto* Skel = Cast<USkeletalMeshComponent>(Child);
        if (Skel && Skel != Char->AKMViewmodel && M4FrostArcane::InstalledOn(Skel))
            CachedWorldMeshes.Add(Skel);
    }
    if (const UWorld* W = GetWorld())
        NextWorldMeshScanTime = static_cast<float>(W->GetTimeSeconds()) + 1.0f;
}

void UM4FrostArcaneComponent::PushParametersToMesh(USkeletalMeshComponent* Mesh, FM4FrostMeshMIDSet& Cache, float Surge)
{
    if (!IsValid(Mesh) || !M4FrostArcane::InstalledOn(Mesh))
        return;

    bool bFreshCache = false;
    const bool bCacheDetached = Cache.Mesh.Get() != Mesh
        || !IsValid(Cache.Handguard) || Mesh->GetMaterial(2) != Cache.Handguard
        || !IsValid(Cache.Body)      || Mesh->GetMaterial(3) != Cache.Body
        || !IsValid(Cache.Crystal)   || Mesh->GetMaterial(8) != Cache.Crystal
        || !IsValid(Cache.Emissive)  || Mesh->GetMaterial(9) != Cache.Emissive;

    if (bCacheDetached)
    {
        Cache = FM4FrostMeshMIDSet();
        Cache.Mesh = Mesh;
        auto EnsureMID = [&](int32 SlotIdx) -> UMaterialInstanceDynamic*
        {
            UMaterialInterface* Cur = Mesh->GetMaterial(SlotIdx);
            if (!Cur)
                return nullptr;
            if (auto* Existing = Cast<UMaterialInstanceDynamic>(Cur))
                return Existing;
            return Mesh->CreateDynamicMaterialInstance(SlotIdx, Cur);
        };
        Cache.Handguard = EnsureMID(2);
        Cache.Body      = EnsureMID(3);
        Cache.Crystal   = EnsureMID(8);
        Cache.Emissive  = EnsureMID(9);
        bFreshCache = true;
    }

    if (!bFreshCache && FMath::Abs(Surge - Cache.LastSurge) <= 1e-3f)
        return;

    if (Cache.Handguard) Cache.Handguard->SetScalarParameterValue(TEXT("FrostSurge"), Surge);
    if (Cache.Body)      Cache.Body->SetScalarParameterValue(TEXT("FrostSurge"), Surge);
    if (Cache.Crystal)   Cache.Crystal->SetScalarParameterValue(TEXT("FrostSurge"), Surge);
    if (Cache.Emissive)  Cache.Emissive->SetScalarParameterValue(TEXT("FrostSurge"), Surge);
    Cache.LastSurge = Surge;
}

void UM4FrostArcaneComponent::PrewarmCryoSmokeNiagara()
{
    if (GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer() || !GetOwner())
        return;

    if (!CryoSmokeSystem)
        CryoSmokeSystem = Cast<UNiagaraSystem>(FSoftObjectPath(M4FrostArcane::CryoSmokeStreamNiagaraPath).ResolveObject());
    if (!CryoSmokeSystem)
        CryoSmokeSystem = LoadObject<UNiagaraSystem>(nullptr, M4FrostArcane::CryoSmokeStreamNiagaraPath);
    if (!CryoSmokeSystem)
        return;

    constexpr int32 DesiredVentCount = 4;
    if (CryoSmokeVents.Num() == DesiredVentCount)
    {
        bool bAllValid = true;
        for (const TObjectPtr<UNiagaraComponent>& NC : CryoSmokeVents)
            if (!IsValid(NC)) { bAllValid = false; break; }
        if (bAllValid)
            return;
    }

    HideCryoSmokeNiagara();
    for (TObjectPtr<UNiagaraComponent>& Old : CryoSmokeVents)
        if (IsValid(Old)) Old->DestroyComponent();
    CryoSmokeVents.Reset();

    static const TCHAR* VentNames[DesiredVentCount] = {
        TEXT("M4FrostCryoSmokeLowerFront"),
        TEXT("M4FrostCryoSmokeLowerMidL"),
        TEXT("M4FrostCryoSmokeLowerMidR"),
        TEXT("M4FrostCryoSmokeLowerReceiver"),
    };
    for (int32 I = 0; I < DesiredVentCount; ++I)
    {
        UNiagaraComponent* NC = NewObject<UNiagaraComponent>(GetOwner(), VentNames[I]);
        GetOwner()->AddInstanceComponent(NC);
        NC->SetAutoActivate(false);
        NC->SetAutoDestroy(false);
        NC->SetTickBehavior(ENiagaraTickBehavior::ForceTickLast);
        NC->SetAsset(CryoSmokeSystem);
        NC->SetCastShadow(false);
        NC->bReceivesDecals = false;
        NC->bVisibleInRayTracing = false;
        NC->bAffectDynamicIndirectLighting = false;
        NC->bAffectDistanceFieldLighting = false;
        NC->SetCanEverAffectNavigation(false);
        NC->SetCullDistance(Mist3PCullDistCM + 200.f);
        NC->RegisterComponent();
        NC->SetVariableFloat(TEXT("User.SpawnRate"), 0.f);
        CryoSmokeVents.Add(NC);
    }
    bCryoSmokeActive = false;
}

void UM4FrostArcaneComponent::TickCryoSmokeNiagara(USkeletalMeshComponent* HostMesh, bool bVisible, bool bFirstPerson, float DistanceFade)
{
    if (!bVisible || !IsValid(HostMesh) || DistanceFade <= 0.01f || !HostMesh->DoesSocketExist(TEXT("WPN_root")))
    {
        HideCryoSmokeNiagara();
        return;
    }

    constexpr int32 VentCount = 4;
    if (CryoSmokeVents.Num() < VentCount)
        PrewarmCryoSmokeNiagara();
    if (CryoSmokeVents.Num() < VentCount)
        return;

    const auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
    const bool bAiming = Char && Char->IsLocallyControlled() && Char->IsAiming();
    // V4.2 spawns strictly along the lower belly & cascades downward, so ADS stays crystal clear with light dim.
    const float AdsDim = bAiming ? 0.48f : 1.0f;
    const float SightProtection = bAiming ? 0.94f : 0.28f;
    const float TimeSec = GetWorld() ? static_cast<float>(GetWorld()->GetTimeSeconds()) : 0.f;

    const FTransform RootTM = HostMesh->GetSocketTransform(TEXT("WPN_root"));
    const EFirstPersonPrimitiveType DesiredFP = bFirstPerson ? EFirstPersonPrimitiveType::FirstPerson : EFirstPersonPrimitiveType::None;

    // 4 closely spaced lower-half gun-body vents (WPN_root local metres: +Y=muzzle, +X=left, +Z=up; barrel axis Z=0.072m):
    // All origins sit on the LOWER handguard belly & lower receiver gills (Z=0.036..0.051m) and jet strictly DOWNWARD/OUTWARD!
    static const FVector VentLocals[VentCount] = {
        FVector( 0.000f, 0.328f, 0.048f), // Front under-handguard belly
        FVector( 0.019f, 0.254f, 0.051f), // Mid-front lower-left louver
        FVector(-0.019f, 0.184f, 0.051f), // Mid-rear lower-right louver
        FVector( 0.000f, 0.112f, 0.036f), // Lower receiver / magwell cryo gills
    };
    static const FVector VentDirs[VentCount] = {
        FVector( 0.22f,  0.16f, -0.96f),
        FVector( 0.56f,  0.04f, -0.83f),
        FVector(-0.56f, -0.04f, -0.83f),
        FVector( 0.14f, -0.14f, -0.98f),
    };

    // Velocity-compensated continuous-sheet emission: ramps spawn density smoothly with movement speed so sprinting/strafing
    // weaves one continuous gossamer veil with ZERO separated puffs/balls, while keeping optical thickness evenly thin!
    const float MoveSpeedCM = FMath::Min(SmoothedRifleVel.Size(), 420.f);
    const float MoveRateBoost = bFirstPerson ? (MoveSpeedCM * 0.048f) : (MoveSpeedCM * 0.018f);
    const float BaseRate = bFirstPerson
        ? (FMath::Lerp(11.5f, 18.0f, FrostSurge) + MoveRateBoost)
        : (DistanceFade > 0.65f
            ? (FMath::Lerp(6.5f, 10.5f, FrostSurge) + MoveRateBoost)
            : (FMath::Lerp(3.2f, 5.5f, FrostSurge) + MoveRateBoost * 0.5f));

    const float SmokeScale = (bFirstPerson ? 0.22f : 0.27f) * (1.0f + 0.18f * FrostSurge);
    const float ForwardSpeed = 24.0f + 18.0f * FrostSurge;
    // Thin translucent sheet opacity normalized against movement rate boost so wisps stay airy & silky
    const float MoveDensityNorm = 1.0f / (1.0f + MoveSpeedCM * 0.0017f);
    const float Opacity = FMath::Lerp(0.13f, 0.20f, FrostSurge) * AdsDim * DistanceFade * MoveDensityNorm;

    // Exact 1:1 match to M4 Frost Arcane gun body ice-cyan glow (louvers, diamond core & top seam)!
    const FLinearColor CryoColor(
        FMath::Lerp(0.28f, 0.42f, FrostSurge),
        FMath::Lerp(0.84f, 0.93f, FrostSurge),
        1.00f,
        Opacity);

    // Carry horizontal rifle velocity smoothly so moving weaves a continuous flowing sheet,
    // while strictly clamping CarryVel.Z <= 0 so upward jump/aim never lifts mist into the sightline!
    FVector CarryVel = SmoothedRifleVel * 0.58f;
    CarryVel.Z = FMath::Min(CarryVel.Z, 0.f);

    for (int32 I = 0; I < VentCount; ++I)
    {
        UNiagaraComponent* NC = CryoSmokeVents[I];
        if (!IsValid(NC)) continue;

        // 3P remote peers run only 2 lower vents (indices 0 & 2) for ultra-lean multiplayer GPU budget
        const bool bVentEnabled = bFirstPerson || (I == 0 || I == 2);
        if (!bVentEnabled)
        {
            NC->SetVariableFloat(TEXT("User.SpawnRate"), 0.f);
            if (NC->IsActive())
                NC->Deactivate();
            continue;
        }

        if (NC->FirstPersonPrimitiveType != DesiredFP)
            NC->SetFirstPersonPrimitiveType(DesiredFP);

        // Micro-sweep along the lower handguard/receiver spine (+-2.4 cm) so frames never stack on fixed dots
        const float SweepPhase = TimeSec * 19.0f + static_cast<float>(I) * 1.71f;
        FVector LocalPos = VentLocals[I];
        LocalPos.Y += FMath::Sin(SweepPhase) * 0.024f;

        const FVector WorldPos = RootTM.TransformPosition(LocalPos);
        const FVector WorldDir = RootTM.GetRotation().RotateVector(VentDirs[I]).GetSafeNormal();
        NC->SetWorldLocationAndRotation(WorldPos, WorldDir.Rotation());

        // Fast natural outward billowing + decisive downward cascade (-18.5 cm/s Z)
        const float SwirlPhase = TimeSec * 1.65f + static_cast<float>(I) * 1.57f;
        const FVector Drift = CarryVel
            + FVector(FMath::Sin(SwirlPhase) * 10.5f, FMath::Cos(SwirlPhase * 0.87f) * 10.5f, -18.5f);

        NC->SetVariableFloat(TEXT("User.SpawnRate"), BaseRate);
        NC->SetVariableFloat(TEXT("User.SmokeScale"), SmokeScale);
        NC->SetVariableFloat(TEXT("User.SmokeForwardSpeed"), ForwardSpeed);
        NC->SetVariableFloat(TEXT("User.SmokeSpreadScale"), 2.95f);
        NC->SetVariableFloat(TEXT("User.SmokeTailBlend"), 0.65f);
        NC->SetVariableFloat(TEXT("User.SightProtection"), SightProtection);
        NC->SetVariableVec3(TEXT("User.SmokeDrift"), Drift);
        NC->SetVariableLinearColor(TEXT("User.Smoke Color"), CryoColor);

        if (!NC->IsActive())
            NC->Activate(false);
    }
    bCryoSmokeActive = true;
}

void UM4FrostArcaneComponent::HideCryoSmokeNiagara()
{
    if (!bCryoSmokeActive && CryoSmokeVents.IsEmpty())
        return;
    for (TObjectPtr<UNiagaraComponent>& NC : CryoSmokeVents)
    {
        if (IsValid(NC))
        {
            NC->SetVariableFloat(TEXT("User.SpawnRate"), 0.f);
            if (NC->IsActive())
                NC->Deactivate();
        }
    }
    bCryoSmokeActive = false;
}

void UM4FrostArcaneComponent::PrewarmMistISM()
{
    if (GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer() || !GetOwner() || IsValid(MistISM))
        return;

    if (!MistCardMesh)
        MistCardMesh = Cast<UStaticMesh>(FSoftObjectPath(M4FrostArcane::MistCardMeshPath).ResolveObject());
    if (!MistCardMesh)
        MistCardMesh = LoadObject<UStaticMesh>(nullptr, M4FrostArcane::MistCardMeshPath);
    if (!MistCardMesh)
        MistCardMesh = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Plane.Plane"));

    if (!MistBaseMaterial)
        MistBaseMaterial = Cast<UMaterialInterface>(FSoftObjectPath(M4FrostArcane::VentMistMaterialPath).ResolveObject());
    if (!MistBaseMaterial)
        MistBaseMaterial = LoadObject<UMaterialInterface>(nullptr, M4FrostArcane::VentMistMaterialPath);

    if (!MistCardMesh || !MistBaseMaterial)
        return;

    MistISM = NewObject<UInstancedStaticMeshComponent>(GetOwner(), TEXT("M4FrostCryoMistISM"));
    GetOwner()->AddInstanceComponent(MistISM);
    MistISM->SetMobility(EComponentMobility::Movable);
    MistISM->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    MistISM->SetGenerateOverlapEvents(false);
    MistISM->SetCastShadow(false);
    MistISM->bCastDynamicShadow = false;
    MistISM->bReceivesDecals = false;
    MistISM->bVisibleInRayTracing = false;
    MistISM->bAffectDynamicIndirectLighting = false;
    MistISM->bAffectDistanceFieldLighting = false;
    MistISM->SetCanEverAffectNavigation(false);
    MistISM->SetCullDistance(Mist3PCullDistCM + 200.f);
    MistISM->SetStaticMesh(MistCardMesh);
    MistISM->NumCustomDataFloats = MistCustomDataFloats;
    MistISM->SetBoundsScale(6.0f); // Keeps world-space drifting wisps visible around rifle without per-frame bounds thrash
    MistISM->SetVisibility(false, false);
    MistISM->RegisterComponent();

    MistSharedMID = UMaterialInstanceDynamic::Create(MistBaseMaterial, MistISM);
    if (MistSharedMID)
    {
        MistSharedMID->SetScalarParameterValue(TEXT("FrostSurge"), 0.f);
        MistSharedMID->SetScalarParameterValue(TEXT("AmbientScale"), 1.65f);
        MistSharedMID->SetVectorParameterValue(TEXT("VaporTint"), FLinearColor(0.94f, 0.97f, 1.00f));
        MistISM->SetMaterial(0, MistSharedMID);
    }

    // Preallocate fixed 16 instances once at zero scale so runtime has ZERO AddInstance / RemoveInstance churn!
    MistWisps.SetNum(MaxFrostFluidWisps1P);
    const FTransform ZeroTM(FQuat::Identity, FVector::ZeroVector, FVector::ZeroVector);
    for (int32 I = 0; I < MaxFrostFluidWisps1P; ++I)
    {
        MistISM->AddInstance(ZeroTM, /*bWorldSpace=*/true);
        MistISM->SetCustomDataValue(I, 0, 0.f, false);
        MistISM->SetCustomDataValue(I, 1, 0.f, false);
        MistISM->SetCustomDataValue(I, 2, 0.f, false);
        MistISM->SetCustomDataValue(I, 3, 0.f, false);
        MistWisps[I].bActive = false;
    }
    MistISM->MarkRenderStateDirty();
    bMistVisible = false;
    LastPublishedMistSurge = -1.f;
}

void UM4FrostArcaneComponent::SpawnVentMistWisp(USkeletalMeshComponent* HostMesh, bool bFirstPerson, float Surge, int32 ActiveBudget)
{
    if (!IsValid(HostMesh) || !GetWorld() || !HostMesh->DoesSocketExist(TEXT("WPN_root")))
        return;
    if (!IsValid(MistISM))
        PrewarmMistISM();
    if (!IsValid(MistISM) || MistWisps.IsEmpty())
        return;

    const int32 Limit = FMath::Clamp(ActiveBudget, 1, MistWisps.Num());
    int32 SlotIdx = INDEX_NONE;
    for (int32 I = 0; I < Limit; ++I)
    {
        if (!MistWisps[I].bActive)
        {
            SlotIdx = I;
            break;
        }
    }
    if (SlotIdx == INDEX_NONE)
        return;

    const FTransform RootTM = HostMesh->GetSocketTransform(TEXT("WPN_root"));
    const float SideSign = FMath::RandBool() ? -1.f : 1.f;
    // Emit photoreal liquid-nitrogen vapor from 5 upper louvers (50%), 4 glowing cryo-core side windows (35%),
    // and 3 rear-shoulder micro-vents / magwell gills (15%).
    // WPN_root local metres (100x scale): +Y = muzzle, -Y = stock, +X = left, -X = right, +Z = up.
    const float Pick = FMath::FRand();
    FVector VentLocal;
    FVector EscapeDirLocal;
    if (Pick < 0.50f)
    {
        const int32 VIdx = FMath::RandHelper(5);
        VentLocal = FVector(
            -0.00004f + SideSign * 0.0175f,
            0.208f + static_cast<float>(VIdx) * 0.0292f + FMath::FRandRange(-0.004f, 0.004f),
            0.0935f);
        EscapeDirLocal = FVector(SideSign * 0.38f, FMath::FRandRange(-0.10f, 0.14f), 0.92f).GetSafeNormal();
    }
    else if (Pick < 0.85f)
    {
        const int32 VIdx = FMath::RandHelper(4);
        VentLocal = FVector(
            -0.00004f + SideSign * 0.0218f,
            0.208f + static_cast<float>(VIdx) * 0.0245f + FMath::FRandRange(-0.003f, 0.003f),
            0.0725f);
        EscapeDirLocal = FVector(SideSign * 0.86f, FMath::FRandRange(-0.12f, 0.12f), 0.42f).GetSafeNormal();
    }
    else
    {
        const int32 VIdx = FMath::RandHelper(3);
        const float YBase = SideSign > 0.f ? -0.0080f : -0.0040f;
        const float ZBase = SideSign > 0.f ? 0.0755f : 0.0835f;
        VentLocal = FVector(-0.00004f + SideSign * 0.0195f, YBase + static_cast<float>(VIdx) * 0.0068f, ZBase);
        EscapeDirLocal = FVector(SideSign * 0.72f, -0.20f, 0.65f).GetSafeNormal();
    }

    const FVector WorldOrigin = RootTM.TransformPosition(VentLocal);
    const FVector EscapeWorld = RootTM.GetRotation().RotateVector(EscapeDirLocal).GetSafeNormal();

    FM4FrostFluidWisp& W = MistWisps[SlotIdx];
    W.VentOrigin = WorldOrigin;
    W.Position = WorldOrigin + EscapeWorld * FMath::FRandRange(0.4f, 1.4f);
    // Gentle pressurized cryo escape velocity + rifle-velocity inertia carry (cool vapor trails naturally when moving!)
    const float EscapeSpd = FMath::FRandRange(9.5f, 16.5f) * (1.0f + 0.55f * Surge);
    W.Velocity = EscapeWorld * EscapeSpd + FMath::VRand() * 2.2f + SmoothedRifleVel * 0.28f;
    W.Age = 0.f;
    W.Lifetime = FMath::FRandRange(0.95f, 1.48f);
    // Crisp, wispy physical scale (3.8..5.6 cm expanding gently to 10.5..15.2 cm like real dry-ice vapor)
    W.StartScale = FMath::FRandRange(3.8f, 5.6f) * (bFirstPerson ? 1.0f : 1.18f) * (0.95f + 0.25f * Surge);
    W.EndScale = W.StartScale * FMath::FRandRange(2.35f, 2.95f);
    W.Roll = FMath::FRandRange(-18.f, 18.f); // Kept near upright so 6-Way Top/Bottom stays physically accurate!
    W.RollSpeed = FMath::FRandRange(-10.f, 10.f);
    const float Phase = FMath::FRandRange(0.02f, 0.88f);
    W.PhaseAndFlip = FMath::RandBool() ? Phase : -Phase; // Negative flips U horizontally for zero repetition!
    W.PeakOpacity = FMath::FRandRange(0.56f, 0.74f) * (0.92f + 0.24f * Surge);
    W.bActive = true;
}

void UM4FrostArcaneComponent::TickVentMist(float DeltaTime, bool bVisible, bool bFirstPerson, float DistanceFade)
{
    if (!IsValid(MistISM))
        return;

    const auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
    const float AdsDim = (Char && Char->IsLocallyControlled() && Char->IsAiming()) ? 0.18f : 1.f;

    FVector CamLoc = FVector::ZeroVector;
    if (Char && Char->IsLocallyControlled() && Char->FirstPersonCamera)
        CamLoc = Char->FirstPersonCamera->GetComponentLocation();
    else if (const APlayerCameraManager* CM = UGameplayStatics::GetPlayerCameraManager(this, 0))
        CamLoc = CM->GetCameraLocation();

    const EFirstPersonPrimitiveType DesiredFP = bFirstPerson ? EFirstPersonPrimitiveType::FirstPerson : EFirstPersonPrimitiveType::None;
    if (MistISM->FirstPersonPrimitiveType != DesiredFP)
        MistISM->SetFirstPersonPrimitiveType(DesiredFP);

    if (MistSharedMID && FMath::Abs(FrostSurge - LastPublishedMistSurge) > 1e-3f)
    {
        MistSharedMID->SetScalarParameterValue(TEXT("FrostSurge"), FrostSurge);
        LastPublishedMistSurge = FrostSurge;
    }

    int32 ActiveCount = 0;
    const FTransform ZeroTM(FQuat::Identity, FVector::ZeroVector, FVector::ZeroVector);
    const float TimeSec = GetWorld() ? static_cast<float>(GetWorld()->GetTimeSeconds()) : 0.f;

    for (int32 I = 0; I < MistWisps.Num(); ++I)
    {
        FM4FrostFluidWisp& W = MistWisps[I];
        if (!W.bActive)
            continue;

        W.Age += DeltaTime;
        if (!bVisible || DistanceFade <= 0.01f || W.Age >= W.Lifetime)
        {
            W.bActive = false;
            MistISM->UpdateInstanceTransform(I, ZeroTM, /*bWorldSpace=*/true, /*bMarkRenderStateDirty=*/false, /*bTeleport=*/true);
            MistISM->SetCustomDataValue(I, 1, 0.f, false);
            continue;
        }

        const float T = FMath::Clamp(W.Age / W.Lifetime, 0.f, 1.f);
        // Real liquid-nitrogen / dry-ice aerodynamics:
        //   * Rapid aerodynamic drag damps the initial vent escape velocity
        //   * Gentle negative buoyancy (-11.5 cm/s^2) causes cooled vapor to curl & softly spill/sink like real dry ice!
        //   * Subtle low-frequency curl turbulence prevents stiff straight-line paths
        const float CurlAng = TimeSec * 2.4f + static_cast<float>(I) * 1.73f;
        const FVector CurlAccel(FMath::Sin(CurlAng) * 7.5f, FMath::Cos(CurlAng * 0.87f) * 7.5f, -11.5f);
        W.Velocity += CurlAccel * DeltaTime;
        W.Velocity *= FMath::Exp(-2.35f * DeltaTime);
        W.Position += W.Velocity * DeltaTime;
        W.Roll = FMath::Clamp(W.Roll + W.RollSpeed * DeltaTime, -26.f, 26.f);

        const float SzMeters = FMath::Lerp(W.StartScale, W.EndScale, FMath::Pow(T, 0.72f)) * 0.01f;
        const float BirthFade = FMath::SmoothStep(0.f, 0.14f, T);
        const float DissolveFade = 1.f - FMath::SmoothStep(0.62f, 1.0f, T);
        const float Opacity = W.PeakOpacity * AdsDim * DistanceFade * BirthFade * DissolveFade;

        // Physical cryo-core under-lighting falloff: strong electric blue right at the glowing vent mouth (< 8 cm),
        // smoothly transitioning into photoreal cold-white liquid-nitrogen vapor as it curls away!
        const float DistFromVent = FVector::Dist(W.Position, W.VentOrigin);
        const float Proximity = FMath::Clamp(1.f - DistFromVent / 12.5f, 0.f, 1.f);
        const float CoreGlow = Proximity * Proximity * (1.f - T * 0.55f);

        const FQuat RotQ = BuildUprightBillboardQuat(W.Position, CamLoc, W.Roll);
        const FTransform TM(RotQ, W.Position, FVector(SzMeters));

        MistISM->UpdateInstanceTransform(I, TM, /*bWorldSpace=*/true, /*bMarkRenderStateDirty=*/false, /*bTeleport=*/true);
        MistISM->SetCustomDataValue(I, 0, T, false);
        MistISM->SetCustomDataValue(I, 1, Opacity, false);
        MistISM->SetCustomDataValue(I, 2, CoreGlow, false);
        MistISM->SetCustomDataValue(I, 3, W.PhaseAndFlip, false);
        ++ActiveCount;
    }

    if (ActiveCount > 0)
    {
        if (!bMistVisible)
        {
            MistISM->SetVisibility(true, false);
            bMistVisible = true;
        }
        MistISM->MarkRenderStateDirty();
    }
    else if (bMistVisible)
    {
        MistISM->MarkRenderStateDirty();
        MistISM->SetVisibility(false, false);
        bMistVisible = false;
    }
}

void UM4FrostArcaneComponent::HideAllMist()
{
    HideCryoSmokeNiagara();
    if (!IsValid(MistISM))
        return;

    const FTransform ZeroTM(FQuat::Identity, FVector::ZeroVector, FVector::ZeroVector);
    for (int32 I = 0; I < MistWisps.Num(); ++I)
    {
        MistWisps[I].bActive = false;
        MistISM->UpdateInstanceTransform(I, ZeroTM, true, false, true);
        MistISM->SetCustomDataValue(I, 1, 0.f, false);
    }
    MistISM->MarkRenderStateDirty();
    MistISM->SetVisibility(false, false);
    bMistVisible = false;
}

void UM4FrostArcaneComponent::TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction)
{
    Super::TickComponent(DeltaTime, TickType, ThisTickFunction);

    if (GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer())
    {
        SetComponentTickEnabled(false);
        return;
    }

    if (!CachedHealth.IsValid() && GetOwner())
        CachedHealth = GetOwner()->FindComponentByClass<UFPSCombatHealthComponent>();
    const auto* Health = CachedHealth.Get();
    if (Health && Health->IsDead())
    {
        HandleOwnerDeath();
        return;
    }

    if (SurgeCooldown > 0.f)
        SurgeCooldown = FMath::Max(0.f, SurgeCooldown - DeltaTime);
    else
        FrostSurge = FMath::Max(0.f, FrostSurge - DeltaTime * 0.42f);

    auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
    USkeletalMeshComponent* MistHost = nullptr;
    bool bMist1P = false;
    bool bAnyActive = false;

    if (Char && Char->IsLocallyControlled() && Char->bInventoryWeaponReady && M4FrostArcane::InstalledOn(Char->AKMViewmodel))
    {
        PushParametersToMesh(Char->AKMViewmodel, FirstPersonMIDs, FrostSurge);
        bAnyActive = true;
        if (!CachedBody.IsValid())
            CachedBody = Char->FindComponentByClass<UFPSPlayerBodyComponent>();
        const auto* Body = CachedBody.Get();
        if (Char->AKMViewmodel->IsVisible() && !Char->AKMViewmodel->bHiddenInGame && !(Body && Body->IsThirdPersonViewEnabled()))
        {
            MistHost = Char->AKMViewmodel;
            bMist1P = true;
        }
    }
    else if (FirstPersonMIDs.Mesh.IsValid())
    {
        FirstPersonMIDs = FM4FrostMeshMIDSet();
    }

    if (Char && (bWorldMeshesDirty || (CachedWorldMeshes.IsEmpty() && bLocalEquipped && GetWorld() && GetWorld()->GetTimeSeconds() >= NextWorldMeshScanTime)))
        RefreshCachedWorldMeshes();

    if (Char && !CachedWorldMeshes.IsEmpty())
    {
        if (ThirdPersonMIDs.Num() < CachedWorldMeshes.Num())
            ThirdPersonMIDs.SetNum(CachedWorldMeshes.Num());
        for (int32 I = 0; I < CachedWorldMeshes.Num(); ++I)
        {
            USkeletalMeshComponent* WorldMesh = CachedWorldMeshes[I].Get();
            if (!IsValid(WorldMesh) || !M4FrostArcane::InstalledOn(WorldMesh))
            {
                bWorldMeshesDirty = true;
                continue;
            }
            PushParametersToMesh(WorldMesh, ThirdPersonMIDs[I], FrostSurge);
            bAnyActive = true;
            if (!MistHost && WorldMesh->IsVisible() && !WorldMesh->bHiddenInGame)
            {
                MistHost = WorldMesh;
                bMist1P = false;
            }
        }
    }

    // Adaptive LOD & Occlusion Performance Gate (keeps remote 3P rifles near-zero cost!)
    int32 ActiveBudget = MaxFrostFluidWisps1P;
    float DistanceFade = 1.f;
    bool bAllowMist = (MistHost != nullptr);
    float DesiredTickInterval = 0.f;

    if (MistHost && !bMist1P)
    {
        FVector ViewerLoc = FVector::ZeroVector;
        if (const APlayerCameraManager* CM = UGameplayStatics::GetPlayerCameraManager(this, 0))
            ViewerLoc = CM->GetCameraLocation();
        const float DistCM = FVector::Dist(ViewerLoc, MistHost->GetComponentLocation());
        const bool bRenderedRecently = MistHost->WasRecentlyRendered(0.35f);

        if (!bRenderedRecently || DistCM >= Mist3PCullDistCM)
        {
            bAllowMist = false;
            DistanceFade = 0.f;
            DesiredTickInterval = 0.25f; // Sleep at 4 Hz when culled/off-screen!
        }
        else if (DistCM >= Mist3PNearDistCM)
        {
            ActiveBudget = MaxFrostFluidWisps3PFar;
            DistanceFade = FMath::Clamp(1.f - (DistCM - Mist3PNearDistCM) / (Mist3PCullDistCM - Mist3PNearDistCM), 0.f, 1.f);
            DesiredTickInterval = 0.066f; // 15 Hz mid-distance
        }
        else
        {
            ActiveBudget = MaxFrostFluidWisps3PNear;
            DistanceFade = 1.f;
            DesiredTickInterval = 0.033f; // 30 Hz near 3P
        }
    }

    if (FMath::Abs(PrimaryComponentTick.TickInterval - DesiredTickInterval) > 1e-3f)
        SetComponentTickInterval(DesiredTickInterval);

    if (bAllowMist && MistHost)
    {
        // Track real rifle world-space velocity so dry-ice vapor smoothly trails behind gun sway/sprint!
        if (MistHost->DoesSocketExist(TEXT("WPN_root")))
        {
            const FVector CurRoot = MistHost->GetSocketLocation(TEXT("WPN_root"));
            if (bHasLastVentRoot && DeltaTime > 1e-4f)
            {
                const FVector RawVel = (CurRoot - LastVentRootPos) / DeltaTime;
                const FVector ClampedVel = RawVel.GetClampedToMaxSize(460.f);
                SmoothedRifleVel = FMath::VInterpTo(SmoothedRifleVel, ClampedVel, DeltaTime, 12.f);
            }
            LastVentRootPos = CurRoot;
            bHasLastVentRoot = true;
        }

        if (bUseMuzzleSmokeCryoVFX)
        {
            // Active reused Muzzle-Smoke V15 cryo vapor; preserve 6-Way Mist ISM hidden & untouched!
            if (bMistVisible)
                TickVentMist(DeltaTime, false, bMist1P, 0.f);
            TickCryoSmokeNiagara(MistHost, true, bMist1P, DistanceFade);
        }
        else
        {
            HideCryoSmokeNiagara();
            const float BaseInterval = bMist1P ? FMath::Lerp(0.088f, 0.045f, FrostSurge) : FMath::Lerp(0.16f, 0.09f, FrostSurge);
            MistSpawnAccum += DeltaTime;
            int32 SpawnedThisTick = 0;
            while (MistSpawnAccum >= BaseInterval && SpawnedThisTick < 2)
            {
                MistSpawnAccum -= BaseInterval;
                SpawnVentMistWisp(MistHost, bMist1P, FrostSurge, ActiveBudget);
                ++SpawnedThisTick;
            }
            TickVentMist(DeltaTime, true, bMist1P, DistanceFade);
        }
    }
    else
    {
        bHasLastVentRoot = false;
        HideCryoSmokeNiagara();
        TickVentMist(DeltaTime, false, bMist1P, 0.f);
        if (!bAnyActive && !bLocalEquipped)
            SetComponentTickEnabled(false);
    }
}

void UM4FrostArcaneComponent::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
    HideAllMist();
    for (TObjectPtr<UNiagaraComponent>& NC : CryoSmokeVents)
    {
        if (IsValid(NC))
            NC->DestroyComponent();
    }
    CryoSmokeVents.Reset();
    CryoSmokeSystem = nullptr;
    if (IsValid(MistISM))
    {
        MistISM->DestroyComponent();
        MistISM = nullptr;
    }
    MistSharedMID = nullptr;
    MistWisps.Reset();
    Super::EndPlay(EndPlayReason);
}
