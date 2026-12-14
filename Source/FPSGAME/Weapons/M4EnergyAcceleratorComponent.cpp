#include "M4EnergyAcceleratorComponent.h"
#include "M4EnergyAccelerator.h"
#include "GunsmithSystem.h"
#include "../FPSGAMECharacter.h"
#include "../Characters/FPSPlayerBodyComponent.h"
#include "../UI/ColdSteelStatusModel.h"
#include "../UI/StatusEffectsComponent.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/AudioComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/GameInstance.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Net/UnrealNetwork.h"
#include "Sound/SoundBase.h"
#include "TimerManager.h"

namespace
{
    const FName SlotPlasmaCore(TEXT("M_M4Energy_PlasmaCore"));
    const FName SlotArcLightning(TEXT("M_M4Energy_ArcLightning"));
    const FName SlotAccents(TEXT("M_M4Energy_Accents"));
    const FName SlotMagBar(TEXT("M_M4Energy_MagBar"));

    const FName ParamEnergySurge(TEXT("EnergySurge"));
    const FName ParamChargeAlpha(TEXT("ChargeAlpha"));
    const FName ParamSemiAutoReady(TEXT("SemiAutoReady"));
    const FName ParamHoldCharge(TEXT("HoldCharge"));
    const FName ParamAdsDim(TEXT("AdsDim"));
    const FName ParamBurstProgress(TEXT("BurstProgress"));
    const FName ParamChargeScale(TEXT("ChargeScale"));
    const FName ParamTrailAge(TEXT("TrailAge"));
    const FName ParamTrailLengthM(TEXT("TrailLengthM"));

    UMaterialInstanceDynamic* EnsureSlotMID(USkeletalMeshComponent* Mesh, const FName& SlotName, TObjectPtr<UMaterialInstanceDynamic>& SlotCache)
    {
        if (!IsValid(Mesh))
            return nullptr;
        const int32 MatIdx = Mesh->GetMaterialIndex(SlotName);
        if (MatIdx == INDEX_NONE)
            return nullptr;
        UMaterialInterface* Current = Mesh->GetMaterial(MatIdx);
        if (IsValid(SlotCache) && Current == SlotCache)
            return SlotCache;
        if (auto* Existing = Cast<UMaterialInstanceDynamic>(Current))
        {
            SlotCache = Existing;
            return Existing;
        }
        SlotCache = Mesh->CreateDynamicMaterialInstance(MatIdx, Current);
        return SlotCache;
    }

    FTransform ResolveWorldMuzzleTransform(const USkeletalMeshComponent* WorldMesh)
    {
        if (!IsValid(WorldMesh))
            return FTransform::Identity;
        for (const TCHAR* Socket : {TEXT("Muzzle"), TEXT("muzzle"), TEXT("SOCKET_Muzzle"), TEXT("WPN_Muzzle")})
        {
            if (WorldMesh->DoesSocketExist(Socket))
                return WorldMesh->GetSocketTransform(Socket);
        }
        if (WorldMesh->DoesSocketExist(TEXT("WPN_root")))
        {
            const FTransform RootXf = WorldMesh->GetSocketTransform(TEXT("WPN_root"));
            // WPN_root has 100x scale (+Y forward, +Z up) -> muzzle sits at Y=+0.50m, Z=+0.072m
            const FVector WorldLoc = RootXf.TransformPosition(FVector(0.f, 0.50f, 0.072f));
            const FVector Fwd = RootXf.GetUnitAxis(EAxis::Y).GetSafeNormal();
            const FVector Up = RootXf.GetUnitAxis(EAxis::Z).GetSafeNormal();
            return FTransform(FRotationMatrix::MakeFromXZ(Fwd, Up).ToQuat(), WorldLoc, FVector::OneVector);
        }
        return WorldMesh->GetComponentTransform();
    }
}

UM4EnergyAcceleratorComponent::UM4EnergyAcceleratorComponent()
{
    PrimaryComponentTick.bCanEverTick = true;
    PrimaryComponentTick.bStartWithTickEnabled = false;
    SetIsReplicatedByDefault(true);
}

void UM4EnergyAcceleratorComponent::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
    Super::GetLifetimeReplicatedProps(OutLifetimeProps);
    DOREPLIFETIME(UM4EnergyAcceleratorComponent, EnergyChargeStacks);
    DOREPLIFETIME(UM4EnergyAcceleratorComponent, bSemiAutoMode);
    DOREPLIFETIME(UM4EnergyAcceleratorComponent, bChargingSemiAuto);
}

void UM4EnergyAcceleratorComponent::OnRep_ChargeState()
{
    bNeedsVisualPush = true;
    WakePresentationTick();
    if (!IsRunningDedicatedServer() && GetNetMode() != NM_DedicatedServer)
    {
        if (auto* Char = Cast<AFPSGAMECharacter>(GetOwner()); Char && Char->IsLocallyControlled())
            UStatusEffectsComponent::Notify(Char);
    }
}

void UM4EnergyAcceleratorComponent::OnRep_ChargingSemiAuto()
{
    if (IsRunningDedicatedServer() || GetNetMode() == NM_DedicatedServer)
        return;

    const UWorld* World = GetWorld();
    const double Now = World ? World->GetTimeSeconds() : 0.0;
    if (bChargingSemiAuto)
    {
        if (RemoteChargeStartClientTime < 0.0)
            RemoteChargeStartClientTime = Now;
    }
    else
    {
        RemoteChargeStartClientTime = -1.0;
    }
    bNeedsVisualPush = true;
    WakePresentationTick();
}

void UM4EnergyAcceleratorComponent::WakePresentationTick()
{
    if (IsRunningDedicatedServer() || GetNetMode() == NM_DedicatedServer)
    {
        SetComponentTickEnabled(false);
        return;
    }
    bNeedsVisualPush = true;
    SetComponentTickEnabled(true);
}

float UM4EnergyAcceleratorComponent::GetHoldChargeAlpha() const
{
    const auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
    if (Char && Char->IsLocallyControlled())
        return bLocalChargingSemiAuto ? FMath::Clamp(LocalHoldChargeAlpha, 0.f, 1.f) : 0.f;
    if (bChargingSemiAuto && RemoteChargeStartClientTime >= 0.0)
    {
        if (const UWorld* World = GetWorld())
        {
            const float Elapsed = static_cast<float>(FMath::Max(0.0, World->GetTimeSeconds() - RemoteChargeStartClientTime));
            return FMath::Clamp(Elapsed / M4EnergyAccelerator::SemiAutoChargeDuration, 0.f, 1.f);
        }
    }
    return 0.f;
}

bool UM4EnergyAcceleratorComponent::TickSemiAutoCharge(double Now)
{
    auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
    if (!Char || !bSemiAutoMode)
    {
        CancelSemiAutoCharge();
        return false;
    }

    if (!bLocalChargingSemiAuto)
    {
        bLocalChargingSemiAuto = true;
        LocalChargeStartTime = Now;
        LocalHoldChargeAlpha = 0.f;
        if (Char->HasAuthority())
        {
            bChargingSemiAuto = true;
            ServerChargeStartTime = Now;
            Char->ForceNetUpdate();
        }
        else if (Char->IsLocallyControlled())
        {
            ServerSetSemiAutoCharging(true);
        }
        WakePresentationTick();
        return false;
    }

    const float Elapsed = static_cast<float>(FMath::Max(0.0, Now - LocalChargeStartTime));
    LocalHoldChargeAlpha = FMath::Clamp(Elapsed / M4EnergyAccelerator::SemiAutoChargeDuration, 0.f, 1.f);
    WakePresentationTick();

    if (Elapsed + 1e-4f >= M4EnergyAccelerator::SemiAutoChargeDuration)
    {
        // Complete! Clear local charge immediately so viewmodel jitter returns to 0 on the firing frame.
        // Do NOT send ServerSetSemiAutoCharging(false) here: ServerRememberGenericLaunch validates & clears ServerChargeStartTime!
        bLocalChargingSemiAuto = false;
        LocalChargeStartTime = -1.0;
        LocalHoldChargeAlpha = 0.f;
        StopChargeStageAudio(0.025f);
        return true;
    }
    return false;
}

void UM4EnergyAcceleratorComponent::CancelSemiAutoCharge()
{
    const bool bWasLocalCharging = bLocalChargingSemiAuto;
    bLocalChargingSemiAuto = false;
    LocalChargeStartTime = -1.0;
    LocalHoldChargeAlpha = 0.f;
    StopChargeStageAudio(0.06f);

    auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
    if (Char && Char->HasAuthority())
    {
        if (bChargingSemiAuto || ServerChargeStartTime >= 0.0)
        {
            bChargingSemiAuto = false;
            ServerChargeStartTime = -1.0;
            Char->ForceNetUpdate();
        }
    }
    else if (bWasLocalCharging && Char && Char->IsLocallyControlled())
    {
        ServerSetSemiAutoCharging(false);
    }

    if (bWasLocalCharging && !IsRunningDedicatedServer() && GetNetMode() != NM_DedicatedServer)
    {
        bNeedsVisualPush = true;
        WakePresentationTick();
    }
}

bool UM4EnergyAcceleratorComponent::ValidateAndConsumeServerCharge(double Now)
{
    auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
    if (!Char || !Char->HasAuthority())
        return false;
    const bool bValid = bBodyEquipped && bSemiAutoMode && bChargingSemiAuto
        && ServerChargeStartTime >= 0.0
        && (Now - ServerChargeStartTime) >= static_cast<double>(M4EnergyAccelerator::SemiAutoServerChargeTolerance);
    bChargingSemiAuto = false;
    ServerChargeStartTime = -1.0;
    Char->ForceNetUpdate();
    return bValid;
}

bool UM4EnergyAcceleratorComponent::EvaluateChargeJitterOffset(float AdsAlpha, FVector& OutLocOffset, FQuat& OutRotOffset) const
{
    if (!bLocalChargingSemiAuto || LocalHoldChargeAlpha <= 0.005f)
    {
        OutLocOffset = FVector::ZeroVector;
        OutRotOffset = FQuat::Identity;
        return false;
    }

    const UWorld* World = GetWorld();
    const float T = World ? static_cast<float>(World->GetTimeSeconds()) : 0.f;
    const float Hold = FMath::Clamp(LocalHoldChargeAlpha, 0.f, 1.f);
    // Smooth progressive electromagnetic vibration intensity (grows taut near 0.75..1.0 critical resonance)
    const float CritBoost = 1.f + 0.45f * FMath::SmoothStep(0.72f, 1.0f, Hold);
    const float Amp = FMath::Pow(Hold, 1.30f) * CritBoost;

    // Strict ADS sightline protection:
    //   HipScale drops cleanly to EXACT 0.0 at full ADS (AdsAlpha >= 1.0), zeroing out ALL reticle-shifting
    //   axes (lateral Y, vertical Z, Pitch, Yaw). In ADS only pure axial pulse (+X along sightline = 0 parallax)
    //   and delicate barrel-axis Roll remain, keeping optic alignment & ballistics 100% locked dead-center!
    const float AdsClamped = FMath::Clamp(AdsAlpha, 0.f, 1.f);
    const float HipScale = FMath::Square(1.f - AdsClamped);

    const float OscX = 0.65f * FMath::Sin(T * 64.f) + 0.35f * FMath::Sin(T * 113.f + 1.1f);
    const float OscY = 0.62f * FMath::Sin(T * 79.f + 0.7f) + 0.38f * FMath::Cos(T * 131.f);
    const float OscZ = 0.60f * FMath::Cos(T * 88.f + 1.9f) + 0.40f * FMath::Sin(T * 147.f + 0.4f);
    const float OscRoll = 0.65f * FMath::Sin(T * 71.f + 2.3f) + 0.35f * FMath::Cos(T * 123.f);

    const float AxialCm = FMath::Lerp(0.14f, 0.095f, AdsClamped) * Amp;
    const float LatCm = 0.13f * HipScale * Amp;
    const float VertCm = 0.10f * HipScale * Amp;
    OutLocOffset = FVector(OscX * AxialCm, OscY * LatCm, OscZ * VertCm);

    const float RollDeg = FMath::Lerp(0.40f, 0.16f, AdsClamped) * Amp * OscRoll;
    const float PitchDeg = 0.14f * HipScale * Amp * OscZ;
    const float YawDeg = 0.12f * HipScale * Amp * OscY;
    OutRotOffset = FRotator(PitchDeg, YawDeg, RollDeg).Quaternion();
    return true;
}

void UM4EnergyAcceleratorComponent::BeginDischargeRecoil(double Now, bool bQueueAutoReload, int32 CapturedStacks)
{
    bDischargeRecoilActive = true;
    DischargeRecoilStartTime = Now;
    bPendingPostRecoilReload = bQueueAutoReload;
    if (CapturedStacks >= 0)
    {
        DischargeRecoilChargeScale = FMath::Clamp(
            static_cast<float>(CapturedStacks) / static_cast<float>(M4EnergyAccelerator::MaxChargeStacks), 0.f, 1.f);
    }
    else
    {
        DischargeRecoilChargeScale = FMath::Clamp(DischargeBurstChargeScale, 0.f, 1.f);
    }
    WakePresentationTick();
}

void UM4EnergyAcceleratorComponent::CancelDischargeRecoil()
{
    bDischargeRecoilActive = false;
    DischargeRecoilStartTime = -1.0;
    bPendingPostRecoilReload = false;
    DischargeRecoilChargeScale = 0.f;
}

bool UM4EnergyAcceleratorComponent::IsDischargeRecoilActive(double Now) const
{
    if (!bDischargeRecoilActive || DischargeRecoilStartTime < 0.0)
        return false;
    const double Elapsed = Now - DischargeRecoilStartTime;
    return Elapsed >= -1e-4 && Elapsed < static_cast<double>(M4EnergyAccelerator::DischargeRecoilDuration) - 1e-4;
}

void UM4EnergyAcceleratorComponent::QueueAutoReloadAfterRecoil()
{
    if (bDischargeRecoilActive)
        bPendingPostRecoilReload = true;
}

bool UM4EnergyAcceleratorComponent::ConsumePendingPostRecoilReload(double Now)
{
    if (!bDischargeRecoilActive)
        return false;
    const double Elapsed = Now - DischargeRecoilStartTime;
    if (Elapsed + 1e-4 < static_cast<double>(M4EnergyAccelerator::DischargeRecoilDuration))
        return false;

    const bool bShouldReload = bPendingPostRecoilReload;
    bDischargeRecoilActive = false;
    DischargeRecoilStartTime = -1.0;
    bPendingPostRecoilReload = false;
    return bShouldReload;
}

bool UM4EnergyAcceleratorComponent::EvaluateDischargeRecoilViewmodel(float AdsAlpha, FVector& OutLocOffset, FQuat& OutRotOffset) const
{
    if (!bDischargeRecoilActive || DischargeRecoilStartTime < 0.0)
    {
        OutLocOffset = FVector::ZeroVector;
        OutRotOffset = FQuat::Identity;
        return false;
    }
    const UWorld* World = GetWorld();
    if (!World)
    {
        OutLocOffset = FVector::ZeroVector;
        OutRotOffset = FQuat::Identity;
        return false;
    }

    const float Elapsed = static_cast<float>(World->GetTimeSeconds() - DischargeRecoilStartTime);
    const float Duration = M4EnergyAccelerator::DischargeRecoilDuration;
    if (Elapsed < 0.f || Elapsed >= Duration)
    {
        OutLocOffset = FVector::ZeroVector;
        OutRotOffset = FQuat::Identity;
        return false;
    }

    const float u = FMath::Clamp(Elapsed / Duration, 0.f, 1.f);
    const float Ads = FMath::Clamp(AdsAlpha, 0.f, 1.f);
    const float StackGain = 1.f + 0.14f * FMath::Clamp(DischargeRecoilChargeScale, 0.f, 1.f);

    // Phase 1 (0..0.14): Explosive ballistic muzzle jump -> Phase 2 (0.14..0.44): Heavy high-mass apex hang
    // -> Phase 3 (0.44..1.00): Weighted muscle recovery with subtle catch, landing at EXACT 0.000 at t = 0.50s!
    float JumpEnv = 0.f;
    if (u < 0.14f)
    {
        const float r = u / 0.14f;
        JumpEnv = 1.f - FMath::Pow(1.f - r, 3.f);
    }
    else if (u < 0.44f)
    {
        const float h = (u - 0.14f) / 0.30f;
        JumpEnv = FMath::Lerp(1.0f, 0.78f, 0.5f - 0.5f * FMath::Cos(h * PI));
    }
    else
    {
        const float rec = (u - 0.44f) / 0.56f;
        const float smoothDown = 1.f - (rec * rec * rec * (rec * (rec * 6.f - 15.f) + 10.f)); // C2 quintic 1 -> 0
        const float catchDip = -0.055f * FMath::Sin(FMath::Pow(rec, 1.35f) * PI) * (1.f - rec) * FMath::SmoothStep(0.35f, 0.72f, rec);
        JumpEnv = 0.78f * smoothDown + catchDip;
    }

    // Axial recoil buffer kick peaks at u = 0.09 (45ms) and smoothly recovers to exact 0 by u = 0.94
    float KickEnv = 0.f;
    if (u < 0.09f)
    {
        const float r = u / 0.09f;
        KickEnv = 1.f - FMath::Pow(1.f - r, 3.f);
    }
    else if (u < 0.94f)
    {
        const float rec = (u - 0.09f) / 0.85f;
        KickEnv = FMath::Pow(1.f - rec, 1.85f);
    }

    // Dampened electromagnetic frame shudder during apex hang (vanishes cleanly before u = 0.88)
    const float Shudder = FMath::Sin(u * 46.f) * FMath::Exp(-u * 6.2f)
        * FMath::SmoothStep(0.0f, 0.05f, u) * (1.f - FMath::SmoothStep(0.58f, 0.88f, u));
    const float ShudderAds = FMath::Lerp(1.f, 0.45f, Ads);

    // Camera-space: +Pitch raises muzzle skyward, -X kicks rifle into shoulder, +Z lifts receiver
    const float PitchUpDeg = FMath::Lerp(24.5f, 15.2f, Ads) * StackGain * JumpEnv + 0.75f * ShudderAds * Shudder;
    const float YawDeg     = FMath::Lerp(2.4f,  1.0f,  Ads) * JumpEnv + 0.45f * ShudderAds * Shudder;
    const float RollDeg    = FMath::Lerp(-6.2f, -3.2f, Ads) * StackGain * (0.72f * JumpEnv + 0.28f * KickEnv)
                           + 1.15f * ShudderAds * Shudder;

    const float BackKickCm  = FMath::Lerp(-7.8f, -4.3f, Ads) * StackGain * KickEnv;
    const float ClimbUpCm   = FMath::Lerp(3.6f,  2.0f,  Ads) * StackGain * JumpEnv;
    const float SideShiftCm = FMath::Lerp(0.95f, 0.35f, Ads) * JumpEnv;

    OutLocOffset = FVector(BackKickCm, SideShiftCm, ClimbUpCm);
    OutRotOffset = FRotator(PitchUpDeg, YawDeg, RollDeg).Quaternion();
    return true;
}

bool UM4EnergyAcceleratorComponent::EvaluateDischargeRecoilCamera(float AdsAlpha, FVector& OutCamLoc, FRotator& OutCamRot) const
{
    if (!bDischargeRecoilActive || DischargeRecoilStartTime < 0.0)
    {
        OutCamLoc = FVector::ZeroVector;
        OutCamRot = FRotator::ZeroRotator;
        return false;
    }
    const UWorld* World = GetWorld();
    if (!World)
    {
        OutCamLoc = FVector::ZeroVector;
        OutCamRot = FRotator::ZeroRotator;
        return false;
    }

    const float Elapsed = static_cast<float>(World->GetTimeSeconds() - DischargeRecoilStartTime);
    const float Duration = M4EnergyAccelerator::DischargeRecoilDuration;
    if (Elapsed < 0.f || Elapsed >= Duration)
    {
        OutCamLoc = FVector::ZeroVector;
        OutCamRot = FRotator::ZeroRotator;
        return false;
    }

    const float u = FMath::Clamp(Elapsed / Duration, 0.f, 1.f);
    const float Ads = FMath::Clamp(AdsAlpha, 0.f, 1.f);
    const float StackGain = 1.f + 0.14f * FMath::Clamp(DischargeRecoilChargeScale, 0.f, 1.f);

    const float CamKick = (u < 0.11f)
        ? (1.f - FMath::Pow(1.f - u / 0.11f, 3.f))
        : FMath::Pow(FMath::Clamp(1.f - (u - 0.11f) / 0.89f, 0.f, 1.f), 2.15f);
    const float CamShudder = FMath::Sin(u * 52.f) * FMath::Exp(-u * 7.5f) * (1.f - u);

    const float PitchDeg = FMath::Lerp(6.8f,  4.3f,  Ads) * StackGain * CamKick + 0.35f * CamShudder;
    const float YawDeg   = FMath::Lerp(0.85f, 0.40f, Ads) * CamKick;
    const float RollDeg  = FMath::Lerp(-2.5f, -1.5f, Ads) * StackGain * CamKick + 0.65f * CamShudder;

    OutCamLoc = FVector(FMath::Lerp(-2.2f, -1.35f, Ads) * CamKick, 0.f, FMath::Lerp(0.55f, 0.30f, Ads) * CamKick);
    OutCamRot = FRotator(PitchDeg, YawDeg, RollDeg);
    return true;
}

void UM4EnergyAcceleratorComponent::SpawnRailgunTrail(FVector Start, const FVector& End, float InitialAge,
    bool bFirstPersonOrigin, int32 CapturedStacks)
{
    if (IsRunningDedicatedServer() || GetNetMode() == NM_DedicatedServer)
        return;
    if (InitialAge >= M4EnergyAccelerator::RailTrailTotalDuration)
        return;

    auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
    if (!Char || !Char->GetRootComponent())
        return;

    // Align 1P muzzle start once to the rendered first-person projection pixel, then anchor both ends in world space!
    if (bFirstPersonOrigin)
    {
        const auto* PC = Cast<APlayerController>(Char->GetController());
        const auto* Viewer = PC ? PC->PlayerCameraManager.Get() : nullptr;
        if (!CachedBody.IsValid())
            CachedBody = Char->FindComponentByClass<UFPSPlayerBodyComponent>();
        const auto* Body = CachedBody.Get();
        if (Viewer && IsValid(Char->AKMViewmodel)
            && Char->AKMViewmodel->FirstPersonPrimitiveType == EFirstPersonPrimitiveType::FirstPerson
            && !(Body && Body->IsThirdPersonViewEnabled()))
        {
            const auto& View = Viewer->GetCameraCacheView();
            if (View.bUseFirstPersonParameters)
                Start = View.TransformWorldToFirstPerson(Start, true);
        }
    }

    const FVector Span = End - Start;
    const double RawLengthCM = Span.Size();
    if (!FMath::IsFinite(RawLengthCM) || RawLengthCM < 12.0)
        return;

    const float ClampedLengthCM = static_cast<float>(FMath::Min(RawLengthCM, 22000.0));
    const FVector Dir = Span / RawLengthCM;
    const FVector ClampedEnd = Start + Dir * ClampedLengthCM;

    // Acquire an inactive slot from our bounded 3-slot pool (or recycle the oldest slot).
    int32 SlotIdx = INDEX_NONE;
    for (int32 i = 0; i < RailTrailPool.Num(); ++i)
    {
        if (!RailTrailPool[i].bActive)
        {
            SlotIdx = i;
            break;
        }
    }
    if (SlotIdx == INDEX_NONE && RailTrailPool.Num() < MaxRailTrailSlots)
    {
        SlotIdx = RailTrailPool.AddDefaulted();
    }
    if (SlotIdx == INDEX_NONE)
    {
        float MaxAge = -1.f;
        for (int32 i = 0; i < RailTrailPool.Num(); ++i)
        {
            if (RailTrailPool[i].Age > MaxAge)
            {
                MaxAge = RailTrailPool[i].Age;
                SlotIdx = i;
            }
        }
    }
    if (SlotIdx == INDEX_NONE)
        return;

    FM4EnergyRailTrailSlot& Slot = RailTrailPool[SlotIdx];
    if (!IsValid(Slot.Mesh))
    {
        auto* TrailMesh = LoadObject<UStaticMesh>(nullptr, M4EnergyAccelerator::RailTrailMeshPath);
        if (!TrailMesh)
            return;

        const FName CompName(*FString::Printf(TEXT("M4EnergyRailTrailVFX_%d"), SlotIdx));
        Slot.Mesh = NewObject<UStaticMeshComponent>(Char, CompName);
        Slot.Mesh->SetStaticMesh(TrailMesh);
        Slot.Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Slot.Mesh->SetCastShadow(false);
        Slot.Mesh->bReceivesDecals = false;
        Slot.Mesh->bVisibleInRayTracing = false;
        Slot.Mesh->bAffectDynamicIndirectLighting = false;
        Slot.Mesh->bAffectDistanceFieldLighting = false;
        Slot.Mesh->SetCullDistance(18000.f);
        Slot.Mesh->SetUsingAbsoluteLocation(true);
        Slot.Mesh->SetUsingAbsoluteRotation(true);
        Slot.Mesh->SetUsingAbsoluteScale(true);
        Slot.Mesh->SetFirstPersonPrimitiveType(EFirstPersonPrimitiveType::None);
        Slot.Mesh->SetVisibility(false);
        Slot.Mesh->SetupAttachment(Char->GetRootComponent());
        Slot.Mesh->RegisterComponent();

        UMaterialInterface* TrailMat = LoadObject<UMaterialInterface>(nullptr, M4EnergyAccelerator::RailTrailMatPath);
        if (!TrailMat)
            TrailMat = Slot.Mesh->GetMaterial(0);
        if (TrailMat)
            Slot.MID = Slot.Mesh->CreateDynamicMaterialInstance(0, TrailMat);
    }

    if (!IsValid(Slot.ImpactLight))
    {
        const FName LightName(*FString::Printf(TEXT("M4EnergyRailImpactLight_%d"), SlotIdx));
        Slot.ImpactLight = NewObject<UPointLightComponent>(Char, LightName);
        Slot.ImpactLight->SetCastShadows(false);
        Slot.ImpactLight->bAffectTranslucentLighting = false;
        Slot.ImpactLight->SetAffectGlobalIllumination(false);
        Slot.ImpactLight->SetAffectReflection(false);
        Slot.ImpactLight->SetVolumetricScatteringIntensity(0.f);
        Slot.ImpactLight->SetIntensityUnits(ELightUnits::Lumens);
        Slot.ImpactLight->SetLightColor(FLinearColor(0.14f, 0.86f, 1.0f));
        Slot.ImpactLight->SetAttenuationRadius(210.f);
        Slot.ImpactLight->SetSourceRadius(4.5f);
        Slot.ImpactLight->SetIntensity(0.f);
        Slot.ImpactLight->SetUsingAbsoluteLocation(true);
        Slot.ImpactLight->SetVisibility(false);
        Slot.ImpactLight->SetupAttachment(Char->GetRootComponent());
        Slot.ImpactLight->RegisterComponent();
    }

    const float Csc = CapturedStacks >= 0
        ? FMath::Clamp(static_cast<float>(CapturedStacks) / static_cast<float>(M4EnergyAccelerator::MaxChargeStacks), 0.f, 1.f)
        : FMath::Clamp(DischargeBurstChargeScale, 0.f, 1.f);

    Slot.bActive = true;
    Slot.bFirstPersonOrigin = bFirstPersonOrigin;
    Slot.Age = FMath::Max(0.f, InitialAge);
    Slot.LengthM = FMath::Max(0.25f, ClampedLengthCM * 0.01f);
    Slot.ChargeScale = Csc;

    const float RadiusScale = FMath::Lerp(0.58f, 0.72f, Csc);
    const FQuat TrailRot = FRotationMatrix::MakeFromX(Dir).ToQuat();
    Slot.Mesh->SetWorldLocationAndRotation(Start, TrailRot);
    Slot.Mesh->SetWorldScale3D(FVector(ClampedLengthCM * 0.01f, RadiusScale, RadiusScale));
    Slot.Mesh->SetVisibility(true);

    const float AdsAlpha = (bFirstPersonOrigin && Char->IsLocallyControlled())
        ? FMath::Clamp(Char->GetWeaponADSFactor(), 0.f, 1.f)
        : 0.f;
    if (IsValid(Slot.MID))
    {
        Slot.MID->SetScalarParameterValue(ParamTrailAge, Slot.Age);
        Slot.MID->SetScalarParameterValue(ParamTrailLengthM, Slot.LengthM);
        Slot.MID->SetScalarParameterValue(ParamChargeScale, Slot.ChargeScale);
        Slot.MID->SetScalarParameterValue(ParamAdsDim, bFirstPersonOrigin ? FMath::Lerp(1.0f, 0.72f, AdsAlpha) : 1.0f);
    }

    if (IsValid(Slot.ImpactLight))
    {
        const FVector LightPos = ClampedEnd - Dir * FMath::Min(14.f, ClampedLengthCM * 0.25f);
        Slot.ImpactLight->SetWorldLocation(LightPos);
        const float BlastFlash = FMath::Exp(-Slot.Age * 7.5f) * 105.f * (1.f + 0.35f * Csc);
        const float ResidueGlow = (1.f - FMath::SmoothStep(1.75f, 2.35f, Slot.Age)) * 12.f;
        Slot.ImpactLight->SetIntensity(BlastFlash + ResidueGlow);
        Slot.ImpactLight->SetVisibility((BlastFlash + ResidueGlow) > 0.4f);
    }

    WakePresentationTick();
}

void UM4EnergyAcceleratorComponent::UpdateRailTrails(float DeltaTime, float AdsAlpha)
{
    for (FM4EnergyRailTrailSlot& Slot : RailTrailPool)
    {
        if (!Slot.bActive)
            continue;

        Slot.Age += DeltaTime;
        if (Slot.Age >= M4EnergyAccelerator::RailTrailTotalDuration || !IsValid(Slot.Mesh))
        {
            Slot.bActive = false;
            if (IsValid(Slot.Mesh) && Slot.Mesh->IsVisible())
                Slot.Mesh->SetVisibility(false);
            if (IsValid(Slot.ImpactLight) && Slot.ImpactLight->IsVisible())
            {
                Slot.ImpactLight->SetIntensity(0.f);
                Slot.ImpactLight->SetVisibility(false);
            }
            continue;
        }

        if (IsValid(Slot.MID))
        {
            Slot.MID->SetScalarParameterValue(ParamTrailAge, Slot.Age);
            Slot.MID->SetScalarParameterValue(ParamAdsDim, Slot.bFirstPersonOrigin ? FMath::Lerp(1.0f, 0.72f, AdsAlpha) : 1.0f);
        }
        if (IsValid(Slot.ImpactLight))
        {
            const float BlastFlash = FMath::Exp(-Slot.Age * 7.5f) * 105.f * (1.f + 0.35f * Slot.ChargeScale);
            const float ResidueGlow = (1.f - FMath::SmoothStep(1.75f, 2.35f, Slot.Age)) * 12.f;
            const float Lumens = BlastFlash + ResidueGlow;
            if (Lumens > 0.4f)
            {
                Slot.ImpactLight->SetIntensity(Lumens);
                if (!Slot.ImpactLight->IsVisible())
                    Slot.ImpactLight->SetVisibility(true);
            }
            else if (Slot.ImpactLight->IsVisible())
            {
                Slot.ImpactLight->SetIntensity(0.f);
                Slot.ImpactLight->SetVisibility(false);
            }
        }
    }
}

void UM4EnergyAcceleratorComponent::HideAllRailTrails()
{
    for (FM4EnergyRailTrailSlot& Slot : RailTrailPool)
    {
        Slot.bActive = false;
        if (IsValid(Slot.Mesh))
            Slot.Mesh->SetVisibility(false);
        if (IsValid(Slot.ImpactLight))
        {
            Slot.ImpactLight->SetIntensity(0.f);
            Slot.ImpactLight->SetVisibility(false);
        }
    }
}

bool UM4EnergyAcceleratorComponent::HasActiveRailTrails() const
{
    for (const FM4EnergyRailTrailSlot& Slot : RailTrailPool)
        if (Slot.bActive)
            return true;
    return false;
}

void UM4EnergyAcceleratorComponent::TriggerDischargeBurst(int32 CapturedStacks, bool bBroadcastToRemote)
{
    auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
    if (Char && Char->HasAuthority())
    {
        if (bChargingSemiAuto || ServerChargeStartTime >= 0.0)
        {
            bChargingSemiAuto = false;
            ServerChargeStartTime = -1.0;
            Char->ForceNetUpdate();
        }
        if (bBroadcastToRemote && GetNetMode() != NM_Standalone)
        {
            MulticastPlayDischargeBurst(static_cast<uint8>(FMath::Clamp(CapturedStacks, 0, M4EnergyAccelerator::MaxChargeStacks)));
        }
    }

    if (!IsRunningDedicatedServer() && GetNetMode() != NM_DedicatedServer)
    {
        StartLocalDischargeBurstVisual(CapturedStacks);
    }
}

void UM4EnergyAcceleratorComponent::MulticastPlayDischargeBurst_Implementation(uint8 CapturedStacks)
{
    if (IsRunningDedicatedServer() || GetNetMode() == NM_DedicatedServer)
        return;
    // Owning local player already triggered instant zero-latency burst in FireShot().
    if (const auto* Char = Cast<AFPSGAMECharacter>(GetOwner()); Char && Char->IsLocallyControlled())
        return;
    RemoteChargeStartClientTime = -1.0;
    StartLocalDischargeBurstVisual(static_cast<int32>(CapturedStacks));
}

void UM4EnergyAcceleratorComponent::StartLocalDischargeBurstVisual(int32 CapturedStacks)
{
    if (IsRunningDedicatedServer() || GetNetMode() == NM_DedicatedServer)
        return;
    auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
    if (!Char)
        return;

    StopChargeStageAudio(0.025f);
    EnsureDischargeVFXComponents(Char);

    bDischargeBurstActive = true;
    DischargeBurstElapsed = 0.f;
    DischargeBurstChargeScale = FMath::Clamp(
        static_cast<float>(CapturedStacks) / static_cast<float>(M4EnergyAccelerator::MaxChargeStacks), 0.f, 1.f);
    MuzzleFlashLightAlpha = 1.0f;
    EnergySurge = 1.0f;

    UpdateDischargeVFXAndLight(Char, 0.f, 0.f, Char->IsLocallyControlled() ? Char->GetWeaponADSFactor() : 0.f);
    WakePresentationTick();
}

void UM4EnergyAcceleratorComponent::EnsureDischargeVFXComponents(AFPSGAMECharacter* Char)
{
    if (!Char || IsRunningDedicatedServer() || GetNetMode() == NM_DedicatedServer)
        return;

    if (!IsValid(DischargeBurstComp))
    {
        if (auto* BurstMesh = LoadObject<UStaticMesh>(nullptr, M4EnergyAccelerator::DischargeBurstMeshPath))
        {
            DischargeBurstComp = NewObject<UStaticMeshComponent>(Char, TEXT("M4EnergyDischargeBurstVFX"));
            DischargeBurstComp->SetStaticMesh(BurstMesh);
            DischargeBurstComp->SetCollisionEnabled(ECollisionEnabled::NoCollision);
            DischargeBurstComp->SetCastShadow(false);
            DischargeBurstComp->bReceivesDecals = false;
            DischargeBurstComp->bVisibleInRayTracing = false;
            DischargeBurstComp->bAffectDynamicIndirectLighting = false;
            DischargeBurstComp->bAffectDistanceFieldLighting = false;
            DischargeBurstComp->SetCullDistance(6500.f);
            DischargeBurstComp->SetUsingAbsoluteLocation(true);
            DischargeBurstComp->SetUsingAbsoluteRotation(true);
            DischargeBurstComp->SetUsingAbsoluteScale(true);
            DischargeBurstComp->SetVisibility(false);
            DischargeBurstComp->SetupAttachment(Char->GetRootComponent());
            DischargeBurstComp->RegisterComponent();

            UMaterialInterface* BurstMat = LoadObject<UMaterialInterface>(nullptr, M4EnergyAccelerator::DischargeBurstMatPath);
            if (!BurstMat)
                BurstMat = DischargeBurstComp->GetMaterial(0);
            if (BurstMat)
                DischargeBurstMID = DischargeBurstComp->CreateDynamicMaterialInstance(0, BurstMat);
        }
    }

    if (!IsValid(ChargeMuzzleLight))
    {
        ChargeMuzzleLight = NewObject<UPointLightComponent>(Char, TEXT("M4EnergyChargeMuzzleLight"));
        ChargeMuzzleLight->SetCastShadows(false);
        ChargeMuzzleLight->bAffectTranslucentLighting = false;
        ChargeMuzzleLight->SetAffectGlobalIllumination(false);
        ChargeMuzzleLight->SetAffectReflection(false);
        ChargeMuzzleLight->SetVolumetricScatteringIntensity(0.f);
        ChargeMuzzleLight->SetIntensityUnits(ELightUnits::Lumens);
        ChargeMuzzleLight->SetLightColor(FLinearColor(0.14f, 0.84f, 1.0f));
        ChargeMuzzleLight->SetAttenuationRadius(185.f);
        ChargeMuzzleLight->SetSourceRadius(3.5f);
        ChargeMuzzleLight->SetIntensity(0.f);
        ChargeMuzzleLight->SetUsingAbsoluteLocation(true);
        ChargeMuzzleLight->SetVisibility(false);
        ChargeMuzzleLight->SetupAttachment(Char->GetRootComponent());
        ChargeMuzzleLight->RegisterComponent();
    }
}

void UM4EnergyAcceleratorComponent::StopChargeStageAudio(float FadeOutSec)
{
    for (int32 i = 0; i < 3; ++i)
    {
        if (IsValid(ChargeStageAudio[i]) && ChargeStageAudio[i]->IsPlaying())
        {
            if (FadeOutSec > 0.001f)
                ChargeStageAudio[i]->FadeOut(FadeOutSec, 0.0f);
            else
                ChargeStageAudio[i]->Stop();
        }
    }
    ChargeAudioStagePlayed = 0;
}

void UM4EnergyAcceleratorComponent::UpdateChargeStageAudio(AFPSGAMECharacter* Char, float HoldCharge, const FVector& MuzzleLoc, bool bHaveMuzzle)
{
    if (!Char || IsRunningDedicatedServer() || GetNetMode() == NM_DedicatedServer)
        return;

    const bool bLocal = Char->IsLocallyControlled();
    const bool bActiveCharge = bLocal ? (bLocalChargingSemiAuto && HoldCharge >= 0.f) : (bChargingSemiAuto && bHaveMuzzle && HoldCharge > 0.001f);
    if (!bActiveCharge)
    {
        if (ChargeAudioStagePlayed > 0)
            StopChargeStageAudio(0.06f);
        return;
    }

    const float ElapsedSec = FMath::Clamp(HoldCharge, 0.f, 1.f) * M4EnergyAccelerator::SemiAutoChargeDuration;
    static const TCHAR* LocalPaths[3] = {
        M4EnergyAccelerator::ChargeStartSoundPath,
        M4EnergyAccelerator::ChargeMidSoundPath,
        M4EnergyAccelerator::ChargeEndSoundPath,
    };
    static const TCHAR* Remote3DPaths[3] = {
        M4EnergyAccelerator::ChargeStart3DSoundPath,
        M4EnergyAccelerator::ChargeMid3DSoundPath,
        M4EnergyAccelerator::ChargeEnd3DSoundPath,
    };
    static constexpr float TriggerSec[3] = {
        0.0f,
        M4EnergyAccelerator::ChargeMidTriggerSec,
        M4EnergyAccelerator::ChargeEndTriggerSec,
    };
    static constexpr float LocalVol[3]  = { 0.78f, 0.82f, 0.90f };
    static constexpr float RemoteVol[3] = { 0.68f, 0.72f, 0.78f };

    // Keep active 3D stage voices anchored to the remote muzzle while charging
    if (!bLocal && bHaveMuzzle)
    {
        for (int32 i = 0; i < 3; ++i)
        {
            if (IsValid(ChargeStageAudio[i]) && ChargeStageAudio[i]->IsPlaying())
                ChargeStageAudio[i]->SetWorldLocation(MuzzleLoc);
        }
    }

    for (int32 Stage = 0; Stage < 3; ++Stage)
    {
        const uint8 Desired = static_cast<uint8>(Stage + 1);
        if (ChargeAudioStagePlayed >= Desired || ElapsedSec + 1e-4f < TriggerSec[Stage])
            continue;

        const TCHAR* SoundPath = bLocal ? LocalPaths[Stage] : Remote3DPaths[Stage];
        auto* StageSound = LoadObject<USoundBase>(nullptr, SoundPath);
        if (!StageSound)
        {
            ChargeAudioStagePlayed = Desired;
            continue;
        }

        if (!IsValid(ChargeStageAudio[Stage]))
        {
            const FName CompName(*FString::Printf(TEXT("M4EnergyChargeStageAudio_%d"), Stage));
            ChargeStageAudio[Stage] = NewObject<UAudioComponent>(Char, CompName);
            ChargeStageAudio[Stage]->bAutoDestroy = false;
            ChargeStageAudio[Stage]->bAllowSpatialization = !bLocal;
            ChargeStageAudio[Stage]->bIsUISound = bLocal;
            ChargeStageAudio[Stage]->SetUsingAbsoluteLocation(!bLocal);
            ChargeStageAudio[Stage]->SetupAttachment(Char->GetRootComponent());
            ChargeStageAudio[Stage]->RegisterComponent();
        }
        else if (bChargeAudioWasLocal != bLocal)
        {
            ChargeStageAudio[Stage]->bAllowSpatialization = !bLocal;
            ChargeStageAudio[Stage]->bIsUISound = bLocal;
            ChargeStageAudio[Stage]->SetUsingAbsoluteLocation(!bLocal);
        }

        UAudioComponent* AC = ChargeStageAudio[Stage];
        if (!bLocal && bHaveMuzzle)
            AC->SetWorldLocation(MuzzleLoc);
        AC->SetSound(StageSound);
        AC->SetVolumeMultiplier(bLocal ? LocalVol[Stage] : RemoteVol[Stage]);
        AC->SetPitchMultiplier(1.0f);
        // If remote client caught up mid-stage due to network latency, seek cleanly into the cue!
        const float StartOffset = FMath::Max(0.f, ElapsedSec - TriggerSec[Stage]);
        AC->Play(StartOffset < 0.25f ? StartOffset : 0.f);
        ChargeAudioStagePlayed = Desired;
        bChargeAudioWasLocal = bLocal;
    }
}

void UM4EnergyAcceleratorComponent::HideTransientVFX()
{
    bDischargeBurstActive = false;
    DischargeBurstElapsed = 0.f;
    MuzzleFlashLightAlpha = 0.f;
    StopChargeStageAudio(0.0f);
    if (IsValid(DischargeBurstComp))
        DischargeBurstComp->SetVisibility(false);
    if (IsValid(ChargeMuzzleLight))
    {
        ChargeMuzzleLight->SetIntensity(0.f);
        ChargeMuzzleLight->SetVisibility(false);
    }
}

void UM4EnergyAcceleratorComponent::UpdateDischargeVFXAndLight(AFPSGAMECharacter* Char, float DeltaTime, float HoldCharge, float AdsAlpha)
{
    if (!Char || IsRunningDedicatedServer() || GetNetMode() == NM_DedicatedServer)
        return;

    const bool bLocal = Char->IsLocallyControlled();
    const bool bActiveHoldAudio = bLocal ? bLocalChargingSemiAuto : bChargingSemiAuto;
    const bool bNeedLightOrAudio = bActiveHoldAudio || (HoldCharge > 0.005f) || bDischargeBurstActive || (MuzzleFlashLightAlpha > 0.005f);
    if (!bNeedLightOrAudio)
    {
        if (IsValid(DischargeBurstComp) && DischargeBurstComp->IsVisible())
            DischargeBurstComp->SetVisibility(false);
        if (IsValid(ChargeMuzzleLight) && ChargeMuzzleLight->IsVisible())
        {
            ChargeMuzzleLight->SetIntensity(0.f);
            ChargeMuzzleLight->SetVisibility(false);
        }
        if (ChargeAudioStagePlayed > 0)
            StopChargeStageAudio(0.06f);
        return;
    }

    EnsureDischargeVFXComponents(Char);

    // Resolve live muzzle transform for 1P local viewmodel or 3P world mesh
    FTransform MuzzleXf = FTransform::Identity;
    bool bHaveMuzzle = false;
    EFirstPersonPrimitiveType FPType = EFirstPersonPrimitiveType::None;
    if (bLocal && Char->bInventoryWeaponReady && IsValid(Char->AKMViewmodel) && M4EnergyAccelerator::InstalledOn(Char->AKMViewmodel))
    {
        MuzzleXf = Char->GetEffectiveMuzzleTransform(true);
        if (!CachedBody.IsValid())
            CachedBody = Char->FindComponentByClass<UFPSPlayerBodyComponent>();
        const auto* Body = CachedBody.Get();
        const bool bLocal3P = Body && Body->IsThirdPersonViewEnabled();
        FPType = bLocal3P ? EFirstPersonPrimitiveType::None : Char->AKMViewmodel->FirstPersonPrimitiveType;
        bHaveMuzzle = true;
    }
    else
    {
        for (const TWeakObjectPtr<USkeletalMeshComponent>& WeakWM : CachedWorldMeshes)
        {
            if (USkeletalMeshComponent* WM = WeakWM.Get(); IsValid(WM) && M4EnergyAccelerator::InstalledOn(WM))
            {
                MuzzleXf = ResolveWorldMuzzleTransform(WM);
                bHaveMuzzle = true;
                break;
            }
        }
    }

    // 1) 3-Stage 1.50s Electromagnetic Charge Audio (Start 0.00s -> Mid 0.325s -> End 1.180s; 1P Stereo & 3P Spatial Mono)
    UpdateChargeStageAudio(Char, HoldCharge, MuzzleXf.GetLocation(), bHaveMuzzle);

    // 2) 3D Muzzle Discharge Burst VFX Mesh (0.24s expansion & decay)
    if (bDischargeBurstActive && IsValid(DischargeBurstComp))
    {
        DischargeBurstElapsed += DeltaTime;
        const float Progress = FMath::Clamp(DischargeBurstElapsed / M4EnergyAccelerator::DischargeBurstDuration, 0.f, 1.f);
        if (DischargeBurstElapsed >= M4EnergyAccelerator::DischargeBurstDuration || !bHaveMuzzle)
        {
            bDischargeBurstActive = false;
            DischargeBurstComp->SetVisibility(false);
        }
        else
        {
            const float ScaleBase = (bLocal ? FMath::Lerp(1.05f, 0.72f, AdsAlpha) : 1.25f)
                * (1.0f + 0.30f * DischargeBurstChargeScale);
            const float ScaleExpand = FMath::Lerp(0.78f, 1.24f, FMath::Pow(Progress, 0.45f));
            DischargeBurstComp->SetFirstPersonPrimitiveType(FPType);
            DischargeBurstComp->SetWorldLocationAndRotation(MuzzleXf.GetLocation(), MuzzleXf.GetRotation());
            DischargeBurstComp->SetWorldScale3D(FVector(ScaleBase * ScaleExpand));
            if (IsValid(DischargeBurstMID))
            {
                DischargeBurstMID->SetScalarParameterValue(ParamBurstProgress, Progress);
                DischargeBurstMID->SetScalarParameterValue(ParamChargeScale, DischargeBurstChargeScale);
                DischargeBurstMID->SetScalarParameterValue(ParamAdsDim, bLocal ? FMath::Lerp(1.0f, 0.42f, AdsAlpha) : 1.0f);
            }
            if (!DischargeBurstComp->IsVisible())
                DischargeBurstComp->SetVisibility(true);
        }
    }
    else if (IsValid(DischargeBurstComp) && DischargeBurstComp->IsVisible())
    {
        DischargeBurstComp->SetVisibility(false);
    }

    // 3) Transient non-shadow-casting muzzle charge / discharge flash point light (zero cost when idle)
    MuzzleFlashLightAlpha = FMath::Max(0.f, MuzzleFlashLightAlpha - DeltaTime * 5.8f);
    if (IsValid(ChargeMuzzleLight))
    {
        const float ChargeLumens = HoldCharge > 0.005f ? (22.f * FMath::Pow(HoldCharge, 1.4f)) : 0.f;
        const float BurstLumens = MuzzleFlashLightAlpha > 0.005f
            ? (95.f * (1.f + 0.40f * DischargeBurstChargeScale) * FMath::Square(MuzzleFlashLightAlpha))
            : 0.f;
        const float TotalLumens = FMath::Max(ChargeLumens, BurstLumens);
        if (bHaveMuzzle && TotalLumens > 0.25f)
        {
            const FVector LightPos = MuzzleXf.GetLocation() + MuzzleXf.GetRotation().GetAxisX() * 8.f;
            ChargeMuzzleLight->SetWorldLocation(LightPos);
            ChargeMuzzleLight->SetIntensity(TotalLumens);
            ChargeMuzzleLight->SetAttenuationRadius(BurstLumens > ChargeLumens ? 240.f : 155.f);
            if (!ChargeMuzzleLight->IsVisible())
                ChargeMuzzleLight->SetVisibility(true);
        }
        else if (ChargeMuzzleLight->IsVisible())
        {
            ChargeMuzzleLight->SetIntensity(0.f);
            ChargeMuzzleLight->SetVisibility(false);
        }
    }
}

void UM4EnergyAcceleratorComponent::Configure(const UColdSteelStatusModel* InProfile, bool bWeaponSwitched, bool bSemiAutoFromProfile)
{
    auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
    const UGameInstance* GI = Char ? Char->GetGameInstance() : nullptr;
    const UGunsmithSystem* Gunsmith = GI ? GI->GetSubsystem<UGunsmithSystem>() : nullptr;
    const FColdSteelItem* Item = InProfile && !InProfile->ActiveProductionTool() ? InProfile->ActiveFirearm() : nullptr;

    const bool bHasBody = Item && M4EnergyAccelerator::InstalledOnItem(*Item, Gunsmith);
    const bool bHasMag = Item && Item->Definition == M4EnergyAccelerator::Weapon
        && Gunsmith && M4EnergyAccelerator::IsEnergyMagazineId(Gunsmith->Installed(*Item).FindRef(TEXT("magazine")));

    // Clear "聚能" charge stacks & any in-progress 1.5s hold whenever switching weapons or leaving Energy Accelerator body!
    const uint8 PrevStacks = EnergyChargeStacks;
    const bool bPrevSemi = bSemiAutoMode;
    const bool bLostEnergyBody = !bHasBody && bBodyEquipped;
    if (bWeaponSwitched || !bHasBody || bLostEnergyBody || !bSemiAutoFromProfile)
    {
        CancelSemiAutoCharge();
    }
    if (bWeaponSwitched || !bHasBody || bLostEnergyBody)
    {
        CancelDischargeRecoil();
        ClearPendingSemiAutoMissCheck();
        if (Char && Char->HasAuthority())
        {
            if (EnergyChargeStacks != 0)
            {
                EnergyChargeStacks = 0;
                Char->ForceNetUpdate();
            }
        }
        else if (bWeaponSwitched || !bHasBody)
        {
            EnergyChargeStacks = 0;
        }
    }

    bBodyEquipped = bHasBody;
    if (Char && Char->HasAuthority())
    {
        const bool bDesiredSemi = bHasBody && bSemiAutoFromProfile;
        if (bSemiAutoMode != bDesiredSemi)
        {
            bSemiAutoMode = bDesiredSemi;
            Char->ForceNetUpdate();
        }
    }
    else if (Char && Char->IsLocallyControlled())
    {
        bSemiAutoMode = bHasBody && bSemiAutoFromProfile;
    }

    if (IsRunningDedicatedServer() || GetNetMode() == NM_DedicatedServer)
    {
        SetComponentTickEnabled(false);
        return;
    }

    if (Char && Char->IsLocallyControlled() && (EnergyChargeStacks != PrevStacks || bSemiAutoMode != bPrevSemi))
        UStatusEffectsComponent::Notify(Char);

    bLocalEquipped = bHasBody || bHasMag;
    if (!bLocalEquipped)
    {
        FirstPersonMIDs = FM4EnergyMeshMIDSet();
        CachedMagComp.Reset();
        MagBarMID = nullptr;
        LastMagSurge = -1.f;
        LastMagCharge = -1.f;
        LastMagSemi = -1.f;
        LastMagHold = -1.f;
        EnergySurge = 0.f;
        HideTransientVFX();
    }
    bWorldMeshesDirty = true;
    bNeedsVisualPush = true;
    SetComponentTickEnabled(bLocalEquipped || HasActiveVisualTarget() || HasActiveRailTrails() || bDischargeRecoilActive);
}

void UM4EnergyAcceleratorComponent::SetFireModeFromOwner(bool bInSemiAuto)
{
    auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
    if (!Char) return;
    CancelSemiAutoCharge();
    const bool bChanged = (bSemiAutoMode != bInSemiAuto);
    bSemiAutoMode = bInSemiAuto;
    bNeedsVisualPush = true;
    if (Char->HasAuthority())
        Char->ForceNetUpdate();
    else if (Char->IsLocallyControlled())
        ServerSetSemiAutoMode(bInSemiAuto);
    if (bChanged && !IsRunningDedicatedServer() && GetNetMode() != NM_DedicatedServer && Char->IsLocallyControlled())
        UStatusEffectsComponent::Notify(Char);
    WakePresentationTick();
}

void UM4EnergyAcceleratorComponent::ServerSetSemiAutoMode_Implementation(bool bInSemiAuto)
{
    auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
    if (!Char || !Char->HasAuthority()) return;
    const bool bNewMode = bBodyEquipped && bInSemiAuto;
    const bool bChanged = (bSemiAutoMode != bNewMode);
    bSemiAutoMode = bNewMode;
    bChargingSemiAuto = false;
    ServerChargeStartTime = -1.0;
    Char->ForceNetUpdate();
    if (!IsRunningDedicatedServer())
    {
        if (bChanged && Char->IsLocallyControlled())
            UStatusEffectsComponent::Notify(Char);
        WakePresentationTick();
    }
}

void UM4EnergyAcceleratorComponent::ServerSetSemiAutoCharging_Implementation(bool bInCharging)
{
    auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
    if (!Char || !Char->HasAuthority()) return;
    const double Now = Char->GetWorld() ? Char->GetWorld()->GetTimeSeconds() : 0.0;
    const bool bAllow = bInCharging && bBodyEquipped && bSemiAutoMode;
    if (bAllow)
    {
        if (!bChargingSemiAuto)
            ServerChargeStartTime = Now;
        bChargingSemiAuto = true;
    }
    else
    {
        bChargingSemiAuto = false;
        ServerChargeStartTime = -1.0;
    }
    Char->ForceNetUpdate();
    if (!IsRunningDedicatedServer())
        OnRep_ChargingSemiAuto();
}

void UM4EnergyAcceleratorComponent::AddChargeStackAuthority()
{
    auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
    if (!Char || !Char->HasAuthority()) return;
    if (EnergyChargeStacks < static_cast<uint8>(M4EnergyAccelerator::MaxChargeStacks))
    {
        ++EnergyChargeStacks;
        Char->ForceNetUpdate();
        if (!IsRunningDedicatedServer())
        {
            if (Char->IsLocallyControlled())
                UStatusEffectsComponent::Notify(Char);
            WakePresentationTick();
        }
    }
}

void UM4EnergyAcceleratorComponent::ClearPendingSemiAutoMissCheck()
{
    if (const UWorld* World = GetWorld())
        World->GetTimerManager().ClearTimer(SemiAutoMissTimer);
    bPendingSemiShotCheck = false;
    PendingSemiShotSeq = 0;
    PendingSemiShotCapturedStacks = 0;
    bPendingSemiShotHitEnemy = false;
    LastRefundedSemiShotSeq = 0;
    LastRefundedSemiShotStacks = 0;
}

void UM4EnergyAcceleratorComponent::ResolveSemiAutoMissTimeout()
{
    auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
    if (!Char || !Char->HasAuthority() || !bPendingSemiShotCheck || bPendingSemiShotHitEnemy || !bBodyEquipped)
    {
        ClearPendingSemiAutoMissCheck();
        return;
    }

    const int32 Refund = FMath::Clamp(
        FMath::FloorToInt(static_cast<float>(PendingSemiShotCapturedStacks) * M4EnergyAccelerator::SemiAutoMissRetentionRatio),
        0, M4EnergyAccelerator::MaxChargeStacks);
    LastRefundedSemiShotSeq = PendingSemiShotSeq;
    LastRefundedSemiShotStacks = Refund;
    bPendingSemiShotCheck = false;
    PendingSemiShotSeq = 0;
    PendingSemiShotCapturedStacks = 0;

    if (Refund > 0)
    {
        EnergyChargeStacks = static_cast<uint8>(FMath::Min(
            M4EnergyAccelerator::MaxChargeStacks,
            static_cast<int32>(EnergyChargeStacks) + Refund));
        Char->ForceNetUpdate();
        if (!IsRunningDedicatedServer())
        {
            if (Char->IsLocallyControlled())
                UStatusEffectsComponent::Notify(Char);
            WakePresentationTick();
        }
    }
}

void UM4EnergyAcceleratorComponent::NotifySemiAutoShotHitEnemy(uint32 FireSequence)
{
    auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
    if (!Char || !Char->HasAuthority())
        return;

    if (bPendingSemiShotCheck && (FireSequence == 0 || FireSequence == PendingSemiShotSeq))
    {
        bPendingSemiShotHitEnemy = true;
        if (const UWorld* World = GetWorld())
            World->GetTimerManager().ClearTimer(SemiAutoMissTimer);
        bPendingSemiShotCheck = false;
        PendingSemiShotSeq = 0;
        PendingSemiShotCapturedStacks = 0;
        return;
    }

    // Anti-exploit guard: if a delayed remote hit arrives after the 0.45s miss refund already fired, reclaim the refunded stacks!
    if (LastRefundedSemiShotStacks > 0 && FireSequence != 0 && FireSequence == LastRefundedSemiShotSeq)
    {
        const int32 Reclaim = LastRefundedSemiShotStacks;
        LastRefundedSemiShotStacks = 0;
        LastRefundedSemiShotSeq = 0;
        EnergyChargeStacks = static_cast<uint8>(FMath::Max(0, static_cast<int32>(EnergyChargeStacks) - Reclaim));
        Char->ForceNetUpdate();
        if (!IsRunningDedicatedServer())
        {
            if (Char->IsLocallyControlled())
                UStatusEffectsComponent::Notify(Char);
            WakePresentationTick();
        }
    }
}

int32 UM4EnergyAcceleratorComponent::ConsumeStacksForSemiAutoShot(uint32 FireSequence)
{
    const int32 Captured = static_cast<int32>(EnergyChargeStacks);
    auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
    if (Char && Char->HasAuthority())
    {
        ClearPendingSemiAutoMissCheck();
        if (EnergyChargeStacks != 0)
        {
            EnergyChargeStacks = 0;
            Char->ForceNetUpdate();
        }
        // Arm server-authoritative 50% miss-retention check (one-shot timer, zero DS Tick overhead).
        const int32 PotentialRefund = FMath::FloorToInt(
            static_cast<float>(Captured) * M4EnergyAccelerator::SemiAutoMissRetentionRatio);
        if (PotentialRefund > 0 && Char->GetWorld())
        {
            bPendingSemiShotCheck = true;
            PendingSemiShotSeq = FireSequence;
            PendingSemiShotCapturedStacks = Captured;
            bPendingSemiShotHitEnemy = false;
            Char->GetWorld()->GetTimerManager().SetTimer(
                SemiAutoMissTimer, this, &UM4EnergyAcceleratorComponent::ResolveSemiAutoMissTimeout,
                M4EnergyAccelerator::SemiAutoMissResolveSeconds, false);
        }
    }
    else
    {
        EnergyChargeStacks = 0;
    }
    if (!IsRunningDedicatedServer())
    {
        if (Captured > 0 && Char && Char->IsLocallyControlled())
            UStatusEffectsComponent::Notify(Char);
        EnergySurge = 1.0f;
        WakePresentationTick();
    }
    return Captured;
}

void UM4EnergyAcceleratorComponent::PredictSemiAutoDischargeClient()
{
    const bool bHadStacks = (EnergyChargeStacks > 0);
    EnergyChargeStacks = 0;
    if (!IsRunningDedicatedServer())
    {
        if (bHadStacks)
        {
            if (auto* Char = Cast<AFPSGAMECharacter>(GetOwner()); Char && Char->IsLocallyControlled())
                UStatusEffectsComponent::Notify(Char);
        }
        EnergySurge = 1.0f;
        WakePresentationTick();
    }
}

void UM4EnergyAcceleratorComponent::ResetChargeStacksAuthority()
{
    CancelSemiAutoCharge();
    ClearPendingSemiAutoMissCheck();
    auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
    const bool bHadStacks = (EnergyChargeStacks != 0);
    if (bHadStacks)
    {
        EnergyChargeStacks = 0;
        if (Char && Char->HasAuthority())
            Char->ForceNetUpdate();
    }
    if (!IsRunningDedicatedServer())
    {
        if (bHadStacks && Char && Char->IsLocallyControlled())
            UStatusEffectsComponent::Notify(Char);
        WakePresentationTick();
    }
}

void UM4EnergyAcceleratorComponent::NotifyShot(bool bSemiAutoDischarge)
{
    if (IsRunningDedicatedServer() || GetNetMode() == NM_DedicatedServer)
        return;

    EnergySurge = bSemiAutoDischarge ? 1.0f : FMath::Clamp(EnergySurge + 0.55f, 0.f, 1.f);
    bWorldMeshesDirty = true;
    WakePresentationTick();
}

void UM4EnergyAcceleratorComponent::NotifyWorldWeaponChanged()
{
    if (IsRunningDedicatedServer() || GetNetMode() == NM_DedicatedServer)
        return;

    bWorldMeshesDirty = true;
    bNeedsVisualPush = true;
    RefreshCachedWorldMeshes();
    SetComponentTickEnabled(bLocalEquipped || HasActiveVisualTarget() || HasActiveRailTrails() || EnergySurge > 0.005f || bDischargeBurstActive || bChargingSemiAuto || bDischargeRecoilActive);
}

void UM4EnergyAcceleratorComponent::HandleOwnerDeath()
{
    bLocalChargingSemiAuto = false;
    LocalChargeStartTime = -1.0;
    LocalHoldChargeAlpha = 0.f;
    RemoteChargeStartClientTime = -1.0;
    ServerChargeStartTime = -1.0;
    CancelDischargeRecoil();
    ClearPendingSemiAutoMissCheck();

    auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
    const bool bHadStacks = (EnergyChargeStacks != 0);
    if (Char && Char->HasAuthority())
    {
        const bool bChanged = bHadStacks || bChargingSemiAuto;
        EnergyChargeStacks = 0;
        bChargingSemiAuto = false;
        if (bChanged)
            Char->ForceNetUpdate();
    }
    else
    {
        EnergyChargeStacks = 0;
        bChargingSemiAuto = false;
    }
    if (bHadStacks && !IsRunningDedicatedServer() && GetNetMode() != NM_DedicatedServer && Char && Char->IsLocallyControlled())
        UStatusEffectsComponent::Notify(Char);
    EnergySurge = 0.f;
    HideTransientVFX();
    FirstPersonMIDs = FM4EnergyMeshMIDSet();
    ThirdPersonMIDs.Reset();
    CachedWorldMeshes.Reset();
    CachedMagComp.Reset();
    MagBarMID = nullptr;
    LastMagSurge = -1.f;
    LastMagCharge = -1.f;
    LastMagSemi = -1.f;
    LastMagHold = -1.f;
    bNeedsVisualPush = false;
    SetComponentTickEnabled(HasActiveRailTrails());
}

bool UM4EnergyAcceleratorComponent::HasActiveVisualTarget() const
{
    auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
    if (Char && Char->IsLocallyControlled() && M4EnergyAccelerator::InstalledOn(Char->AKMViewmodel))
        return true;
    for (const TWeakObjectPtr<USkeletalMeshComponent>& WeakMesh : CachedWorldMeshes)
        if (WeakMesh.IsValid() && M4EnergyAccelerator::InstalledOn(WeakMesh.Get()))
            return true;
    return false;
}

void UM4EnergyAcceleratorComponent::RefreshCachedWorldMeshes()
{
    CachedWorldMeshes.Reset();
    bWorldMeshesDirty = false;
    auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
    if (!Char)
        return;

    TInlineComponentArray<USkeletalMeshComponent*> Skels(Char);
    for (USkeletalMeshComponent* Skel : Skels)
    {
        if (Skel && Skel != Char->AKMViewmodel && M4EnergyAccelerator::InstalledOn(Skel))
            CachedWorldMeshes.Add(Skel);
    }
}

void UM4EnergyAcceleratorComponent::PushParametersToMesh(USkeletalMeshComponent* Mesh, FM4EnergyMeshMIDSet& Cache,
    float Surge, float ChargeAlpha, float SemiReady, float HoldCharge, float AdsDim)
{
    if (!IsValid(Mesh) || !M4EnergyAccelerator::InstalledOn(Mesh))
        return;

    if (Cache.Mesh.Get() != Mesh)
    {
        Cache = FM4EnergyMeshMIDSet();
        Cache.Mesh = Mesh;
    }

    const bool bDirty = bNeedsVisualPush
        || FMath::Abs(Surge - Cache.LastSurge) > 0.015f
        || FMath::Abs(ChargeAlpha - Cache.LastCharge) > 0.005f
        || FMath::Abs(SemiReady - Cache.LastSemi) > 0.05f
        || FMath::Abs(HoldCharge - Cache.LastHold) > 0.008f
        || FMath::Abs(AdsDim - Cache.LastAdsDim) > 0.02f
        || !IsValid(Cache.PlasmaCore);
    if (!bDirty)
        return;

    if (auto* MID = EnsureSlotMID(Mesh, SlotPlasmaCore, Cache.PlasmaCore))
    {
        MID->SetScalarParameterValue(ParamEnergySurge, Surge);
        MID->SetScalarParameterValue(ParamChargeAlpha, ChargeAlpha);
        MID->SetScalarParameterValue(ParamSemiAutoReady, SemiReady);
        MID->SetScalarParameterValue(ParamHoldCharge, HoldCharge);
        MID->SetScalarParameterValue(ParamAdsDim, AdsDim);
    }
    if (auto* MID = EnsureSlotMID(Mesh, SlotArcLightning, Cache.ArcLightning))
    {
        MID->SetScalarParameterValue(ParamEnergySurge, Surge);
        MID->SetScalarParameterValue(ParamChargeAlpha, ChargeAlpha);
        MID->SetScalarParameterValue(ParamSemiAutoReady, SemiReady);
        MID->SetScalarParameterValue(ParamHoldCharge, HoldCharge);
        MID->SetScalarParameterValue(ParamAdsDim, AdsDim);
    }
    if (auto* MID = EnsureSlotMID(Mesh, SlotAccents, Cache.Accents))
    {
        MID->SetScalarParameterValue(ParamEnergySurge, Surge);
        MID->SetScalarParameterValue(ParamChargeAlpha, ChargeAlpha);
        MID->SetScalarParameterValue(ParamSemiAutoReady, SemiReady);
        MID->SetScalarParameterValue(ParamHoldCharge, HoldCharge);
    }

    Cache.LastSurge = Surge;
    Cache.LastCharge = ChargeAlpha;
    Cache.LastSemi = SemiReady;
    Cache.LastHold = HoldCharge;
    Cache.LastAdsDim = AdsDim;
}

void UM4EnergyAcceleratorComponent::PushParametersToMagazine(UStaticMeshComponent* MagComp,
    float Surge, float ChargeAlpha, float SemiReady, float HoldCharge)
{
    if (!IsValid(MagComp) || !MagComp->IsVisible())
        return;
    if (!M4EnergyAccelerator::IsEnergyMagazineMesh(MagComp->GetStaticMesh()))
        return;

    if (CachedMagComp.Get() != MagComp)
    {
        CachedMagComp = MagComp;
        MagBarMID = nullptr;
        LastMagSurge = -1.f;
        LastMagCharge = -1.f;
        LastMagSemi = -1.f;
        LastMagHold = -1.f;
    }

    if (!bNeedsVisualPush
        && FMath::Abs(Surge - LastMagSurge) <= 0.015f
        && FMath::Abs(ChargeAlpha - LastMagCharge) <= 0.005f
        && FMath::Abs(SemiReady - LastMagSemi) <= 0.05f
        && FMath::Abs(HoldCharge - LastMagHold) <= 0.008f
        && IsValid(MagBarMID))
        return;

    const int32 MatIdx = MagComp->GetMaterialIndex(SlotMagBar);
    if (MatIdx == INDEX_NONE)
        return;

    UMaterialInterface* Cur = MagComp->GetMaterial(MatIdx);
    if (!IsValid(MagBarMID) || Cur != MagBarMID)
    {
        MagBarMID = Cast<UMaterialInstanceDynamic>(Cur);
        if (!MagBarMID)
            MagBarMID = MagComp->CreateDynamicMaterialInstance(MatIdx, Cur);
    }
    if (IsValid(MagBarMID))
    {
        MagBarMID->SetScalarParameterValue(ParamEnergySurge, Surge);
        MagBarMID->SetScalarParameterValue(ParamChargeAlpha, ChargeAlpha);
        MagBarMID->SetScalarParameterValue(ParamSemiAutoReady, SemiReady);
        MagBarMID->SetScalarParameterValue(ParamHoldCharge, HoldCharge);
        LastMagSurge = Surge;
        LastMagCharge = ChargeAlpha;
        LastMagSemi = SemiReady;
        LastMagHold = HoldCharge;
    }
}

void UM4EnergyAcceleratorComponent::TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction)
{
    Super::TickComponent(DeltaTime, TickType, ThisTickFunction);

    if (IsRunningDedicatedServer() || GetNetMode() == NM_DedicatedServer)
    {
        SetComponentTickEnabled(false);
        return;
    }

    auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
    if (!Char || !Char->GetWorld())
    {
        SetComponentTickEnabled(false);
        return;
    }

    const float Now = Char->GetWorld()->GetTimeSeconds();
    if (bWorldMeshesDirty || Now >= NextWorldMeshScanTime)
    {
        RefreshCachedWorldMeshes();
        NextWorldMeshScanTime = Now + 1.5f;
    }

    EnergySurge = FMath::Max(0.f, EnergySurge - DeltaTime * 2.4f);

    const float ChargeAlpha = FMath::Clamp(
        static_cast<float>(EnergyChargeStacks) / static_cast<float>(M4EnergyAccelerator::MaxChargeStacks), 0.f, 1.f);
    const float SemiReady = bSemiAutoMode ? 1.f : 0.f;
    const float HoldCharge = GetHoldChargeAlpha();

    // Gentle 1P ADS dimming so even 100-stack + full 1.5s hold overcharged arcs never obscure precision aiming
    const float AdsAlpha = Char->IsLocallyControlled() ? FMath::Clamp(Char->GetWeaponADSFactor(), 0.f, 1.f) : 0.f;
    const float AdsDim1P = FMath::Lerp(1.0f, 0.52f, AdsAlpha);

    bool bAnyTarget = false;
    if (Char->IsLocallyControlled() && Char->bInventoryWeaponReady)
    {
        if (M4EnergyAccelerator::InstalledOn(Char->AKMViewmodel))
        {
            PushParametersToMesh(Char->AKMViewmodel, FirstPersonMIDs, EnergySurge, ChargeAlpha, SemiReady, HoldCharge, AdsDim1P);
            bAnyTarget = true;
        }
        if (Char->AKMViewmodel)
        {
            for (USceneComponent* Child : Char->AKMViewmodel->GetAttachChildren())
            {
                if (auto* SMComp = Cast<UStaticMeshComponent>(Child); SMComp && SMComp->IsVisible()
                    && M4EnergyAccelerator::IsEnergyMagazineMesh(SMComp->GetStaticMesh()))
                {
                    PushParametersToMagazine(SMComp, EnergySurge, ChargeAlpha, SemiReady, HoldCharge);
                    bAnyTarget = true;
                    break;
                }
            }
        }
    }

    if (ThirdPersonMIDs.Num() != CachedWorldMeshes.Num())
        ThirdPersonMIDs.SetNum(CachedWorldMeshes.Num());

    for (int32 i = 0; i < CachedWorldMeshes.Num(); ++i)
    {
        USkeletalMeshComponent* WM = CachedWorldMeshes[i].Get();
        if (IsValid(WM) && M4EnergyAccelerator::InstalledOn(WM))
        {
            PushParametersToMesh(WM, ThirdPersonMIDs[i], EnergySurge, ChargeAlpha, SemiReady, HoldCharge, 1.0f);
            bAnyTarget = true;
        }
    }

    UpdateDischargeVFXAndLight(Char, DeltaTime, HoldCharge, AdsAlpha);
    UpdateRailTrails(DeltaTime, AdsAlpha);

    bNeedsVisualPush = false;

    // Power-saving auto-sleep for remote/3P when surge, hold-charge, discharge burst, and 2.0s rail trails have all settled
    const bool bTransientActive = EnergySurge > 0.001f || HoldCharge > 0.001f || bLocalChargingSemiAuto || bChargingSemiAuto
        || bDischargeBurstActive || MuzzleFlashLightAlpha > 0.001f || HasActiveRailTrails() || bDischargeRecoilActive;
    if (!bAnyTarget || (!Char->IsLocallyControlled() && !bTransientActive))
    {
        SetComponentTickEnabled((Char->IsLocallyControlled() && bAnyTarget) || bTransientActive);
    }
}

void UM4EnergyAcceleratorComponent::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
    HideAllRailTrails();
    HandleOwnerDeath();
    Super::EndPlay(EndPlayReason);
}
