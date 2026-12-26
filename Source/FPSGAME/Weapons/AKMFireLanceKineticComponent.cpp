#include "AKMFireLanceKineticComponent.h"
#include "AKMFireLanceRotorComponent.h"
#include "AKMMW19Assets.h"
#include "AKMRedRidge.h"
#include "Animation/AnimSequence.h"
#include "GunsmithSystem.h"
#include "../Combat/CombatFormulaRuntime.h"
#include "../Combat/CombatStatusFormula.h"
#include "../Combat/RangedAttackQuery.h"
#include "../Combat/WeaponDamageTypes.h"
#include "../FPSGAMECharacter.h"
#include "../Monsters/FPSCombatHealthComponent.h"
#include "../Monsters/MonsterCombatComponent.h"
#include "../Movement/FPSCharacterMovementComponent.h"
#include "../Movement/HorseRiderComponent.h"
#include "../Movement/StableRidingHorse.h"
#include "../Multiplayer/ColdSteelAuthorityContext.h"
#include "../Multiplayer/ColdSteelPlayerState.h"
#include "../Skills/ColdSteelSpellFeedback.h"
#include "../Skills/FireMagicArea.h"
#include "../Skills/HolyLightTargets.h"
#include "../UI/ColdSteelInventoryTypes.h"
#include "../UI/ColdSteelStatusModel.h"
#include "Camera/CameraComponent.h"
#include "CollisionQueryParams.h"
#include "Components/CapsuleComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/GameInstance.h"
#include "Engine/OverlapResult.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/Character.h"
#include "GameFramework/GameStateBase.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "Misc/App.h"
#include "Net/UnrealNetwork.h"
#include "NiagaraComponent.h"
#include "NiagaraSystem.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"

namespace
{
    constexpr int32 BreakthroughPoolCapacity = 4;
    constexpr int32 RamImpactPoolCapacity = 4;
    const FName ParamProgress01(TEXT("Progress01"));
    const FName ParamIntensity(TEXT("Intensity"));
    const FName ParamThrottle01(TEXT("Throttle01"));
    const FName ParamUserIntensity(TEXT("User.Intensity"));
    const FName ParamUserScale(TEXT("User.Scale"));
    const FName ParamUserActive(TEXT("User.Active"));
    const FName ParamUserMounted(TEXT("User.Mounted"));
    const FName TagTransientFX(TEXT("WeaponTransientFX"));

    bool IsDedicatedServerComp(const UActorComponent* Comp)
    {
        if (!Comp || Comp->GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer() || !FApp::CanEverRender()) return true;
        if (const UWorld* W = Comp->GetWorld())
            if (const UGameInstance* GI = W->GetGameInstance(); GI && GI->IsDedicatedServerInstance()) return true;
        return false;
    }

    USoundAttenuation* GetFireLanceAttenuation(float FalloffCM)
    {
        static TMap<int32, TWeakObjectPtr<USoundAttenuation>> Cache;
        const int32 Key = FMath::Max(800, FMath::RoundToInt(FalloffCM / 100.f) * 100);
        if (auto* Found = Cache.Find(Key); Found && Found->IsValid())
            return Found->Get();
        USoundAttenuation* Atten = NewObject<USoundAttenuation>(GetTransientPackage());
        Atten->Attenuation.bAttenuate = true;
        Atten->Attenuation.bSpatialize = true;
        Atten->Attenuation.FalloffDistance = float(Key);
        Atten->AddToRoot();
        Cache.Add(Key, Atten);
        return Atten;
    }

    void ConfigureNoCostVFXComp(UPrimitiveComponent* Comp)
    {
        if (!Comp) return;
        Comp->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Comp->SetCastShadow(false);
        Comp->bReceivesDecals = false;
        Comp->bVisibleInRayTracing = false;
        Comp->bAffectDistanceFieldLighting = false;
        Comp->bAffectDynamicIndirectLighting = false;
        Comp->SetCanEverAffectNavigation(false);
        Comp->bUseAttachParentBound = false;
        Comp->LDMaxDrawDistance = 4500.f;
        Comp->SetCachedMaxDrawDistance(4500.f);
        Comp->ComponentTags.AddUnique(TagTransientFX);
    }

    void GatherHostileAreaTargets(AActor* Owner, const FVector& Center, float RadiusCM, TArray<AActor*>& OutTargets)
    {
        OutTargets.Reset();
        UWorld* World = Owner ? Owner->GetWorld() : nullptr;
        if (!World || RadiusCM <= 0.f) return;

        TArray<FOverlapResult> Overlaps;
        FCollisionObjectQueryParams ObjParams;
        ObjParams.AddObjectTypesToQuery(ECC_Pawn);
        ObjParams.AddObjectTypesToQuery(ECC_WorldDynamic);
        FCollisionQueryParams QueryParams(SCENE_QUERY_STAT(AKMFireLanceArea), false, Owner);
        World->OverlapMultiByObjectType(Overlaps, Center, FQuat::Identity, ObjParams, FCollisionShape::MakeSphere(RadiusCM), QueryParams);

        TSet<AActor*> Seen;
        for (const FOverlapResult& Ov : Overlaps)
        {
            AActor* Actor = Ov.GetActor();
            if (!IsValid(Actor) || Actor == Owner || Seen.Contains(Actor)) continue;
            Seen.Add(Actor);
            auto* Combat = Actor->FindComponentByClass<UMonsterCombatComponent>();
            if (!Combat || Combat->IsDead()) continue;
            if (HolyLightTargets::IsFriendly(Actor) || RangedAttackQuery::IsFriendlyUnit(Owner, Actor)) continue;
            FHitResult BlockHit;
            const FVector TargetPt = Actor->GetActorLocation() + FVector(0.f, 0.f, 65.f);
            if (FireMagic::TraceSurface(Owner, Center, TargetPt, BlockHit, true) && BlockHit.GetActor() != Actor)
                continue;
            OutTargets.Add(Actor);
        }
    }
}

UAKMFireLanceKineticComponent::UAKMFireLanceKineticComponent()
{
    SetIsReplicatedByDefault(true);
    PrimaryComponentTick.bCanEverTick = true;
    PrimaryComponentTick.bStartWithTickEnabled = false;
    PrimaryComponentTick.TickGroup = TG_PrePhysics;
}

void UAKMFireLanceKineticComponent::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
    Super::GetLifetimeReplicatedProps(OutLifetimeProps);
    DOREPLIFETIME(UAKMFireLanceKineticComponent, KineticState);
}

// ─────────────────────────────────────────────────────────────────────────────
// Pure Combat Tier Formulas
// ─────────────────────────────────────────────────────────────────────────────
bool UAKMFireLanceKineticComponent::Selected(const FString& Definition, const TMap<FString, FString>& Parts)
{
    return Definition == AKMRedRidge::Weapon && Parts.FindRef(AKMRedRidge::Slot) == AKMRedRidge::Id;
}

uint8 UAKMFireLanceKineticComponent::TierForSpeed(float SpeedCM)
{
    if (SpeedCM >= Tier4SpeedCM) return 4;
    if (SpeedCM >= Tier3SpeedCM) return 3;
    if (SpeedCM >= Tier2SpeedCM) return 2;
    if (SpeedCM >= Tier1SpeedCM) return 1;
    return 0;
}

double UAKMFireLanceKineticComponent::DamageScaleForTier(uint8 Tier)
{
    switch (Tier)
    {
    case 1: return 1.25; // 2.75x base AKM
    case 2: return 1.60; // 3.52x base AKM
    case 3: return 2.05; // 4.51x base AKM
    case 4: return 2.50; // 5.50x base AKM
    default: return 1.00;
    }
}

float UAKMFireLanceKineticComponent::Penetration(float BasePen, uint8 Tier)
{
    float Bonus = 0.f;
    switch (Tier)
    {
    case 1: Bonus = 0.15f; break;
    case 2: Bonus = 0.30f; break;
    case 3: Bonus = 0.45f; break;
    case 4: Bonus = 0.60f; break;
    default: break;
    }
    return Bonus > 0.f ? FMath::Clamp(BasePen + Bonus, 0.f, 1.f) : BasePen;
}

int32 UAKMFireLanceKineticComponent::ExtraTargets(uint8 Tier)
{
    if (Tier >= 4) return 4;
    if (Tier == 3) return 2;
    if (Tier == 2) return 1;
    return 0;
}

float UAKMFireLanceKineticComponent::ToughnessBonusForTier(uint8 Tier)
{
    if (Tier >= 4) return Tier4ToughnessDamage;
    if (Tier == 3) return Tier3ToughnessDamage;
    return -1.f;
}

void UAKMFireLanceKineticComponent::ApplyPhysical(FWeaponDamageParts& Damage, uint8 Tier)
{
    if (Tier == 0) return;
    const double Scale = DamageScaleForTier(Tier);
    Damage.BasePhysical *= Scale;
    Damage.AddedPhysical *= Scale;
}

// ─────────────────────────────────────────────────────────────────────────────
// Clock, Model & Velocity Sampling
// ─────────────────────────────────────────────────────────────────────────────
double UAKMFireLanceKineticComponent::ServerClock() const
{
    const UWorld* W = GetWorld();
    const AGameStateBase* GS = W ? W->GetGameState() : nullptr;
    return GS ? GS->GetServerWorldTimeSeconds() : (W ? W->GetTimeSeconds() : 0.);
}

const UColdSteelStatusModel* UAKMFireLanceKineticComponent::ResolveModel() const
{
    const auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
    if (!Char) return nullptr;
    if (Char->HasAuthority())
    {
        if (const UColdSteelStatusModel* Auth = ColdSteelAuthority::ForPawn(Char))
            return Auth;
        if (const UColdSteelStatusModel* Shadow = Char->GetNetShadowProfile())
            return Shadow;
    }
    if (Char->IsLocallyControlled() && Char->GetGameInstance())
        return Char->GetGameInstance()->GetSubsystem<UColdSteelStatusModel>();
    return nullptr;
}

bool UAKMFireLanceKineticComponent::HasNoAbilityCooldown() const
{
    const UColdSteelStatusModel* Model = ResolveModel();
    return Model && Model->HasNoAbilityCooldown();
}

float UAKMFireLanceKineticComponent::SampleLiveSpeedCM() const
{
    const auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
    if (!Char) return 0.f;
    // Mounted on horseback: directly read the warhorse's authoritative gallop velocity!
    if (const auto* Ride = Char->FindComponentByClass<UHorseRiderComponent>(); Ride && Ride->IsSeatedOnMount())
    {
        if (const AStableRidingHorse* Mount = Ride->GetMount())
            return FMath::Max(Mount->GetVelocity().Size2D(), Mount->GetVelocity().Size() * 0.90f);
    }
    if (bFootChargeMoving || ServerClock() < LocalState.ChargeUntil)
        return FootChargePeakSpeedCM;

    const FVector Vel = Char->GetVelocity();
    return FMath::Max(Vel.Size2D(), Vel.Size() * 0.90f);
}

// ─────────────────────────────────────────────────────────────────────────────
// Equipment, Mobility & Live State Queries
// ─────────────────────────────────────────────────────────────────────────────
void UAKMFireLanceKineticComponent::Equip(const FString& NewInstance)
{
    if (ActiveInstance == NewInstance) return;
    const auto* Pawn = Cast<APawn>(GetOwner());
    if (!Pawn || (!Pawn->HasAuthority() && !Pawn->IsLocallyControlled())) return;

    const double Now = ServerClock();
    ActiveInstance = NewInstance;
    LocalState.Instance = NewInstance;
    bFootChargeMoving = false;
    bLocalPredictedCharge = false;
    RamHitVictims.Reset();

    if (ActiveInstance.IsEmpty())
    {
        LocalState.FlywheelSpeed = 0.f;
        LocalState.PeakHoldUntil = 0.;
        LocalState.Tier = 0;
        LocalState.CriticalShots = 0;
        LocalState.CriticalUntil = 0.;
        LocalState.ChargeUntil = 0.;
        StopActiveChargeVFX();
    }

    if (auto* Char = Cast<AFPSGAMECharacter>(GetOwner()))
        if (auto* Move = Cast<UFPSCharacterMovementComponent>(Char->GetCharacterMovement()))
            Move->RefreshSpeedLimits();

    PublishState(Now, true);
}

void UAKMFireLanceKineticComponent::HandleOwnerDeath()
{
    if (!GetOwner() || !GetOwner()->HasAuthority()) return;
    bFootChargeMoving = false;
    bAirChargeUsed = false;
    bLocalPredictedCharge = false;
    RamHitVictims.Reset();
    AuthorityDashOpenUntil = 0.;
    LocalState.FlywheelSpeed = 0.f;
    LocalState.PeakHoldUntil = 0.;
    LocalState.Tier = 0;
    LocalState.CriticalShots = 0;
    LocalState.CriticalUntil = 0.;
    LocalState.ChargeUntil = 0.;
    LocalState.DragonSurgeUntil = 0.;
    StopActiveChargeVFX();
    PublishState(ServerClock(), true);
}

bool UAKMFireLanceKineticComponent::IsWeaponActiveForG() const
{
    const auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
    if (!Char || !Char->HasInventoryWeapon()) return false;
    if (const auto* Health = Char->FindComponentByClass<UFPSCombatHealthComponent>(); Health && Health->IsDead()) return false;
    if (const UColdSteelStatusModel* Model = ResolveModel())
    {
        if (Model->ActiveProductionTool()) return false;
        const FColdSteelItem* Eq = Model->ActiveFirearm();
        const UGunsmithSystem* G = Char->GetGameInstance() ? Char->GetGameInstance()->GetSubsystem<UGunsmithSystem>() : nullptr;
        if (!Eq || !G || !Selected(Eq->Definition, G->Installed(*Eq))) return false;
        return Eq->InstanceId == Char->GetActiveWeaponInstance();
    }
    return !ActiveInstance.IsEmpty() && ActiveInstance == Char->GetActiveWeaponInstance() && AKMRedRidge::InstalledOn(Char->AKMViewmodel);
}

bool UAKMFireLanceKineticComponent::AllowsSprintSlideFire(const AFPSGAMECharacter* Char)
{
    if (!Char) return false;
    const auto* Comp = Char->FindComponentByClass<UAKMFireLanceKineticComponent>();
    return Comp && Comp->IsWeaponActiveForG();
}

bool UAKMFireLanceKineticComponent::IsJetChargeActive() const
{
    return bFootChargeMoving || ServerClock() < LocalState.ChargeUntil;
}

bool UAKMFireLanceKineticComponent::IsJetChargeDashOpen() const
{
    if (!GetOwner() || !GetOwner()->HasAuthority()) return false;
    const double Now = ServerClock();
    return Now <= AuthorityDashOpenUntil || Now < LocalState.ChargeUntil + 0.35;
}

bool UAKMFireLanceKineticComponent::IsLanceThrustPresenting() const
{
    if (IsDedicatedServerComp(this) || bLanceThrustMounted || LanceThrustStartClock < 0.) return false;
    UAnimSequence* Clip = bLanceThrustHit ? BayonetHitAnim.Get() : BayonetMissAnim.Get();
    const float ClipLen = Clip ? FMath::Max(0.25f, Clip->GetPlayLength()) : 1.30f;
    const double Now = ServerClock();
    const float SrcTime = bLanceThrustHit
        ? (LanceThrustHitStartSourceTime + static_cast<float>(Now - LanceThrustHitClock) * LanceThrustPlayRate)
        : (static_cast<float>(Now - LanceThrustStartClock) * LanceThrustPlayRate);
    return SrcTime >= 0.f && SrcTime < ClipLen;
}

void UAKMFireLanceKineticComponent::CancelThrustPresentation()
{
    LanceThrustStartClock = -100.;
    LanceThrustStartLocalTime = -100.;
    bLanceThrustHit = false;
    LanceThrustHitClock = -100.;
    LanceThrustHitStartSourceTime = 0.f;
    RamImpactClock = -100.;
}

float UAKMFireLanceKineticComponent::ChargeFOVDelta() const
{
    return CurrentFovBoost;
}

bool UAKMFireLanceKineticComponent::EvaluateLanceThrustPose(
    float AdsAlpha, UAnimSequence*& OutClip, float& OutSourceTime, float& OutAlpha, bool& OutIsHit) const
{
    OutClip = nullptr;
    OutSourceTime = 0.f;
    OutAlpha = 0.f;
    OutIsHit = false;
    if (IsDedicatedServerComp(this) || bLanceThrustMounted || LanceThrustStartClock < 0.) return false;

    // Smoothly yield to ADS so iron-sight / optic alignment stays 100% pixel-true!
    const float HipScale = FMath::Square(1.f - FMath::Clamp(AdsAlpha, 0.f, 1.f));
    if (HipScale <= 1e-4f) return false;

    UAnimSequence* Clip = bLanceThrustHit ? BayonetHitAnim.Get() : BayonetMissAnim.Get();
    if (!Clip) Clip = BayonetMissAnim.Get() ? BayonetMissAnim.Get() : BayonetHitAnim.Get();
    if (!Clip) return false;

    const float ClipLen = FMath::Max(0.25f, Clip->GetPlayLength());
    const double Now = ServerClock();
    const float SrcTime = bLanceThrustHit
        ? (LanceThrustHitStartSourceTime + static_cast<float>(Now - LanceThrustHitClock) * LanceThrustPlayRate)
        : (static_cast<float>(Now - LanceThrustStartClock) * LanceThrustPlayRate);
    if (SrcTime < 0.f || SrcTime >= ClipLen) return false;

    // Clips start & finish on exact A_AKM_MW19_idle (f0 & f78), so a brisk 32 ms entry and
    // 110 ms tail handoff preserve full skeletal wrist/hand articulation without hand slip.
    const float Elapsed = static_cast<float>(Now - LanceThrustStartClock);
    const float In = FMath::SmoothStep(0.f, 0.032f, Elapsed);
    const float Out = FMath::SmoothStep(0.f, 0.110f, ClipLen - SrcTime);
    const float Alpha = FMath::Min(In, Out) * HipScale;
    if (Alpha <= 1e-4f) return false;

    OutClip = Clip;
    OutSourceTime = FMath::Clamp(SrcTime, 0.f, ClipLen);
    OutAlpha = Alpha;
    OutIsHit = bLanceThrustHit;
    return true;
}

bool UAKMFireLanceKineticComponent::GetLanceThrustCameraState(int32& OutMW19Role, float& OutSourceTime) const
{
    OutMW19Role = 0;
    OutSourceTime = 0.f;
    if (IsDedicatedServerComp(this) || bLanceThrustMounted || LanceThrustStartClock < 0.) return false;

    UAnimSequence* Clip = bLanceThrustHit ? BayonetHitAnim.Get() : BayonetMissAnim.Get();
    const float ClipLen = Clip ? FMath::Max(0.25f, Clip->GetPlayLength()) : 1.30f;
    const double Now = ServerClock();
    const float SrcTime = bLanceThrustHit
        ? (LanceThrustHitStartSourceTime + static_cast<float>(Now - LanceThrustHitClock) * LanceThrustPlayRate)
        : (static_cast<float>(Now - LanceThrustStartClock) * LanceThrustPlayRate);
    if (SrcTime < 0.f || SrcTime >= ClipLen) return false;

    OutMW19Role = bLanceThrustHit ? 14 : 13;
    OutSourceTime = FMath::Clamp(SrcTime, 0.f, ClipLen);
    return true;
}

bool UAKMFireLanceKineticComponent::EvaluateLanceThrustViewmodel(float /*AdsAlpha*/, FVector& OutLoc, FQuat& OutRot) const
{
    // Superseded by full 101-bone skeletal MW19 Bayonet Thrust (A_AKM_MW19_firelance_miss / _hit).
    OutLoc = FVector::ZeroVector;
    OutRot = FQuat::Identity;
    return false;
}

bool UAKMFireLanceKineticComponent::EvaluateLanceThrustCamera(float AdsAlpha, FVector& OutLoc, FRotator& OutRot, float& OutFovDelta) const
{
    // Authored camera rotation comes directly from native MW19 AKMMW19Camera Role 13/14 (zero double-apply).
    // This channel provides ONLY the aerodynamic jet FOV surge + crisp ram-impact recoil micro-punch!
    OutLoc = FVector::ZeroVector;
    OutRot = FRotator::ZeroRotator;
    OutFovDelta = CurrentFovBoost;
    if (IsDedicatedServerComp(this) || LanceThrustStartClock < 0.)
        return FMath::Abs(OutFovDelta) > 0.01f;

    const double Now = ServerClock();
    const float T = static_cast<float>(Now - LanceThrustStartClock);
    const float AdsEase = 1.f - 0.65f * FMath::Clamp(AdsAlpha, 0.f, 1.f);

    float FovArc = CurrentFovBoost;
    if (T >= 0.f && T < 0.55f)
    {
        // Slight anticipatory FOV tighten during pullback (0..0.14s) then crisp rush widen at thrust snap
        const float PreTight = (T < 0.14f) ? -1.8f * FMath::Sin((T / 0.14f) * PI) : 0.f;
        FovArc += PreTight;
    }

    float Pitch = 0.f, Roll = 0.f;
    if (RamImpactClock > 0.)
    {
        const float RT = static_cast<float>(Now - RamImpactClock);
        if (RT >= 0.f && RT < 0.22f)
        {
            const float Hit = FMath::Sin((RT / 0.22f) * PI) * FMath::Exp(-RT * 7.5f);
            Pitch += 1.6f * Hit;
            Roll  -= 1.3f * Hit;
            FovArc -= 2.2f * Hit;
        }
    }

    OutRot = FRotator(Pitch * AdsEase, 0.f, Roll * AdsEase);
    OutFovDelta = FovArc;
    return !OutRot.IsNearlyZero() || FMath::Abs(OutFovDelta) > 0.01f;
}

float UAKMFireLanceKineticComponent::LiveFlywheelSpeedCM() const
{
    const double Now = ServerClock();
    if (Now < LocalState.ChargeUntil) return FootChargePeakSpeedCM;
    if (LocalState.CriticalShots > 0 && Now < LocalState.CriticalUntil)
        return FMath::Max(LocalState.FlywheelSpeed, Tier4SpeedCM);
    const APawn* Pawn = Cast<APawn>(GetOwner());
    const bool bSimProxy = Pawn && !Pawn->HasAuthority() && !Pawn->IsLocallyControlled();
    if (bSimProxy)
    {
        const float TierFloor = LocalState.Tier >= 4 ? Tier4SpeedCM
            : LocalState.Tier == 3 ? Tier3SpeedCM
            : LocalState.Tier == 2 ? Tier2SpeedCM
            : LocalState.Tier == 1 ? Tier1SpeedCM : 0.f;
        return FMath::Max(TierFloor, (Now <= LocalState.PeakHoldUntil) ? LocalState.FlywheelSpeed : 0.f);
    }
    if (Now <= LocalState.PeakHoldUntil)
        return LocalState.FlywheelSpeed;
    const float Decayed = LocalState.FlywheelSpeed - float((Now - LocalState.PeakHoldUntil) * FlywheelDecayPerSec);
    return FMath::Max(0.f, Decayed);
}

uint8 UAKMFireLanceKineticComponent::LiveKineticTier() const
{
    const double Now = ServerClock();
    if (Now < LocalState.ChargeUntil || (LocalState.CriticalShots > 0 && Now < LocalState.CriticalUntil))
        return 4;
    const APawn* Pawn = Cast<APawn>(GetOwner());
    if (Pawn && !Pawn->HasAuthority() && !Pawn->IsLocallyControlled())
        return LocalState.Tier;
    return TierForSpeed(LiveFlywheelSpeedCM());
}

float UAKMFireLanceKineticComponent::PeakHoldFraction() const
{
    const double Now = ServerClock();
    if (Now >= LocalState.PeakHoldUntil || LocalState.FlywheelSpeed < Tier1SpeedCM) return 0.f;
    return FMath::Clamp(float((LocalState.PeakHoldUntil - Now) / PeakHoldSeconds), 0.f, 1.f);
}

int32 UAKMFireLanceKineticComponent::LiveCriticalShots() const
{
    return ServerClock() < LocalState.CriticalUntil ? int32(LocalState.CriticalShots) : 0;
}

float UAKMFireLanceKineticComponent::CriticalRemainingSeconds() const
{
    if (LocalState.CriticalShots == 0) return 0.f;
    return FMath::Max(0.f, float(LocalState.CriticalUntil - ServerClock()));
}

float UAKMFireLanceKineticComponent::DragonSurgeRemainingSeconds() const
{
    return FMath::Max(0.f, float(LocalState.DragonSurgeUntil - ServerClock()));
}

float UAKMFireLanceKineticComponent::CooldownRemainingSeconds() const
{
    if (HasNoAbilityCooldown()) return 0.f;
    return FMath::Max(0.f, float(LocalState.CooldownUntil - ServerClock()));
}

float UAKMFireLanceKineticComponent::CooldownFraction() const
{
    const float Rem = CooldownRemainingSeconds();
    return Rem > 0.f ? FMath::Clamp(Rem / ChargeCooldown, 0.f, 1.f) : 0.f;
}

void UAKMFireLanceKineticComponent::GetRotorTelemetry(float& OutSpinDegPerSec, float& OutCoreHeat01, float& OutMachAlpha, float& OutOverload01) const
{
    const uint8 T = LiveKineticTier();
    const float Spd = LiveFlywheelSpeedCM();
    const float Norm = FMath::Clamp(Spd / Tier4SpeedCM, 0.f, 1.25f);
    switch (T)
    {
    case 4: OutSpinDegPerSec = 3200.f; OutCoreHeat01 = 1.00f; break;
    case 3: OutSpinDegPerSec = 2400.f; OutCoreHeat01 = 0.84f; break;
    case 2: OutSpinDegPerSec = 1650.f; OutCoreHeat01 = 0.62f; break;
    case 1: OutSpinDegPerSec = 900.f;  OutCoreHeat01 = 0.42f; break;
    default: OutSpinDegPerSec = FMath::Lerp(320.f, 760.f, FMath::Clamp(Spd / Tier1SpeedCM, 0.f, 1.f)); OutCoreHeat01 = 0.25f; break;
    }
    const bool bCharging = IsJetChargeActive();
    OutMachAlpha = bCharging ? 1.0f : (T >= 4 ? 0.92f : T == 3 ? FMath::Clamp(0.42f + 0.45f * ((Spd - Tier3SpeedCM) / (Tier4SpeedCM - Tier3SpeedCM)), 0.40f, 0.85f) : 0.f);
    OutOverload01 = (T >= 4 || bCharging || Norm >= 1.f) ? 1.f : 0.f;
}

// ─────────────────────────────────────────────────────────────────────────────
// Firing Commit & Authoritative Post-Hit (4 m Rear Breakthrough + Kill Refund!)
// ─────────────────────────────────────────────────────────────────────────────
uint8 UAKMFireLanceKineticComponent::CommitShot(const FString& Instance, bool* OutConsumedCritical)
{
    if (OutConsumedCritical) *OutConsumedCritical = false;
    if (ActiveInstance.IsEmpty() || ActiveInstance != Instance) return 0;

    const double Now = ServerClock();
    // Refresh live velocity right at shot timestamp so sudden slide/jump/charge spikes always count!
    const float LiveSpd = SampleLiveSpeedCM();
    const float CurFly = LiveFlywheelSpeedCM();
    if (LiveSpd >= CurFly)
    {
        LocalState.FlywheelSpeed = FMath::Min(1600.f, LiveSpd);
        LocalState.PeakHoldUntil = Now + PeakHoldSeconds;
    }
    else
    {
        LocalState.FlywheelSpeed = CurFly;
    }

    uint8 ShotTier = TierForSpeed(LocalState.FlywheelSpeed);
    bool bConsumedCrit = false;

    if (LocalState.CriticalShots > 0 && Now < LocalState.CriticalUntil)
    {
        ShotTier = 4;
        bConsumedCrit = true;
        --LocalState.CriticalShots;
        if (LocalState.CriticalShots == 0)
            LocalState.CriticalUntil = 0.;
        PublishState(Now, true);
    }
    else if (Now < LocalState.ChargeUntil)
    {
        ShotTier = 4;
    }

    if (OutConsumedCritical) *OutConsumedCritical = bConsumedCrit;
    return ShotTier;
}

void UAKMFireLanceKineticComponent::OnAuthoritativeWeaponHit(
    AActor* Victim, const FHitResult& Hit, const FVector& ShotDir,
    float ShotBaseDamage, uint8 KineticTier, bool bKilledTarget)
{
    AActor* Owner = GetOwner();
    if (!Owner || !Owner->HasAuthority() || KineticTier < 2 || !IsValid(Victim)) return;
    if (HolyLightTargets::IsFriendly(Victim) || RangedAttackQuery::IsFriendlyUnit(Owner, Victim)) return;

    // 1) Tier 2+ kill refunds 2.0 s of G-key Jet-Lance Charge cooldown!
    if (bKilledTarget)
        ReduceCooldown(KillCooldownRefund, true);

    float MagicAtk = 35.f, CritChance = 15.f, CritBonus = 0.5f, MagicBonus = 0.f;
    if (const UColdSteelStatusModel* Model = ResolveModel())
    {
        MagicAtk = FMath::Max(15.f, Model->Derived(TEXT("magicAttack")));
        CritChance = FMath::Clamp(Model->Derived(TEXT("critRate")), 0.f, 100.f);
        CritBonus = FMath::Max(0.f, Model->Derived(TEXT("critDamage")) / 100.f);
        MagicBonus = FMath::Max(0.f, Model->Derived(TEXT("magicDamageBonus")) / 100.f);
    }

    // 2) Tier 2+: Burn DoT (1 stack at T2, 2 stacks at T3+)
    if (auto* Status = UCombatStatusFormula::GetOrAdd(Victim))
        Status->AddBurn(Owner, MagicAtk, KineticTier >= 3 ? 2 : 1, 5.0f, 0.45f, 0.5f);

    // 3) Tier 4 Critical Jousting Lance: 4.0 m Rear-Exit Molten Breakthrough Flame Plume!
    if (KineticTier >= 4 && ShotBaseDamage > 0.f)
    {
        const FVector Dir = ShotDir.GetSafeNormal(SMALL_NUMBER, Owner->GetActorForwardVector());
        const FVector ExitOrigin = (Hit.ImpactPoint.IsNearlyZero() ? Victim->GetActorLocation() + FVector(0.f, 0.f, 65.f) : FVector(Hit.ImpactPoint)) + Dir * 28.f;
        const float BlastDamage = FMath::Max(12.f, ShotBaseDamage * BreakthroughDamageScale + MagicAtk * 0.65f);
        const float CosHalf = FMath::Cos(FMath::DegreesToRadians(BreakthroughHalfAngleDeg));
        APawn* OwnerPawn = Cast<APawn>(Owner);

        TArray<AActor*> Candidates;
        GatherHostileAreaTargets(Owner, ExitOrigin, BreakthroughRangeCM, Candidates);
        for (AActor* T : Candidates)
        {
            if (!IsValid(T) || T == Victim) continue;
            const FVector ToT = (T->GetActorLocation() + FVector(0.f, 0.f, 65.f)) - ExitOrigin;
            const float Dist = ToT.Size();
            if (Dist > BreakthroughRangeCM) continue;
            const float Dot = FVector::DotProduct(Dir, ToT.GetSafeNormal());
            if (Dist > 85.f && Dot < CosHalf) continue;
            if (Dist <= 85.f && Dot < 0.10f) continue;

            auto* Combat = T->FindComponentByClass<UMonsterCombatComponent>();
            if (!Combat || Combat->IsDead()) continue;

            bool bCrit = false;
            const CombatFormulaRuntime::MagicHit MagicCtx{CritChance, CritBonus, 0.25f, MagicBonus, &bCrit, false};
            TGuardValue<const CombatFormulaRuntime::MagicHit*> MagicScope(CombatFormulaRuntime::ActiveMagicHit, &MagicCtx);
            auto Deal = [&]()
            {
                return UGameplayStatics::ApplyDamage(
                    T, BlastDamage, OwnerPawn ? OwnerPawn->GetController() : nullptr, Owner, UBurnStatusMagicDamage::StaticClass());
            };
            const float Applied = Combat->ApplyHitWithToughnessScale(1.f, Deal, -1.f, 90.f);
            if (Applied > 0.f)
            {
                if (OwnerPawn)
                    ColdSteelSpellFeedback::NotifyHit(OwnerPawn, T, Applied, *Combat, bCrit, true, EStaffSpellElement::Fire);
                if (!Combat->IsDead())
                {
                    if (auto* St = UCombatStatusFormula::GetOrAdd(T))
                        St->AddBurn(Owner, MagicAtk, 2, 5.0f, 0.45f, 0.5f);
                }
            }
        }
        MulticastPlayBreakthrough(ExitOrigin, Dir);
    }
}

void UAKMFireLanceKineticComponent::MulticastPlayBreakthrough_Implementation(FVector_NetQuantize10 ExitOrigin, FVector_NetQuantizeNormal ExitDir)
{
    if (IsDedicatedServerComp(this)) return;
    SpawnBreakthroughLocal(FVector(ExitOrigin), FVector(ExitDir));
}

// ─────────────────────────────────────────────────────────────────────────────
// Active G-Key: Jet-Lance Charge (Foot/Air) OR Mounted Horseback Dragon Surge!
// ─────────────────────────────────────────────────────────────────────────────
bool UAKMFireLanceKineticComponent::CanTriggerCharge() const
{
    const auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
    if (!Char || !IsWeaponActiveForG()) return false;
    if (Char->IsTraversing() || Char->IsDodging()) return false;
    if (const auto* Move = Cast<UFPSCharacterMovementComponent>(Char->GetCharacterMovement()); Move && Move->IsBipodMovementLocked())
        return false;
    const double Now = ServerClock();
    if (Now < LocalState.ChargeUntil) return false;
    if (!HasNoAbilityCooldown() && Now < LocalState.CooldownUntil) return false;
    const auto* Ride = Char->FindComponentByClass<UHorseRiderComponent>();
    const bool bMounted = Ride && Ride->IsSeatedOnMount();
    if (!bMounted)
    {
        if (Ride && Ride->Transferring()) return false;
        const auto* Move = Char->GetCharacterMovement();
        if (Move && Move->IsFalling() && bAirChargeUsed) return false;
    }
    return true;
}

void UAKMFireLanceKineticComponent::Trigger()
{
    auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
    if (!Char || !IsWeaponActiveForG()) return;
    if (!CanTriggerCharge())
    {
        if (Char->IsLocallyControlled())
        {
            if (auto* M = Char->GetGameInstance() ? Char->GetGameInstance()->GetSubsystem<UColdSteelStatusModel>() : nullptr)
            {
                if (CooldownRemainingSeconds() > 0.f)
                    M->PostNotice(TEXT("喷气突进冷却中"), FString::Printf(TEXT("剩余 %.1f s"), CooldownRemainingSeconds()));
                else if (bAirChargeUsed)
                    M->PostNotice(TEXT("滞空突进已耗尽"), TEXT("落地后重置空中喷气突进"));
            }
        }
        return;
    }

    const auto* Ride = Char->FindComponentByClass<UHorseRiderComponent>();
    const bool bMounted = Ride && Ride->IsSeatedOnMount();
    FVector AimDir = Char->FirstPersonCamera ? Char->FirstPersonCamera->GetForwardVector() : Char->GetBaseAimRotation().Vector();
    AimDir = AimDir.GetSafeNormal2D();
    if (AimDir.IsNearlyZero()) AimDir = Char->GetActorForwardVector().GetSafeNormal2D();

    if (Char->HasAuthority())
    {
        ActivateJetChargeAuthority(AimDir, bMounted);
    }
    else
    {
        // Zero-latency client prediction for foot/air jet charge (uses EFPSMeleeMove::FireLanceJetCharge!)
        if (!bMounted)
        {
            const double Now = ServerClock();
            if (Char->IsSliding()) Char->ApplyNetSlideFlag(false, false);
            if (const auto* Move = Char->GetCharacterMovement(); Move && Move->IsFalling())
                bAirChargeUsed = true;
            bFootChargeMoving = true;
            FootChargeDir = AimDir;
            FootChargeElapsed = 0.f;
            FootChargeMovedCM = 0.f;
            LocalState.ChargeUntil = Now + FootChargeDuration;
            LocalState.FlywheelSpeed = FootChargePeakSpeedCM;
            LocalState.PeakHoldUntil = Now + FootChargeDuration + PeakHoldSeconds;
            LocalState.Tier = 4;
            bLocalPredictedCharge = true;
            if (auto* Move = Cast<UFPSCharacterMovementComponent>(Char->GetCharacterMovement()))
                Move->BeginMeleeLungeRequest(EFPSMeleeMove::FireLanceJetCharge, AimDir);
            StartChargePresentation(AimDir, false);
            SetComponentTickEnabled(true);
        }
        else
        {
            bLocalPredictedCharge = true;
            StartChargePresentation(AimDir, true);
        }
        ServerTriggerJetCharge(AimDir, bMounted);
    }
}

void UAKMFireLanceKineticComponent::ServerTriggerJetCharge_Implementation(FVector_NetQuantizeNormal ClientAimDir, bool bClientMounted)
{
    FVector Dir = FVector(ClientAimDir);
    if (Dir.ContainsNaN() || Dir.GetSafeNormal2D().IsNearlyZero())
        Dir = GetOwner() ? GetOwner()->GetActorForwardVector().GetSafeNormal2D() : FVector::ForwardVector;
    else
        Dir = Dir.GetSafeNormal2D();

    if (!ActivateJetChargeAuthority(Dir, bClientMounted))
        ClientJetChargeRejected();
}

void UAKMFireLanceKineticComponent::ClientJetChargeRejected_Implementation()
{
    bFootChargeMoving = false;
    bLocalPredictedCharge = false;
    LocalState = KineticState;
    StopActiveChargeVFX();
    if (auto* Char = Cast<AFPSGAMECharacter>(GetOwner()); Char && Char->IsLocallyControlled())
    {
        if (auto* M = Char->GetGameInstance() ? Char->GetGameInstance()->GetSubsystem<UColdSteelStatusModel>() : nullptr)
            M->PostNotice(TEXT("无法喷气突进"), TEXT("冷却中或动作被阻断"));
    }
}

void UAKMFireLanceKineticComponent::TriggerLocalRamHitSwitch(double Now)
{
    if (IsDedicatedServerComp(this) || LanceThrustStartClock < 0.) return;
    RamImpactClock = Now;
    if (bLanceThrustHit) return;
    const float CurSrc = static_cast<float>(Now - LanceThrustStartClock) * LanceThrustPlayRate;
    bLanceThrustHit = true;
    LanceThrustHitClock = Now;
    // Within f0..f14 (<= 0.240s), A and D are bit-identical -> keep exact continuous clock (0.000 cm pop!).
    // If hitting a distant enemy later mid-dash, jump cleanly into D's impact snap (f13 = 0.217s) so
    // FPSGunplayAnimInstance crossfades smoothly in grip-space (65 ms) into the straight-ahead impale brace!
    LanceThrustHitStartSourceTime = (CurSrc <= 0.240f) ? FMath::Max(0.f, CurSrc) : 0.217f;
}

void UAKMFireLanceKineticComponent::ClientNotifyRamImpact_Implementation()
{
    TriggerLocalRamHitSwitch(ServerClock());
}

void UAKMFireLanceKineticComponent::MulticastPlayRamImpact_Implementation(FVector_NetQuantize10 ImpactPos, FVector_NetQuantizeNormal ImpactNormal)
{
    if (IsDedicatedServerComp(this) || !GetWorld()) return;
    const auto* Pawn = Cast<APawn>(GetOwner());
    const bool bLocalOwner = Pawn && Pawn->IsLocallyControlled();
    const double WorldNow = GetWorld()->GetTimeSeconds();
    if (bLocalOwner && (WorldNow - LastLocalRamImpactTime) < 0.25)
        return; // Already predicted at 0 ms on local client — zero double-burst!
    SpawnRamImpactLocal(FVector(ImpactPos), FVector(ImpactNormal), true);
}

void UAKMFireLanceKineticComponent::SpawnBayonetContactSparkBurst(const FVector& ImpactPos, const FVector& ImpactNormal)
{
    if (IsDedicatedServerComp(this) || !GetWorld()) return;
    SpawnRamImpactLocal(ImpactPos, ImpactNormal, false);
}

bool UAKMFireLanceKineticComponent::ActivateJetChargeAuthority(const FVector& AimDir, bool /*bMountedHint*/)
{
    auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
    if (!Char || !Char->HasAuthority() || ActiveInstance.IsEmpty() || !CanTriggerCharge()) return false;

    const double Now = ServerClock();
    const auto* Ride = Char->FindComponentByClass<UHorseRiderComponent>();
    AStableRidingHorse* Mount = (Ride && Ride->IsSeatedOnMount()) ? Ride->GetMount() : nullptr;
    const bool bMounted = IsValid(Mount);

    // 1) Instant 2-round reserve-to-magazine refill (Listen Host vs Remote Guest clean split!)
    if (!Char->IsLocallyControlled())
    {
        if (auto* PS = Char->GetPlayerState<AColdSteelPlayerState>())
            PS->RefillFireLanceReserveRounds(Char, ActiveInstance, ChargeRefillRounds);
    }
    else if (auto* Model = Char->GetGameInstance() ? Char->GetGameInstance()->GetSubsystem<UColdSteelStatusModel>() : nullptr)
    {
        Model->ConsumeAmmo(ChargeRefillRounds, false, true, 0);
    }

    // 2) Cooldown, flywheel peak lock, and pulse serial (strictly server-owned!)
    LocalState.CooldownUntil = HasNoAbilityCooldown() ? 0. : (Now + ChargeCooldown);
    LocalState.FlywheelSpeed = FootChargePeakSpeedCM;
    LocalState.PeakHoldUntil = Now + (bMounted ? MountedDragonDuration : FootChargeDuration) + PeakHoldSeconds;
    LocalState.Tier = 4;
    ++LocalState.PulseSerial;
    LocalState.bLastPulseMounted = bMounted;
    LocalState.LastChargeDir = AimDir;

    if (bMounted)
    {
        // Mounted Mode: 2.5 s Horseback "火龙冲锋" (+35% horse speed, 0 horse stamina drain, 2 Critical Lance Shots!)
        LocalState.DragonSurgeUntil = Now + MountedDragonDuration;
        LocalState.CriticalShots = 2;
        LocalState.CriticalUntil = Now + MountedCriticalWindow;
        Mount->ApplyFireLanceDragonSurge(MountedDragonDuration, MountedDragonSpeedScale);
    }
    else
    {
        // Foot / Mid-Air Mode: 9.5 m Rocket-Lance Charge + 1 Critical Lance Shot!
        if (Char->IsSliding()) Char->ApplyNetSlideFlag(false, false);
        if (const auto* Move = Char->GetCharacterMovement(); Move && Move->IsFalling())
            bAirChargeUsed = true;
        LocalState.ChargeUntil = Now + FootChargeDuration;
        LocalState.CriticalShots = 1;
        LocalState.CriticalUntil = Now + FootChargeDuration + FootCriticalWindow;
        AuthorityDashOpenUntil = Now + FootChargeDuration + 0.55;
        bFootChargeMoving = true;
        FootChargeDir = AimDir;
        FootChargeElapsed = 0.f;
        FootChargeMovedCM = 0.f;
        RamHitVictims.Reset();
    }

    PublishState(Now, true);

    if (!IsDedicatedServerComp(this))
    {
        PresentedPulseSerial = LocalState.PulseSerial;
        StartChargePresentation(AimDir, bMounted);
    }
    return true;
}

void UAKMFireLanceKineticComponent::ReduceCooldown(float Seconds, bool bNotifyFlash)
{
    if (Seconds <= 0.f || !GetOwner() || !GetOwner()->HasAuthority()) return;
    const double Now = ServerClock();
    if (LocalState.CooldownUntil <= Now) return;
    LocalState.CooldownUntil = FMath::Max(Now, LocalState.CooldownUntil - double(Seconds));
    if (bNotifyFlash) ++LocalState.SlotFlashSerial;
    PublishState(Now, true);
}

// ─────────────────────────────────────────────────────────────────────────────
// Foot / Mid-Air Jet-Lance Charge Step & Ramming Sweep
// ─────────────────────────────────────────────────────────────────────────────
void UAKMFireLanceKineticComponent::ExecuteFootChargeStep(float DeltaSeconds, double Now)
{
    auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
    auto* Move = Char ? Cast<UFPSCharacterMovementComponent>(Char->GetCharacterMovement()) : nullptr;
    if (!Char || !Move)
    {
        bFootChargeMoving = false;
        return;
    }

    const float PrevElapsed = FootChargeElapsed;
    FootChargeElapsed = FMath::Min(FootChargeDuration, FootChargeElapsed + DeltaSeconds);
    // Smooth snappy S-curve burst (fast acceleration -> blazing cruise -> clean controlled release)
    auto CurveAt = [](float T) -> float
    {
        const float U = FMath::Clamp(T / FootChargeDuration, 0.f, 1.f);
        return FMath::Pow(U, 0.82f) * (1.f - 0.12f * U * U) / 0.88f;
    };
    const float TargetDist = FMath::Min(FootChargeDistanceCM, CurveAt(FootChargeElapsed) * FootChargeDistanceCM);
    const float StepDist = FMath::Max(0.f, TargetDist - FootChargeMovedCM);
    const bool bFinishing = (FootChargeElapsed >= FootChargeDuration - KINDA_SMALL_NUMBER);

    // Local owner (Standalone / Listen Host / Autonomous Client) drives predicted sweep;
    // Remote server replays exact steps through UFPSCharacterMovementComponent::ApplyMeleeMoveRequest!
    const bool bDriveMovement = Char->IsLocallyControlled();
    if (bDriveMovement && StepDist > 0.05f)
    {
        const FVector Moved = Move->ApplyShieldChargeStep(FootChargeDir, StepDist, bFinishing, true);
        const float ForwardMoved = FMath::Max(0.f, FVector::DotProduct(Moved, FootChargeDir));
        FootChargeMovedCM += ForwardMoved;
        if (!Char->HasAuthority())
            Move->RecordMeleeLungeStep(ForwardMoved);

        // Preserve smooth horizontal air carry if dashing off a ledge / mid-air!
        if (Move->IsFalling())
        {
            Move->Velocity.X = FootChargeDir.X * 680.f;
            Move->Velocity.Y = FootChargeDir.Y * 680.f;
            Move->Velocity.Z = FMath::Max(Move->Velocity.Z, -120.f); // Brief anti-gravity jet lift!
            Move->UpdateComponentVelocity();
        }

        // True head-on solid wall or immovable Boss stops the charge cleanly
        if (StepDist >= 10.f && ForwardMoved < StepDist * 0.20f)
            bFootChargeMoving = false;
    }
    else if (!bDriveMovement)
    {
        FootChargeMovedCM = TargetDist;
    }

    // Authoritative ramming damage + knockback + 200 poise break on enemies along the jet-lance path!
    if (Char->HasAuthority())
        SweepFootChargeRamAuthority(Char->GetActorLocation(), FootChargeDir);
    else if (Char->IsLocallyControlled() && !bLanceThrustHit)
    {
        // Zero-latency client prediction for A (miss) -> D (hit) bayonet impale switch + AAA spark burst on NM_Client!
        TArray<AActor*> PredVictims;
        GatherHostileAreaTargets(Char, Char->GetActorLocation() + FootChargeDir * 45.f, FootChargeRamRadiusCM, PredVictims);
        if (!PredVictims.IsEmpty())
        {
            TriggerLocalRamHitSwitch(Now);
            if (const AActor* First = PredVictims[0]; IsValid(First) && GetWorld())
            {
                const FVector PredPos = FMath::Lerp(Char->GetActorLocation(), First->GetActorLocation(), 0.58f) + FVector(0.f, 0.f, 28.f);
                LastLocalRamImpactTime = GetWorld()->GetTimeSeconds();
                SpawnRamImpactLocal(PredPos, -FootChargeDir, true);
            }
        }
    }

    if (bFinishing || Now >= LocalState.ChargeUntil || PrevElapsed >= FootChargeDuration)
        bFootChargeMoving = false;
}

void UAKMFireLanceKineticComponent::SweepFootChargeRamAuthority(const FVector& Center, const FVector& Dir)
{
    AActor* Owner = GetOwner();
    if (!Owner || !Owner->HasAuthority()) return;
    APawn* OwnerPawn = Cast<APawn>(Owner);

    float PhysAtk = 45.f, MagicAtk = 35.f, CritChance = 15.f, CritBonus = 0.5f, MagicBonus = 0.f;
    if (const UColdSteelStatusModel* Model = ResolveModel())
    {
        PhysAtk = FMath::Max(15.f, Model->Derived(TEXT("physicalAttack")));
        MagicAtk = FMath::Max(15.f, Model->Derived(TEXT("magicAttack")));
        CritChance = FMath::Clamp(Model->Derived(TEXT("critRate")), 0.f, 100.f);
        CritBonus = FMath::Max(0.f, Model->Derived(TEXT("critDamage")) / 100.f);
        MagicBonus = FMath::Max(0.f, Model->Derived(TEXT("magicDamageBonus")) / 100.f);
    }
    const float RamDmg = 65.f + PhysAtk * 0.60f + MagicAtk * 0.55f;

    TArray<AActor*> Victims;
    GatherHostileAreaTargets(Owner, Center + Dir * 45.f, FootChargeRamRadiusCM, Victims);
    for (AActor* Victim : Victims)
    {
        if (!IsValid(Victim) || RamHitVictims.Contains(Victim)) continue;
        RamHitVictims.Add(Victim);

        auto* Combat = Victim->FindComponentByClass<UMonsterCombatComponent>();
        if (!Combat || Combat->IsDead()) continue;

        bool bCrit = false;
        const CombatFormulaRuntime::MagicHit MagicCtx{CritChance, CritBonus, 0.20f, MagicBonus, &bCrit, false};
        TGuardValue<const CombatFormulaRuntime::MagicHit*> MagicScope(CombatFormulaRuntime::ActiveMagicHit, &MagicCtx);
        auto Deal = [&]()
        {
            return UGameplayStatics::ApplyDamage(
                Victim, RamDmg, OwnerPawn ? OwnerPawn->GetController() : nullptr, Owner, UBurnStatusMagicDamage::StaticClass());
        };
        const float Applied = Combat->ApplyHitWithToughnessScale(1.f, Deal, -1.f, FootChargeRamToughness);
        if (Applied > 0.f)
        {
            if (OwnerPawn)
                ColdSteelSpellFeedback::NotifyHit(OwnerPawn, Victim, Applied, *Combat, bCrit, true, EStaffSpellElement::Fire);
            if (!Combat->IsDead())
            {
                if (auto* St = UCombatStatusFormula::GetOrAdd(Victim))
                    St->AddBurn(Owner, MagicAtk, 2, 5.0f, 0.45f, 0.5f);
                if (auto* VChar = Cast<ACharacter>(Victim); VChar && !Victim->ActorHasTag(TEXT("KnockdownImmune")))
                {
                    // Push enemies forcefully aside & forward so the charging knight cleaves clean through!
                    FVector Out = (Victim->GetActorLocation() - Center).GetSafeNormal2D();
                    if (Out.IsNearlyZero()) Out = Dir;
                    const FVector LaunchDir = (Dir * 0.65f + Out * 0.55f).GetSafeNormal2D();
                    VChar->LaunchCharacter(LaunchDir * FootChargeRamKnockback + FVector(0.f, 0.f, 190.f), false, false);
                }
            }
            if (OwnerPawn && !OwnerPawn->IsLocallyControlled())
                ClientNotifyRamImpact();
            const FVector ImpactPos = FMath::Lerp(Center, Victim->GetActorLocation(), 0.58f) + FVector(0.f, 0.f, 28.f);
            const FVector ImpactNormal = (-Dir).GetSafeNormal(SMALL_NUMBER, FVector::BackwardVector);
            if (!IsDedicatedServerComp(this))
                TriggerLocalRamHitSwitch(ServerClock());
            MulticastPlayRamImpact(ImpactPos, ImpactNormal);
        }
    }
}

// ─────────────────────────────────────────────────────────────────────────────
// Replication & Tick
// ─────────────────────────────────────────────────────────────────────────────
void UAKMFireLanceKineticComponent::PublishState(double Now, bool bForceNet)
{
    if (GetOwner() && GetOwner()->HasAuthority())
    {
        const uint8 LiveTier = LiveKineticTier();
        LocalState.Tier = LiveTier;
        const bool bEdge = bForceNet
            || KineticState.Instance != LocalState.Instance
            || KineticState.Tier != LocalState.Tier
            || KineticState.CriticalShots != LocalState.CriticalShots
            || KineticState.PulseSerial != LocalState.PulseSerial
            || KineticState.SlotFlashSerial != LocalState.SlotFlashSerial
            || (KineticState.ChargeUntil > Now) != (LocalState.ChargeUntil > Now)
            || (KineticState.DragonSurgeUntil > Now) != (LocalState.DragonSurgeUntil > Now);
        KineticState = LocalState;
        if (bEdge) GetOwner()->ForceNetUpdate();
    }
    const bool bShouldTick = !ActiveInstance.IsEmpty()
        || bFootChargeMoving
        || LocalState.ChargeUntil > Now
        || LocalState.DragonSurgeUntil > Now
        || LocalState.CooldownUntil > Now
        || JetPlumeUntil > Now
        || !BreakthroughStates.IsEmpty()
        || CurrentFovBoost > 0.01f;
    SetComponentTickEnabled(bShouldTick);
}

void UAKMFireLanceKineticComponent::OnRep_KineticState()
{
    const auto* Pawn = Cast<APawn>(GetOwner());
    const bool bOwnerView = Pawn && Pawn->IsLocallyControlled();
    const double Now = ServerClock();

    const bool bPulseAdvanced = KineticState.PulseSerial != 0
        && int32(KineticState.PulseSerial - PresentedPulseSerial) > 0;

    if (LocalState.Instance != KineticState.Instance
        || (KineticState.ChargeUntil <= Now && KineticState.DragonSurgeUntil <= Now && KineticState.FlywheelSpeed <= 0.f && !bLocalPredictedCharge && JetPlumeUntil > Now))
        StopActiveChargeVFX();

    // Preserve active client-predicted dash timers against stale pre-charge Tier OnRep packets
    // arriving before ServerTriggerJetCharge increments PulseSerial!
    const bool bHoldPredictedDash = bOwnerView && bLocalPredictedCharge && !bPulseAdvanced && (bFootChargeMoving || LocalState.ChargeUntil > Now);
    const double SavedChargeUntil = LocalState.ChargeUntil;
    const double SavedPeakHold = LocalState.PeakHoldUntil;
    const float SavedFlywheel = LocalState.FlywheelSpeed;
    const uint8 SavedTier = LocalState.Tier;

    LocalState = KineticState;
    if (bHoldPredictedDash && LocalState.Instance == ActiveInstance)
    {
        LocalState.ChargeUntil = FMath::Max(LocalState.ChargeUntil, SavedChargeUntil);
        LocalState.PeakHoldUntil = FMath::Max(LocalState.PeakHoldUntil, SavedPeakHold);
        LocalState.FlywheelSpeed = FMath::Max(LocalState.FlywheelSpeed, SavedFlywheel);
        LocalState.Tier = FMath::Max(LocalState.Tier, SavedTier);
    }

    if (!bReceivedInitialState)
    {
        // Late-join / net-relevancy entry: suppress stale historical charge jets & audio!
        bReceivedInitialState = true;
        PresentedPulseSerial = LocalState.PulseSerial;
        const bool bLiveChargeNow = (LocalState.ChargeUntil > Now) || (LocalState.DragonSurgeUntil > Now);
        if (!IsDedicatedServerComp(this) && bLiveChargeNow && LocalState.PulseSerial != 0)
            StartChargePresentation(FVector(LocalState.LastChargeDir), LocalState.bLastPulseMounted);
    }
    else if (!IsDedicatedServerComp(this) && bPulseAdvanced)
    {
        PresentedPulseSerial = LocalState.PulseSerial;
        const bool bAlreadyPlayed = bOwnerView && bLocalPredictedCharge;
        bLocalPredictedCharge = false;
        if (!bAlreadyPlayed)
            StartChargePresentation(FVector(LocalState.LastChargeDir), LocalState.bLastPulseMounted);
    }

    const bool bNeedTick = !LocalState.Instance.IsEmpty()
        || LocalState.ChargeUntil > Now
        || LocalState.DragonSurgeUntil > Now
        || JetPlumeUntil > Now
        || CurrentFovBoost > 0.01f;
    SetComponentTickEnabled(bNeedTick);
}

void UAKMFireLanceKineticComponent::TickComponent(float DeltaSeconds, ELevelTick TickType, FActorComponentTickFunction* TickFunction)
{
    Super::TickComponent(DeltaSeconds, TickType, TickFunction);
    const double Now = ServerClock();
    const auto* Char = Cast<AFPSGAMECharacter>(GetOwner());

    // Reset single mid-air charge allowance cleanly upon touching ground or mounting horse
    if (bAirChargeUsed && Char)
    {
        const auto* Move = Char->GetCharacterMovement();
        const auto* Ride = Char->FindComponentByClass<UHorseRiderComponent>();
        if ((Move && Move->IsMovingOnGround()) || (Ride && Ride->IsSeatedOnMount()))
            bAirChargeUsed = false;
    }

    // Expire Critical Jousting Lance window cleanly
    if (LocalState.CriticalShots > 0 && Now >= LocalState.CriticalUntil)
    {
        LocalState.CriticalShots = 0;
        LocalState.CriticalUntil = 0.;
        if (Char && Char->HasAuthority()) PublishState(Now, true);
    }

    // Advance active foot/air jet charge movement & ramming sweep
    if (bFootChargeMoving)
        ExecuteFootChargeStep(DeltaSeconds, Now);

    // Update live flywheel velocity & peak hold (both authority and local owner run identical formula!)
    if (!ActiveInstance.IsEmpty() && Char && (Char->HasAuthority() || Char->IsLocallyControlled()))
    {
        const float LiveSpd = SampleLiveSpeedCM();
        const float CurFly = LiveFlywheelSpeedCM();
        if (LiveSpd >= CurFly - 1.f)
        {
            LocalState.FlywheelSpeed = FMath::Min(1600.f, LiveSpd);
            if (LiveSpd >= Tier1SpeedCM)
                LocalState.PeakHoldUntil = Now + PeakHoldSeconds;
        }
        else if (Now > LocalState.PeakHoldUntil)
        {
            LocalState.FlywheelSpeed = CurFly;
        }
        const uint8 NewTier = LiveKineticTier();
        if (Char->HasAuthority() && NewTier != KineticState.Tier)
            PublishState(Now, true);
    }

    TickPresentation(DeltaSeconds, Now);

    // Hibernate Tick cleanly when weapon unequipped and all timers/VFX/FOV finished
    bool bAnyBreakthrough = false;
    for (const auto& S : BreakthroughStates) if (S.Age >= 0.f) { bAnyBreakthrough = true; break; }
    if (ActiveInstance.IsEmpty() && !bFootChargeMoving && !IsLanceThrustPresenting() && LocalState.ChargeUntil <= Now
        && LocalState.DragonSurgeUntil <= Now && LocalState.CooldownUntil <= Now
        && JetPlumeUntil <= Now && !bAnyBreakthrough && FlashLightAge < 0.f && CurrentFovBoost <= 0.01f)
    {
        CurrentFovBoost = 0.f;
        SetComponentTickEnabled(false);
    }
}

// ─────────────────────────────────────────────────────────────────────────────
// Presentation (100% Skipped on Dedicated Server!)
// ─────────────────────────────────────────────────────────────────────────────
void UAKMFireLanceKineticComponent::LazyLoadAssets()
{
    if (bAssetsLoaded || IsDedicatedServerComp(this)) return;
    bAssetsLoaded = true;
    BayonetMissAnim          = LoadObject<UAnimSequence>(nullptr, *AKMMW19Assets::FireLanceMissPath());
    BayonetHitAnim           = LoadObject<UAnimSequence>(nullptr, *AKMMW19Assets::FireLanceHitPath());
    BreakthroughMeshAsset    = LoadObject<UStaticMesh>(nullptr, BreakthroughMeshPath);
    BreakthroughMatAsset     = LoadObject<UMaterialInterface>(nullptr, BreakthroughMatPath);
    JetPlumeMeshAsset        = LoadObject<UStaticMesh>(nullptr, JetPlumeMeshPath);
    JetPlumeMatAsset         = LoadObject<UMaterialInterface>(nullptr, JetPlumeMatPath);
    ChargeWakeNiagaraAsset   = LoadObject<UNiagaraSystem>(nullptr, ChargeWakeNiagaraPath);
    AfterburnerNiagaraAsset  = LoadObject<UNiagaraSystem>(nullptr, AfterburnerNiagaraPath);
    RamImpactNiagaraAsset    = LoadObject<UNiagaraSystem>(nullptr, RamImpactNiagaraPath);
    BreakthroughNiagaraAsset = LoadObject<UNiagaraSystem>(nullptr, BreakthroughNiagaraPath);
    ChargeCastSound          = LoadObject<USoundBase>(nullptr, ChargeCastSoundPath);
    ChargeWhooshSound        = LoadObject<USoundBase>(nullptr, ChargeWhooshSoundPath);
    BreakthroughSound        = LoadObject<USoundBase>(nullptr, BreakthroughSoundPath);
    RamImpactSound           = LoadObject<USoundBase>(nullptr, RamImpactSoundPath);
}

void UAKMFireLanceKineticComponent::TriggerTransientFlashLight(
    const FVector& WorldPos, float PeakIntensity, float Duration, float RadiusCM, const FLinearColor& Color)
{
    if (IsDedicatedServerComp(this) || !GetOwner()) return;
    if (!IsValid(TransientFlashLight))
    {
        auto* PL = NewObject<UPointLightComponent>(GetOwner());
        GetOwner()->AddInstanceComponent(PL);
        PL->SetUsingAbsoluteLocation(true);
        PL->SetUsingAbsoluteRotation(true);
        PL->SetIntensityUnits(ELightUnits::Unitless);
        PL->bUseInverseSquaredFalloff = false;
        PL->SetLightFalloffExponent(7.0f);
        PL->SetSourceRadius(14.f);
        PL->SetSoftSourceRadius(26.f);
        PL->SetInverseExposureBlend(0.72f);
        PL->SetSpecularScale(0.35f);
        PL->SetCastShadows(false);
        PL->SetCastVolumetricShadow(false);
        PL->SetVolumetricScatteringIntensity(0.f);
        PL->SetAffectTranslucentLighting(false);
        PL->MaxDrawDistance = 2500.f;
        PL->MaxDistanceFadeRange = 500.f;
        PL->RegisterComponent();
        TransientFlashLight = PL;
    }
    FlashLightAge = 0.f;
    FlashLightDuration = FMath::Max(0.06f, Duration);
    FlashLightPeakIntensity = PeakIntensity;
    FlashLightColor = Color;
    TransientFlashLight->SetWorldLocation(WorldPos);
    TransientFlashLight->SetAttenuationRadius(RadiusCM);
    TransientFlashLight->SetLightColor(Color, true);
    TransientFlashLight->SetIntensity(PeakIntensity);
    TransientFlashLight->SetVisibility(true, false);
    SetComponentTickEnabled(true);
}

void UAKMFireLanceKineticComponent::StartChargePresentation(const FVector& Dir, bool bMounted)
{
    if (IsDedicatedServerComp(this) || !GetWorld()) return;
    LazyLoadAssets();
    const double Now = ServerClock();

    bLanceThrustMounted = bMounted;
    bLanceThrustHit = false;
    LanceThrustHitClock = -100.;
    LanceThrustHitStartSourceTime = 0.f;
    RamImpactClock = -100.;
    if (!bMounted)
    {
        LanceThrustStartClock = Now;
        LanceThrustStartLocalTime = GetWorld()->GetTimeSeconds();
    }
    else
    {
        LanceThrustStartClock = -100.;
        LanceThrustStartLocalTime = -100.;
    }
    JetPlumeUntil = Now + (bMounted ? MountedDragonDuration : (FootChargeDuration + 0.12));

    const auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
    const bool bLocalOwner = Char && Char->IsLocallyControlled();
    const FVector BaseLoc = GetOwner() ? GetOwner()->GetActorLocation() : FVector::ZeroVector;
    const FVector Fwd = Dir.GetSafeNormal2D(SMALL_NUMBER, GetOwner() ? GetOwner()->GetActorForwardVector().GetSafeNormal2D() : FVector::ForwardVector);

    // 1) Twin rear-facing fighter-jet Mach-diamond afterburner plumes (3P & Mounted visibly blazing!)
    if (JetPlumeMeshAsset && JetPlumeMatAsset && GetOwner())
    {
        if (JetPlumeComps.Num() < 2)
        {
            JetPlumeComps.SetNum(2);
            JetPlumeMIDs.SetNum(2);
        }
        for (int32 I = 0; I < 2; ++I)
        {
            if (!IsValid(JetPlumeComps[I]))
            {
                auto* Comp = NewObject<UStaticMeshComponent>(GetOwner());
                GetOwner()->AddInstanceComponent(Comp);
                Comp->SetStaticMesh(JetPlumeMeshAsset);
                ConfigureNoCostVFXComp(Comp);
                Comp->RegisterComponent();
                auto* MID = UMaterialInstanceDynamic::Create(JetPlumeMatAsset, this);
                Comp->SetMaterial(0, MID);
                JetPlumeComps[I] = Comp;
                JetPlumeMIDs[I] = MID;
            }
            JetPlumeComps[I]->SetOwnerNoSee(bLocalOwner && !bMounted);
            JetPlumeComps[I]->SetVisibility(true);
            if (IsValid(JetPlumeMIDs[I]))
                JetPlumeMIDs[I]->SetScalarParameterValue(ParamThrottle01, 1.0f);
        }
    }

    // 2) Twin Afterburner Niagara (dark smoke wake + supersonic exhaust sparks + Mach rings + horse hoof embers!)
    if (AfterburnerNiagaraAsset && GetOwner())
    {
        if (!IsValid(AfterburnerNiagaraComp))
        {
            auto* NC = NewObject<UNiagaraComponent>(GetOwner());
            GetOwner()->AddInstanceComponent(NC);
            NC->SetUsingAbsoluteLocation(true);
            NC->SetUsingAbsoluteRotation(true);
            NC->SetAutoActivate(false);
            NC->SetAutoDestroy(false);
            NC->SetAsset(AfterburnerNiagaraAsset);
            ConfigureNoCostVFXComp(NC);
            NC->RegisterComponent();
            AfterburnerNiagaraComp = NC;
        }
        AfterburnerNiagaraComp->SetOwnerNoSee(bLocalOwner && !bMounted);
        AfterburnerNiagaraComp->SetWorldLocationAndRotation(BaseLoc - Fwd * (bMounted ? 42.f : 26.f) + FVector(0.f, 0.f, bMounted ? -12.f : 18.f), (-Fwd).Rotation());
        AfterburnerNiagaraComp->SetVariableFloat(ParamUserScale, bMounted ? 1.15f : 1.0f);
        AfterburnerNiagaraComp->SetVariableFloat(ParamUserIntensity, 1.0f);
        AfterburnerNiagaraComp->SetVariableFloat(ParamUserMounted, bMounted ? 1.0f : 0.0f);
        AfterburnerNiagaraComp->Activate(true);
    }

    // 3) G-key Ignition Sonic Shock Ring + 9.5 m World-Space Slipstream/Sparks/Carbon-Smoke Wake!
    if (!bMounted && ChargeWakeNiagaraAsset && GetOwner())
    {
        if (!IsValid(ChargeWakeComp))
        {
            auto* NC = NewObject<UNiagaraComponent>(GetOwner());
            GetOwner()->AddInstanceComponent(NC);
            NC->SetUsingAbsoluteLocation(true);
            NC->SetUsingAbsoluteRotation(true);
            NC->SetAutoActivate(false);
            NC->SetAutoDestroy(false);
            NC->SetAsset(ChargeWakeNiagaraAsset);
            ConfigureNoCostVFXComp(NC);
            NC->RegisterComponent();
            ChargeWakeComp = NC;
        }
        ChargeWakeComp->SetWorldLocationAndRotation(BaseLoc + FVector(0.f, 0.f, 18.f), Fwd.Rotation());
        ChargeWakeComp->SetVariableFloat(ParamUserScale, 1.0f);
        ChargeWakeComp->SetVariableFloat(ParamUserIntensity, 1.0f);
        ChargeWakeComp->SetVariableFloat(ParamUserActive, 1.0f);
        ChargeWakeComp->Activate(true);
    }

    // Brief warm ignition flash around the charging knight
    TriggerTransientFlashLight(BaseLoc + Fwd * 28.f + FVector(0.f, 0.f, 24.f), 3.6f, 0.14f, 260.f, FLinearColor(1.0f, 0.68f, 0.28f));

    // Crisp layered furnace jet ignition audio (2D for local owner, 3D attenuated for observers)
    auto PlaySfx = [&](USoundBase* Sfx, float Vol, float Pitch)
    {
        if (!Sfx) return;
        if (bLocalOwner) UGameplayStatics::PlaySound2D(this, Sfx, Vol, Pitch);
        else UGameplayStatics::PlaySoundAtLocation(this, Sfx, BaseLoc, Vol, Pitch, 0.f, GetFireLanceAttenuation(2600.f));
    };
    PlaySfx(ChargeCastSound, 0.90f, bMounted ? 0.94f : 1.15f);
    PlaySfx(ChargeWhooshSound, 0.68f, bMounted ? 1.05f : 1.32f);
    SetComponentTickEnabled(true);
}

void UAKMFireLanceKineticComponent::StopActiveChargeVFX()
{
    JetPlumeUntil = 0.;
    CurrentFovBoost = 0.f;
    CancelThrustPresentation();
    for (const auto& Comp : JetPlumeComps)
        if (IsValid(Comp.Get())) Comp->SetVisibility(false);
    if (IsValid(ChargeWakeComp))
    {
        ChargeWakeComp->SetVariableFloat(ParamUserActive, 0.f);
        ChargeWakeComp->Deactivate();
    }
    if (IsValid(AfterburnerNiagaraComp))
    {
        AfterburnerNiagaraComp->SetVariableFloat(ParamUserIntensity, 0.f);
        AfterburnerNiagaraComp->Deactivate();
    }
    if (IsValid(TransientFlashLight))
        TransientFlashLight->SetVisibility(false, false);
    FlashLightAge = -1.f;
}

void UAKMFireLanceKineticComponent::SpawnRamImpactLocal(const FVector& ImpactPos, const FVector& ImpactNormal, bool bPlayAudio)
{
    if (IsDedicatedServerComp(this) || !GetWorld() || !GetOwner()) return;
    LazyLoadAssets();

    if (RamImpactNiagaraAsset)
    {
        if (RamImpactNiagaraComps.Num() < RamImpactPoolCapacity)
        {
            auto* NC = NewObject<UNiagaraComponent>(GetOwner());
            GetOwner()->AddInstanceComponent(NC);
            NC->SetUsingAbsoluteLocation(true);
            NC->SetUsingAbsoluteRotation(true);
            NC->SetAutoActivate(false);
            NC->SetAutoDestroy(false);
            NC->SetAsset(RamImpactNiagaraAsset);
            ConfigureNoCostVFXComp(NC);
            NC->RegisterComponent();
            RamImpactNiagaraComps.Add(NC);
            RamImpactPoolCursor = RamImpactNiagaraComps.Num() - 1;
        }
        else
        {
            RamImpactPoolCursor = (RamImpactPoolCursor + 1) % RamImpactNiagaraComps.Num();
        }
        if (UNiagaraComponent* NC = RamImpactNiagaraComps[RamImpactPoolCursor]; IsValid(NC))
        {
            const FRotator Rot = ImpactNormal.GetSafeNormal(SMALL_NUMBER, FVector::ForwardVector).Rotation();
            NC->SetWorldLocationAndRotation(ImpactPos, Rot);
            NC->SetVariableFloat(ParamUserScale, 1.0f);
            NC->SetVariableFloat(ParamUserIntensity, 1.0f);
            NC->Activate(true);
        }
    }

    // 140 ms white-gold armor-strike impact flash light (NoShadow, ue5-lighting-workflow compliant!)
    TriggerTransientFlashLight(ImpactPos + ImpactNormal.GetSafeNormal() * 18.f, 4.8f, 0.14f, 300.f, FLinearColor(1.0f, 0.78f, 0.36f));

    if (bPlayAudio && RamImpactSound)
        UGameplayStatics::PlaySoundAtLocation(this, RamImpactSound, ImpactPos, 0.78f, 1.15f, 0.f, GetFireLanceAttenuation(2200.f));
}

void UAKMFireLanceKineticComponent::SpawnBreakthroughLocal(const FVector& Origin, const FVector& Dir)
{
    if (IsDedicatedServerComp(this) || !GetWorld()) return;
    LazyLoadAssets();
    if (!BreakthroughMeshAsset || !BreakthroughMatAsset) return;

    int32 SlotIdx = INDEX_NONE;
    for (int32 I = 0; I < BreakthroughStates.Num(); ++I)
        if (BreakthroughStates[I].Age < 0.f) { SlotIdx = I; break; }

    if (SlotIdx == INDEX_NONE && BreakthroughStates.Num() < BreakthroughPoolCapacity)
    {
        SlotIdx = BreakthroughStates.Num();
        auto* Comp = NewObject<UStaticMeshComponent>(GetOwner());
        GetOwner()->AddInstanceComponent(Comp);
        Comp->SetUsingAbsoluteLocation(true);
        Comp->SetUsingAbsoluteRotation(true);
        Comp->SetStaticMesh(BreakthroughMeshAsset);
        ConfigureNoCostVFXComp(Comp);
        Comp->RegisterComponent();
        auto* MID = UMaterialInstanceDynamic::Create(BreakthroughMatAsset, this);
        Comp->SetMaterial(0, MID);
        BreakthroughComps.Add(Comp);
        BreakthroughMIDs.Add(MID);

        UNiagaraComponent* NC = nullptr;
        if (BreakthroughNiagaraAsset && GetOwner())
        {
            NC = NewObject<UNiagaraComponent>(GetOwner());
            GetOwner()->AddInstanceComponent(NC);
            NC->SetUsingAbsoluteLocation(true);
            NC->SetUsingAbsoluteRotation(true);
            NC->SetAutoActivate(false);
            NC->SetAutoDestroy(false);
            NC->SetAsset(BreakthroughNiagaraAsset);
            ConfigureNoCostVFXComp(NC);
            NC->RegisterComponent();
        }
        BreakthroughNiagaraComps.Add(NC);
        BreakthroughStates.Add(FBreakthroughSlot{});
    }
    if (SlotIdx == INDEX_NONE)
    {
        SlotIdx = 0;
        for (int32 I = 1; I < BreakthroughStates.Num(); ++I)
            if (BreakthroughStates[I].Age > BreakthroughStates[SlotIdx].Age) SlotIdx = I;
    }

    auto& St = BreakthroughStates[SlotIdx];
    St.Age = 0.f;
    St.Duration = 0.44f;

    const FVector SafeDir = Dir.GetSafeNormal(SMALL_NUMBER, FVector::ForwardVector);
    const FRotator Rot = SafeDir.Rotation();
    if (IsValid(BreakthroughComps[SlotIdx]))
    {
        BreakthroughComps[SlotIdx]->SetWorldLocationAndRotation(Origin, Rot);
        BreakthroughComps[SlotIdx]->SetWorldScale3D(FVector(0.35f, 0.35f, 0.35f));
        BreakthroughComps[SlotIdx]->SetVisibility(true);
    }
    if (IsValid(BreakthroughMIDs[SlotIdx]))
    {
        BreakthroughMIDs[SlotIdx]->SetScalarParameterValue(ParamProgress01, 0.f);
        BreakthroughMIDs[SlotIdx]->SetScalarParameterValue(ParamIntensity, 1.35f);
    }
    if (BreakthroughNiagaraComps.IsValidIndex(SlotIdx) && IsValid(BreakthroughNiagaraComps[SlotIdx]))
    {
        BreakthroughNiagaraComps[SlotIdx]->SetWorldLocationAndRotation(Origin, Rot);
        BreakthroughNiagaraComps[SlotIdx]->SetVariableFloat(ParamUserScale, 1.0f);
        BreakthroughNiagaraComps[SlotIdx]->SetVariableFloat(ParamUserIntensity, 1.0f);
        BreakthroughNiagaraComps[SlotIdx]->Activate(true);
    }

    // 180 ms thermobaric breakthrough flash light (NoShadow, ue5-lighting-workflow compliant!)
    TriggerTransientFlashLight(Origin + SafeDir * 35.f, 5.4f, 0.18f, 340.f, FLinearColor(1.0f, 0.66f, 0.22f));

    if (BreakthroughSound)
        UGameplayStatics::PlaySoundAtLocation(this, BreakthroughSound, Origin, 0.82f, 1.12f, 0.f, GetFireLanceAttenuation(2800.f));
    SetComponentTickEnabled(true);
}

void UAKMFireLanceKineticComponent::TickPresentation(float DeltaSeconds, double Now)
{
    if (IsDedicatedServerComp(this)) return;

    // 1) Dynamic FOV surge during foot/air Jet Charge (+8.5 deg) & mounted Dragon Surge (+5.5 deg)
    const bool bCharging = bFootChargeMoving || Now < LocalState.ChargeUntil;
    const bool bDragon = Now < LocalState.DragonSurgeUntil;
    const float TargetFov = bCharging ? ChargeMaxFovBoost : (bDragon ? 5.5f : 0.f);
    CurrentFovBoost = FMath::FInterpTo(CurrentFovBoost, TargetFov, DeltaSeconds, bCharging ? 18.f : 7.5f);
    if (FMath::Abs(CurrentFovBoost) < 0.02f && TargetFov == 0.f) CurrentFovBoost = 0.f;

    // 2) Keep world-space Charge Wake emitter tracking the dashing knight (turns off cleanly when dash finishes!)
    if (IsValid(ChargeWakeComp) && GetOwner())
    {
        if (bCharging)
        {
            const FVector Fwd = FootChargeDir.GetSafeNormal2D(SMALL_NUMBER, GetOwner()->GetActorForwardVector().GetSafeNormal2D());
            ChargeWakeComp->SetWorldLocationAndRotation(GetOwner()->GetActorLocation() + FVector(0.f, 0.f, 18.f), Fwd.Rotation());
            ChargeWakeComp->SetVariableFloat(ParamUserActive, 1.0f);
        }
        else if (ChargeWakeComp->IsActive())
        {
            ChargeWakeComp->SetVariableFloat(ParamUserActive, 0.0f);
        }
    }

    // 3) Update twin rear-facing Mach-diamond afterburner plumes + Afterburner Niagara exhaust!
    if (Now < JetPlumeUntil && GetOwner())
    {
        const auto* Ride = GetOwner()->FindComponentByClass<UHorseRiderComponent>();
        const bool bOnHorseNow = bDragon && Ride && Ride->IsSeatedOnMount();
        const FVector BaseLoc = GetOwner()->GetActorLocation();
        const FVector Fwd = (bCharging ? FootChargeDir : GetOwner()->GetActorForwardVector()).GetSafeNormal2D();
        const FVector Right = FVector::CrossProduct(FVector::UpVector, Fwd).GetSafeNormal();
        const FRotator BackRot = (-Fwd).Rotation();
        const float Throttle = FMath::Clamp(float((JetPlumeUntil - Now) / 0.22), 0.f, 1.f);
        const float SideOff = bOnHorseNow ? 46.f : 24.f;
        const float BackOff = bOnHorseNow ? 42.f : 26.f;
        const float ZOff    = bOnHorseNow ? -12.f : 18.f;
        for (int32 I = 0; I < JetPlumeComps.Num(); ++I)
        {
            if (!IsValid(JetPlumeComps[I])) continue;
            const float Sign = I == 0 ? -1.f : 1.f;
            JetPlumeComps[I]->SetWorldLocationAndRotation(BaseLoc - Fwd * BackOff + Right * (Sign * SideOff) + FVector(0.f, 0.f, ZOff), BackRot);
            JetPlumeComps[I]->SetWorldScale3D(FVector(bOnHorseNow ? 1.25f : 1.0f, 0.88f, 0.88f));
            if (IsValid(JetPlumeMIDs[I]))
                JetPlumeMIDs[I]->SetScalarParameterValue(ParamThrottle01, Throttle);
        }
        if (IsValid(AfterburnerNiagaraComp))
        {
            AfterburnerNiagaraComp->SetWorldLocationAndRotation(BaseLoc - Fwd * BackOff + FVector(0.f, 0.f, ZOff), BackRot);
            AfterburnerNiagaraComp->SetVariableFloat(ParamUserIntensity, Throttle);
            AfterburnerNiagaraComp->SetVariableFloat(ParamUserMounted, bOnHorseNow ? 1.0f : 0.0f);
        }
    }
    else
    {
        for (const auto& Comp : JetPlumeComps)
            if (IsValid(Comp.Get()) && Comp->IsVisible()) Comp->SetVisibility(false);
        if (IsValid(AfterburnerNiagaraComp) && AfterburnerNiagaraComp->IsActive())
        {
            AfterburnerNiagaraComp->SetVariableFloat(ParamUserIntensity, 0.f);
            AfterburnerNiagaraComp->Deactivate();
        }
    }

    // 4) Advance pooled 4 m Breakthrough lance core beams
    for (int32 I = 0; I < BreakthroughStates.Num(); ++I)
    {
        auto& St = BreakthroughStates[I];
        if (St.Age < 0.f) continue;
        St.Age += DeltaSeconds;
        const float P = FMath::Clamp(St.Age / FMath::Max(0.08f, St.Duration), 0.f, 1.f);
        if (IsValid(BreakthroughComps[I]))
        {
            const float LengthScale = FMath::Lerp(0.32f, 1.05f, FMath::SmoothStep(0.f, 0.55f, P));
            const float WidthScale  = FMath::Lerp(0.45f, 1.00f, FMath::SmoothStep(0.f, 0.65f, P));
            BreakthroughComps[I]->SetWorldScale3D(FVector(LengthScale, WidthScale, WidthScale));
            if (St.Age >= St.Duration)
            {
                St.Age = -1.f;
                BreakthroughComps[I]->SetVisibility(false);
            }
        }
        if (IsValid(BreakthroughMIDs[I]))
            BreakthroughMIDs[I]->SetScalarParameterValue(ParamProgress01, P);
    }

    // 5) Decay shared transient flash point light smoothly
    if (FlashLightAge >= 0.f)
    {
        FlashLightAge += DeltaSeconds;
        const float P = FMath::Clamp(FlashLightAge / FMath::Max(0.05f, FlashLightDuration), 0.f, 1.f);
        if (IsValid(TransientFlashLight))
        {
            if (P >= 1.f)
            {
                FlashLightAge = -1.f;
                TransientFlashLight->SetVisibility(false, false);
            }
            else
            {
                TransientFlashLight->SetIntensity(FlashLightPeakIntensity * FMath::Pow(1.f - P, 1.85f));
            }
        }
        else
        {
            FlashLightAge = -1.f;
        }
    }
}

void UAKMFireLanceKineticComponent::EndPlay(const EEndPlayReason::Type Reason)
{
    StopActiveChargeVFX();
    for (const auto& C : JetPlumeComps) if (IsValid(C.Get())) C->DestroyComponent();
    JetPlumeComps.Reset();
    JetPlumeMIDs.Reset();
    if (IsValid(ChargeWakeComp)) { ChargeWakeComp->DeactivateImmediate(); ChargeWakeComp->DestroyComponent(); }
    ChargeWakeComp = nullptr;
    if (IsValid(AfterburnerNiagaraComp)) { AfterburnerNiagaraComp->DeactivateImmediate(); AfterburnerNiagaraComp->DestroyComponent(); }
    AfterburnerNiagaraComp = nullptr;
    for (const auto& C : BreakthroughComps) if (IsValid(C.Get())) C->DestroyComponent();
    BreakthroughComps.Reset();
    BreakthroughMIDs.Reset();
    for (const auto& NC : BreakthroughNiagaraComps) if (IsValid(NC.Get())) { NC->DeactivateImmediate(); NC->DestroyComponent(); }
    BreakthroughNiagaraComps.Reset();
    BreakthroughStates.Reset();
    for (const auto& NC : RamImpactNiagaraComps) if (IsValid(NC.Get())) { NC->DeactivateImmediate(); NC->DestroyComponent(); }
    RamImpactNiagaraComps.Reset();
    if (IsValid(TransientFlashLight)) TransientFlashLight->DestroyComponent();
    TransientFlashLight = nullptr;
    FlashLightAge = -1.f;
    Super::EndPlay(Reason);
}
