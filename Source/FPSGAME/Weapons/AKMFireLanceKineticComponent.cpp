#include "AKMFireLanceKineticComponent.h"
#include "AKMFireLanceRotorComponent.h"
#include "AKMMW19Assets.h"
#include "AKMRedRidge.h"
#include "Animation/AnimSequence.h"
#include "GunsmithSystem.h"
#include "MeleeWeaponStats.h"
#include "WeaponStatEvaluation.h"
#include "../Combat/CombatFormulaRuntime.h"
#include "../Combat/CombatStatusFormula.h"
#include "../Combat/RangedAttackQuery.h"
#include "../FPSGAMECharacter.h"
#include "../Monsters/FPSCombatHealthComponent.h"
#include "../Monsters/MonsterCombatComponent.h"
#include "../Movement/FPSCharacterMovementComponent.h"
#include "../Movement/HorseRiderComponent.h"
#include "../Multiplayer/ColdSteelAuthorityContext.h"
#include "../Skills/ColdSteelSpellFeedback.h"
#include "../Skills/FireMagicArea.h"
#include "../Skills/HolyLightTargets.h"
#include "../UI/ColdSteelInventoryTypes.h"
#include "../UI/ColdSteelStatusModel.h"
#include "Camera/CameraComponent.h"
#include "Camera/PlayerCameraManager.h"
#include "CollisionQueryParams.h"
#include "Components/PointLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/GameInstance.h"
#include "Engine/OverlapResult.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/Character.h"
#include "GameFramework/GameStateBase.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "Misc/App.h"
#include "Net/UnrealNetwork.h"
#include "NiagaraComponent.h"
#include "NiagaraSystem.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"
#include "Sound/SoundConcurrency.h"

namespace
{
    constexpr int32 UmbrellaLobePoolCapacity = 6; // 2 concurrent 3-lobe 90-deg umbrella blasts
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

    const APlayerController* FindLocalPlayerController(const UWorld* W)
    {
        if (!W) return nullptr;
        for (FConstPlayerControllerIterator It = W->GetPlayerControllerIterator(); It; ++It)
        {
            if (const APlayerController* PC = It->Get(); PC && PC->IsLocalController())
                return PC;
        }
        return nullptr;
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

    bool IsLivingHostileMonsterActor(const AActor* Owner, const AActor* Actor)
    {
        if (!IsValid(Actor) || Actor == Owner) return false;
        const auto* Combat = Actor->FindComponentByClass<UMonsterCombatComponent>();
        if (!Combat || Combat->IsDead()) return false;
        return !HolyLightTargets::IsFriendly(Actor) && !RangedAttackQuery::IsFriendlyUnit(Owner, Actor);
    }

    void GatherHostileUmbrellaCandidates(AActor* Owner, const FVector& BlastOrigin, float RadiusCM, AActor* DirectHitActor, TArray<AActor*>& OutTargets)
    {
        OutTargets.Reset();
        UWorld* World = Owner ? Owner->GetWorld() : nullptr;
        if (!World || RadiusCM <= 0.f) return;

        TArray<FOverlapResult> Overlaps;
        FCollisionObjectQueryParams ObjParams;
        ObjParams.AddObjectTypesToQuery(ECC_Pawn);
        ObjParams.AddObjectTypesToQuery(ECC_WorldDynamic);
        FCollisionQueryParams QueryParams(SCENE_QUERY_STAT(AKMFireLanceUmbrella), false, Owner);
        World->OverlapMultiByObjectType(Overlaps, BlastOrigin, FQuat::Identity, ObjParams, FCollisionShape::MakeSphere(RadiusCM), QueryParams);

        TSet<AActor*> Seen;
        auto TryAdd = [&](AActor* Actor, bool bBypassTrace)
        {
            if (!IsLivingHostileMonsterActor(Owner, Actor) || Seen.Contains(Actor)) return;
            Seen.Add(Actor);
            if (!bBypassTrace)
            {
                FHitResult BlockHit;
                const FVector TargetPt = Actor->GetActorLocation() + FVector(0.f, 0.f, 65.f);
                if (FireMagic::TraceSurface(Owner, BlastOrigin, TargetPt, BlockHit, true) && BlockHit.GetActor() != Actor)
                    return;
            }
            OutTargets.Add(Actor);
        };

        // Always include the directly collided monster first so point-blank slams never whiff!
        if (IsValid(DirectHitActor))
            TryAdd(DirectHitActor, true);

        for (const FOverlapResult& Ov : Overlaps)
            TryAdd(Ov.GetActor(), Ov.GetActor() == DirectHitActor);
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

bool UAKMFireLanceKineticComponent::Selected(const FString& Definition, const TMap<FString, FString>& Parts)
{
    return Definition == AKMRedRidge::Weapon && Parts.FindRef(AKMRedRidge::Slot) == AKMRedRidge::Id;
}

// ─────────────────────────────────────────────────────────────────────────────
// Clock, Model & Heat Evaluation
// ─────────────────────────────────────────────────────────────────────────────
double UAKMFireLanceKineticComponent::ServerClock() const
{
    const UWorld* W = GetWorld();
    const AGameStateBase* GS = W ? W->GetGameState() : nullptr;
    return GS ? GS->GetServerWorldTimeSeconds() : (W ? W->GetTimeSeconds() : 0.);
}

double UAKMFireLanceKineticComponent::LocalAnimClock() const
{
    const UWorld* W = GetWorld();
    return W ? W->GetTimeSeconds() : 0.;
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

float UAKMFireLanceKineticComponent::HeatPointsAt(const FAKMFireLanceKineticState& S, double Now)
{
    // Pause passive cool-down while actively dashing so heat stays locked until settlement!
    if (Now < S.ChargeUntil)
        return FMath::Clamp(S.HeatPoints, 0.f, HeatMax);
    if (Now <= S.CoolAt)
        return FMath::Clamp(S.HeatPoints, 0.f, HeatMax);
    const float Decayed = S.HeatPoints - static_cast<float>((Now - S.CoolAt) * HeatCoolPerSecond);
    return FMath::Clamp(Decayed, 0.f, HeatMax);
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

    // Prune fully cooled holstered entries and preserve current weapon's cooling heat
    for (auto It = HolsteredHeat.CreateIterator(); It; ++It)
    {
        const auto& E = It.Value();
        const float RemHeat = (Now <= E.CoolAt) ? E.HeatPoints : FMath::Max(0.f, E.HeatPoints - static_cast<float>((Now - E.CoolAt) * HeatCoolPerSecond));
        if (RemHeat <= 0.f && E.CooldownUntil <= Now)
            It.RemoveCurrent();
    }
    if (!ActiveInstance.IsEmpty())
    {
        const float CurHeat = LiveHeatPoints();
        if (CurHeat > 0.f || LocalState.CooldownUntil > Now)
        {
            FHolsteredHeatEntry Entry;
            Entry.HeatPoints = CurHeat;
            Entry.CoolAt = FMath::Max(LocalState.CoolAt, Now);
            Entry.CooldownUntil = LocalState.CooldownUntil;
            HolsteredHeat.Add(ActiveInstance, Entry);
        }
    }

    ActiveInstance = NewInstance;
    LocalState.Instance = NewInstance;
    bFootChargeMoving = false;
    bChargePendingSettlement = false;
    bChargeImpactSettled = false;
    bLocalPredictedCharge = false;
    bLocalPredictedArrest = false;
    LocalState.ChargeUntil = 0.;
    LocalState.ActiveChargeHeat = 0.f;
    ActiveChargeHeatSnapshot = 0.f;
    AuthorityDashOpenUntil = 0.;
    LastCommittedShotSeq = 0;

    if (ActiveInstance.IsEmpty())
    {
        LocalState.HeatPoints = 0.f;
        LocalState.CoolAt = 0.;
        StopActiveChargeVFX();
    }
    else if (FHolsteredHeatEntry Restored; HolsteredHeat.RemoveAndCopyValue(ActiveInstance, Restored))
    {
        LocalState.HeatPoints = Restored.HeatPoints;
        LocalState.CoolAt = Restored.CoolAt;
        LocalState.CooldownUntil = FMath::Max(LocalState.CooldownUntil, Restored.CooldownUntil);
    }
    else
    {
        LocalState.HeatPoints = 0.f;
        LocalState.CoolAt = 0.;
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
    bChargePendingSettlement = false;
    bChargeImpactSettled = false;
    bLocalPredictedCharge = false;
    bLocalPredictedArrest = false;
    AuthorityDashOpenUntil = 0.;
    ActiveChargeHeatSnapshot = 0.f;
    HolsteredHeat.Reset();
    LocalState.HeatPoints = 0.f;
    LocalState.CoolAt = 0.;
    LocalState.ActiveChargeHeat = 0.f;
    LocalState.ChargeUntil = 0.;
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

bool UAKMFireLanceKineticComponent::IsMountedBlocked() const
{
    const auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
    const auto* Ride = Char ? Char->FindComponentByClass<UHorseRiderComponent>() : nullptr;
    return Ride && (Ride->IsSeatedOnMount() || Ride->Transferring());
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
    if (!GetOwner() || !GetOwner()->HasAuthority() || bChargeImpactSettled) return false;
    const double Now = ServerClock();
    return Now <= AuthorityDashOpenUntil || Now < LocalState.ChargeUntil + 0.35;
}

void UAKMFireLanceKineticComponent::NotifyServerMovementArrest(const FHitResult& BlockHit)
{
    if (!GetOwner() || !GetOwner()->HasAuthority()) return;
    if (!bChargePendingSettlement || bChargeImpactSettled) return;
    const FVector FallbackPos = GetOwner()->GetActorLocation() + FootChargeDir * 42.f + FVector(0.f, 0.f, 24.f);
    const FVector ImpactPos = BlockHit.bBlockingHit && !BlockHit.ImpactPoint.IsNearlyZero() ? FVector(BlockHit.ImpactPoint) : FallbackPos;
    const FVector ImpactNormal = BlockHit.bBlockingHit && !BlockHit.ImpactNormal.IsNearlyZero() ? FVector(BlockHit.ImpactNormal) : -FootChargeDir;
    SettleChargeImpactAuthority(ImpactPos, ImpactNormal, BlockHit.GetActor());
}

bool UAKMFireLanceKineticComponent::IsLanceThrustPresenting() const
{
    if (IsDedicatedServerComp(this) || LanceThrustStartLocalTime < 0.) return false;
    const double Now = LocalAnimClock();
    if (bLanceThrustHit)
    {
        UAnimSequence* Clip = BayonetHitAnim.Get();
        const float ClipLen = Clip ? FMath::Max(0.25f, Clip->GetPlayLength()) : 1.30f;
        const float SrcTime = LanceThrustHitStartSourceTime + static_cast<float>(Now - LanceThrustHitLocalTime) * LanceThrustHitPlayRate;
        return SrcTime >= 0.f && SrcTime < ClipLen;
    }
    const float Elapsed = static_cast<float>(Now - LanceThrustStartLocalTime);
    return Elapsed >= 0.f && Elapsed < LanceThrustMissDuration;
}

bool UAKMFireLanceKineticComponent::IsVyronCameraActive() const
{
    if (IsDedicatedServerComp(this)) return false;
    if (IsJetChargeActive()) return true;
    return FMath::Abs(VyronFovV) > 0.04f || FMath::Abs(VyronCamZ) > 0.05f
        || FMath::Abs(VyronCamX) > 0.05f || FMath::Abs(VyronCamPitch) > 0.04f
        || FMath::Abs(VyronCamRoll) > 0.04f || VyronFringe > 0.01f
        || VyronVignette > 0.005f || VyronMotionBlur > 0.005f;
}

void UAKMFireLanceKineticComponent::CancelThrustPresentation()
{
    LanceThrustStartLocalTime = -100.;
    LanceThrustStartShotsFired = 0;
    bLanceThrustHit = false;
    LanceThrustHitLocalTime = -100.;
    LanceThrustHitStartSourceTime = 0.f;
    RamImpactLocalTime = -100.;
}

float UAKMFireLanceKineticComponent::ChargeFOVDelta() const
{
    return VyronFovV;
}

bool UAKMFireLanceKineticComponent::EvaluateLanceThrustPose(
    float AdsAlpha, UAnimSequence*& OutClip, float& OutSourceTime, float& OutAlpha, bool& OutIsHit, bool bIsAimingNow) const
{
    OutClip = nullptr;
    OutSourceTime = 0.f;
    OutAlpha = 0.f;
    OutIsHit = false;
    if (IsDedicatedServerComp(this) || LanceThrustStartLocalTime < 0.) return false;

    const float HipScale = bIsAimingNow ? FMath::Square(1.f - FMath::Clamp(AdsAlpha, 0.f, 1.f)) : 1.f;
    if (HipScale <= 1e-4f) return false;

    // Both unobstructed jet-lance dash and solid impact use BayonetHitAnim (authentic horizontal MW19
    // bayonet thrust where the rifle stays horizontally aimed in frame at +46 cm reach instead of
    // standing melee_miss_01's -42 cm off-screen whiff drop!). V-key melee still uses Miss/Hit normally.
    UAnimSequence* Clip = BayonetHitAnim.Get();
    if (!Clip) Clip = BayonetMissAnim.Get();
    if (!Clip)
        Clip = LoadObject<UAnimSequence>(nullptr, *AKMMW19Assets::FireLanceHitPath());
    if (!Clip) return false;

    const float ClipLen = FMath::Max(0.25f, Clip->GetPlayLength());
    const double Now = LocalAnimClock();
    float SrcTime = 0.f;
    float OutFade = 1.f;
    if (bLanceThrustHit)
    {
        // Exact 1:1 factory MW19 bayonet impale -> extraction -> weighted recovery (~1.07 s post-impact)
        SrcTime = LanceThrustHitStartSourceTime + static_cast<float>(Now - LanceThrustHitLocalTime) * LanceThrustHitPlayRate;
        if (SrcTime < 0.f || SrcTime >= ClipLen) return false;
        OutFade = FMath::SmoothStep(0.f, 0.16f, ClipLen - SrcTime);
    }
    else
    {
        // Factory-referenced 4-phase horizontal jousting bayonet cadence (total 1.12 s, 100% readable in-frame!):
        //   0.00..0.18 s: crisp MW19 cheek chamber pullback (0.000 -> 0.200 s, 1.11x) synced to jet ignition
        //   0.18..0.25 s: deliberate readable forward horizontal lance stab (0.200 -> 0.233 s, slowed for clarity!)
        //   0.25..0.52 s: horizontal jousting lance hold at +46 -> +28 cm reach (0.233 -> 0.290 s) while turning roll banks the rifle!
        //   0.52..1.12 s: smooth weighted two-hand return to ready stance (0.290 -> ClipLen; yields immediately on fire/ADS)
        const float E = static_cast<float>(Now - LanceThrustStartLocalTime);
        if (E < 0.f || E >= LanceThrustMissDuration) return false;
        if (E < 0.18f)
            SrcTime = FMath::Lerp(0.000f, 0.200f, E / 0.18f);
        else if (E < 0.25f)
            SrcTime = FMath::Lerp(0.200f, 0.233f, (E - 0.18f) / 0.07f);
        else if (E < 0.52f)
            SrcTime = FMath::Lerp(0.233f, 0.290f, (E - 0.25f) / 0.27f);
        else
            SrcTime = FMath::Lerp(0.290f, ClipLen, FMath::SmoothStep(0.52f, LanceThrustMissDuration, E));
        OutFade = FMath::SmoothStep(0.f, 0.14f, LanceThrustMissDuration - E);
    }

    const float Elapsed = FMath::Max(0.f, static_cast<float>(Now - LanceThrustStartLocalTime));
    const float In = FMath::Lerp(0.20f, 1.0f, FMath::SmoothStep(0.f, 0.045f, Elapsed));
    const float Alpha = FMath::Min(In, OutFade) * HipScale;
    if (Alpha <= 1e-4f) return false;

    OutClip = Clip;
    OutSourceTime = FMath::Clamp(SrcTime, 0.f, ClipLen);
    OutAlpha = Alpha;
    OutIsHit = bLanceThrustHit;
    return true;
}

bool UAKMFireLanceKineticComponent::GetLanceThrustCameraState(int32& OutMW19Role, float& OutSourceTime) const
{
    // Decoupled from legacy standing-melee AKMMW19Camera Role 13/14 head-whip:
    // G-key jet-lance charge is now driven purely by the 4-stage Delta Force Vyron camera channel!
    OutMW19Role = 0;
    OutSourceTime = 0.f;
    return false;
}

bool UAKMFireLanceKineticComponent::EvaluateLanceThrustViewmodel(float AdsAlpha, FVector& OutLoc, FQuat& OutRot, bool bIsAimingNow) const
{
    OutLoc = FVector::ZeroVector;
    OutRot = FQuat::Identity;
    if (IsDedicatedServerComp(this) || ChargeStartLocalTime < 0. || LanceThrustStartLocalTime < 0.) return false;

    const float HipScale = bIsAimingNow ? FMath::Square(1.f - FMath::Clamp(AdsAlpha, 0.f, 1.f)) : (1.f - 0.85f * FMath::Clamp(AdsAlpha, 0.f, 1.f));
    if (HipScale <= 1e-4f) return false;

    const double LocalNow = LocalAnimClock();
    const float SinceStart = static_cast<float>(LocalNow - ChargeStartLocalTime);
    const bool bCharging = bFootChargeMoving || ServerClock() < LocalState.ChargeUntil;
    const float SinceImpact = (RamImpactLocalTime > 0.) ? static_cast<float>(LocalNow - RamImpactLocalTime) : -1.f;
    const float SinceEnd = (!bCharging && ChargeEndLocalTime > 0.) ? static_cast<float>(LocalNow - ChargeEndLocalTime) : -1.f;

    if (!bCharging && (SinceImpact < 0.f || SinceImpact > 0.54f) && (SinceEnd < 0.f || SinceEnd > 0.36f))
        return false;

    const float HeatFrac = FMath::Clamp(ActiveChargeHeatSnapshot / HeatMax, 0.f, 1.f);
    const float HeatGain = FMath::Lerp(0.84f, 1.18f, HeatFrac);

    FVector Loc = FVector::ZeroVector;
    float Pitch = 0.f, Yaw = 0.f, Roll = 0.f;

    // 1) Subtle Vyron aerodynamic cant + turning inertia complementing (never masking) the real MW19 bayonet skeletal motion!
    float DashEnvelope = 0.f;
    if (bCharging)
    {
        DashEnvelope = FMath::SmoothStep(0.f, 0.065f, SinceStart);
    }
    else if (!bChargeEndedByImpact && SinceEnd >= 0.f && SinceEnd < 0.34f)
    {
        DashEnvelope = 1.f - FMath::SmoothStep(0.f, 0.32f, SinceEnd);
    }
    else if (bChargeEndedByImpact && SinceImpact >= 0.f && SinceImpact < 0.18f)
    {
        DashEnvelope = 1.f - FMath::SmoothStep(0.f, 0.16f, SinceImpact);
    }

    if (DashEnvelope > 1e-4f)
    {
        const float LaunchPull = FMath::Sin(FMath::Clamp(SinceStart / 0.095f, 0.f, 1.f) * PI) * FMath::Exp(-SinceStart * 12.f);
        const float ThrustPush = FMath::SmoothStep(0.05f, 0.20f, SinceStart);
        const float Rumble = (0.50f + 0.45f * HeatFrac) * DashEnvelope;
        const float VibX = FMath::Sin(SinceStart * 68.f) * 0.12f * Rumble;
        const float VibZ = FMath::Cos(SinceStart * 86.f) * 0.14f * Rumble;
        const float VibRoll = FMath::Sin(SinceStart * 76.f) * 0.42f * Rumble;

        Loc.X += (-1.4f * LaunchPull + 1.8f * ThrustPush + VibX) * DashEnvelope;
        Loc.Y += (0.85f + VyronDynamicRollDeg * 0.24f) * DashEnvelope;
        Loc.Z += (-1.25f + VibZ) * DashEnvelope;

        Pitch += (1.6f * LaunchPull - 2.2f * ThrustPush) * DashEnvelope;
        Yaw   += (VyronDynamicRollDeg * 0.35f) * DashEnvelope;
        Roll  += (-6.5f + VyronDynamicRollDeg * 1.15f + VibRoll) * DashEnvelope;
    }

    // 2) Impact arrest & 2.8 m backward rebound spring synced cleanly to 1.05x MW19 impale/extraction!
    if (bChargeEndedByImpact && SinceImpact >= 0.f && SinceImpact < 0.52f)
    {
        const float T = SinceImpact;
        const float Jam = FMath::Sin(FMath::Clamp(T / 0.065f, 0.f, 1.f) * PI) * (T < 0.065f ? 1.f : 0.f);
        const float RecoilEnv = FMath::SmoothStep(0.020f, 0.085f, T) * FMath::Exp(-T * 6.2f);
        const float SpringOsc = FMath::Cos((T - 0.070f) * 14.5f);
        const float SettleEnv = FMath::SmoothStep(0.0f, 0.10f, 0.52f - T);

        Loc.X += (1.8f * Jam - 3.6f * RecoilEnv * (0.65f + 0.35f * SpringOsc)) * HeatGain * SettleEnv;
        Loc.Z += (-0.6f * Jam + 1.5f * RecoilEnv * SpringOsc) * HeatGain * SettleEnv;
        Pitch += (-2.0f * Jam + 5.6f * RecoilEnv * (0.58f + 0.42f * SpringOsc)) * HeatGain * SettleEnv;
        Roll  += (6.8f * RecoilEnv * SpringOsc) * HeatGain * SettleEnv;
        Yaw   += (1.6f * VyronImpactYawSign * RecoilEnv) * HeatGain * SettleEnv;
    }

    OutLoc = Loc * HipScale;
    OutRot = FRotator(Pitch * HipScale, Yaw * HipScale, Roll * HipScale).Quaternion();
    return !OutLoc.IsNearlyZero(1e-4f) || !OutRot.Equals(FQuat::Identity, 1e-4f);
}

bool UAKMFireLanceKineticComponent::EvaluateLanceThrustCamera(float AdsAlpha, FVector& OutLoc, FRotator& OutRot, float& OutFovDelta) const
{
    OutLoc = FVector::ZeroVector;
    OutRot = FRotator::ZeroRotator;
    OutFovDelta = 0.f;
    if (IsDedicatedServerComp(this) || !IsVyronCameraActive()) return false;

    const float AdsEase = 1.f - 0.55f * FMath::Clamp(AdsAlpha, 0.f, 1.f);
    OutLoc = FVector(VyronCamX, 0.f, VyronCamZ) * AdsEase;
    OutRot = FRotator(VyronCamPitch * AdsEase, VyronCamYaw * AdsEase, VyronCamRoll * AdsEase);
    OutFovDelta = VyronFovV * (1.f - 0.45f * FMath::Clamp(AdsAlpha, 0.f, 1.f));
    return !OutLoc.IsNearlyZero(1e-3f) || !OutRot.IsNearlyZero(1e-3f) || FMath::Abs(OutFovDelta) > 0.01f;
}

bool UAKMFireLanceKineticComponent::EvaluateLancePostProcess(float AdsAlpha, float& OutFringe, float& OutVignette, float& OutMotionBlur) const
{
    OutFringe = 0.f;
    OutVignette = 0.f;
    OutMotionBlur = 0.f;
    if (IsDedicatedServerComp(this)) return false;
    const float AdsEase = 1.f - 0.50f * FMath::Clamp(AdsAlpha, 0.f, 1.f);
    OutFringe = VyronFringe * AdsEase;
    OutVignette = VyronVignette * AdsEase;
    OutMotionBlur = VyronMotionBlur * AdsEase;
    return OutFringe > 0.005f || OutVignette > 0.005f || OutMotionBlur > 0.005f;
}

float UAKMFireLanceKineticComponent::LiveHeatPoints() const
{
    return HeatPointsAt(LocalState, ServerClock());
}

float UAKMFireLanceKineticComponent::ActiveChargeHeatPoints() const
{
    if (IsJetChargeActive())
        return FMath::Clamp(FMath::Max(ActiveChargeHeatSnapshot, LocalState.ActiveChargeHeat), 0.f, HeatMax);
    return LiveHeatPoints();
}

uint8 UAKMFireLanceKineticComponent::LiveHeatStage() const
{
    const float H = LiveHeatPoints();
    if (H >= HeatMaxGlow) return 3;
    if (H >= HeatHot) return 2;
    if (H >= HeatWarm) return 1;
    return 0;
}

float UAKMFireLanceKineticComponent::CooldownRemainingSeconds() const
{
    if (HasNoAbilityCooldown()) return 0.f;
    return FMath::Max(0.f, static_cast<float>(LocalState.CooldownUntil - ServerClock()));
}

float UAKMFireLanceKineticComponent::CooldownFraction() const
{
    const float Rem = CooldownRemainingSeconds();
    return Rem > 0.f ? FMath::Clamp(Rem / ChargeCooldown, 0.f, 1.f) : 0.f;
}

void UAKMFireLanceKineticComponent::GetRotorTelemetry(
    float& OutSpinDegPerSec, float& OutCoreHeat01, float& OutMachAlpha, float& OutOverload01, float* OutSurge01) const
{
    const bool bCharging = IsJetChargeActive();
    const float HeatPts = bCharging ? ActiveChargeHeatPoints() : LiveHeatPoints();
    const float H = FMath::Clamp(HeatPts / HeatMax, 0.f, 1.f);

    if (HeatPts >= HeatMaxGlow)
    {
        OutSpinDegPerSec = 3200.f;
        OutCoreHeat01 = 1.00f;
        OutMachAlpha = 0.96f;
        OutOverload01 = 1.00f;
    }
    else if (HeatPts >= HeatHot)
    {
        const float F = FMath::Clamp((HeatPts - HeatHot) / (HeatMaxGlow - HeatHot), 0.f, 1.f);
        OutSpinDegPerSec = FMath::Lerp(2050.f, 2950.f, F);
        OutCoreHeat01 = FMath::Lerp(0.76f, 0.96f, F);
        OutMachAlpha = FMath::Lerp(0.56f, 0.90f, F);
        OutOverload01 = FMath::Lerp(0.24f, 0.78f, F);
    }
    else if (HeatPts >= HeatWarm)
    {
        const float F = FMath::Clamp((HeatPts - HeatWarm) / (HeatHot - HeatWarm), 0.f, 1.f);
        OutSpinDegPerSec = FMath::Lerp(1100.f, 1950.f, F);
        OutCoreHeat01 = FMath::Lerp(0.48f, 0.74f, F);
        OutMachAlpha = FMath::Lerp(0.24f, 0.52f, F);
        OutOverload01 = FMath::Lerp(0.0f, 0.18f, F);
    }
    else
    {
        const float F = FMath::Clamp(HeatPts / HeatWarm, 0.f, 1.f);
        OutSpinDegPerSec = FMath::Lerp(320.f, 950.f, F);
        OutCoreHeat01 = FMath::Lerp(0.24f, 0.46f, F);
        OutMachAlpha = FMath::Lerp(0.0f, 0.18f, F);
        OutOverload01 = 0.f;
    }

    if (bCharging)
    {
        OutSpinDegPerSec = FMath::Max(OutSpinDegPerSec, FMath::Lerp(2100.f, 3400.f, H));
        OutCoreHeat01 = FMath::Max(OutCoreHeat01, FMath::Lerp(0.68f, 1.0f, H));
        OutMachAlpha = FMath::Max(OutMachAlpha, FMath::Lerp(0.52f, 1.0f, H));
        OutOverload01 = FMath::Max(OutOverload01, FMath::Lerp(0.22f, 1.0f, H));
    }
    if (OutSurge01)
        *OutSurge01 = bCharging ? FMath::Lerp(0.55f, 1.0f, H) : 0.0f;
}

// ─────────────────────────────────────────────────────────────────────────────
// Firing Heat Commit (Deduplicated Per Shot Sequence!)
// ─────────────────────────────────────────────────────────────────────────────
float UAKMFireLanceKineticComponent::CommitShot(const FString& Instance, uint32 Sequence)
{
    if (ActiveInstance.IsEmpty() || ActiveInstance != Instance || !GetWorld()) return 0.f;
    if (Sequence != 0 && Sequence == LastCommittedShotSeq)
        return LiveHeatPoints();
    if (Sequence != 0)
        LastCommittedShotSeq = Sequence;

    const double Now = ServerClock();
    const float LivePts = HeatPointsAt(LocalState, Now);
    float NextPts = FMath::Min(HeatMax, LivePts + HeatPerShot);
    if (HeatMax - NextPts <= 0.05f) NextPts = HeatMax; // Exact 30th consecutive shot lands cleanly on 100.0
    LocalState.HeatPoints = NextPts;
    LocalState.CoolAt = Now + HeatCoolDelaySeconds;
    if (Sequence != 0)
        LocalState.Sequence = Sequence;

    PublishState(Now, true);
    return LocalState.HeatPoints;
}

// ─────────────────────────────────────────────────────────────────────────────
// Active G-Key: Foot / Mid-Air Solid-Arrest Jet-Lance Charge (Disabled on Mount!)
// ─────────────────────────────────────────────────────────────────────────────
bool UAKMFireLanceKineticComponent::CanTriggerCharge() const
{
    const auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
    if (!Char || !IsWeaponActiveForG()) return false;
    if (IsMountedBlocked()) return false;
    if (Char->IsTraversing() || Char->IsDodging()) return false;
    if (const auto* Move = Cast<UFPSCharacterMovementComponent>(Char->GetCharacterMovement()); Move && Move->IsBipodMovementLocked())
        return false;
    const double Now = ServerClock();
    if (bFootChargeMoving || Now < LocalState.ChargeUntil) return false;
    if (!HasNoAbilityCooldown() && Now < LocalState.CooldownUntil) return false;
    if (Char->IsLocallyControlled() && Char->IsCastBlockingLeftHandAction()
        && Char->GetWeaponState() != EAKMWeaponState::QuickCombat)
        return false;
    if (const auto* Move = Char->GetCharacterMovement(); Move && Move->IsFalling() && bAirChargeUsed)
        return false;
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
                if (IsMountedBlocked())
                    M->PostNotice(TEXT("骑乘状态不可释放"), TEXT("下马后可发动火长矛冲锋"));
                else if (CooldownRemainingSeconds() > 0.f)
                    M->PostNotice(TEXT("喷气突进冷却中"), FString::Printf(TEXT("剩余 %.1f s"), CooldownRemainingSeconds()));
                else if (bAirChargeUsed)
                    M->PostNotice(TEXT("滞空突进已耗尽"), TEXT("落地后重置空中喷气突进"));
            }
        }
        return;
    }

    FVector AimDir = Char->FirstPersonCamera ? Char->FirstPersonCamera->GetForwardVector() : Char->GetBaseAimRotation().Vector();
    AimDir = AimDir.GetSafeNormal2D();
    if (AimDir.IsNearlyZero()) AimDir = Char->GetActorForwardVector().GetSafeNormal2D();

    const uint32 Token = ++LocalChargeTokenCounter;
    if (Char->HasAuthority())
    {
        ActivateJetChargeAuthority(AimDir, Token);
    }
    else
    {
        // Zero-latency client prediction for foot/air jet charge (uses EFPSMeleeMove::FireLanceJetCharge!)
        const double Now = ServerClock();
        if (Char->IsSliding()) Char->ApplyNetSlideFlag(false, false);
        Char->PrepareWeaponForFireLanceCharge();
        if (const auto* Move = Char->GetCharacterMovement(); Move && Move->IsFalling())
            bAirChargeUsed = true;

        ActiveChargeToken = Token;
        ActiveChargeHeatSnapshot = LiveHeatPoints();
        bFootChargeMoving = true;
        bChargePendingSettlement = true;
        bChargeImpactSettled = false;
        bLocalPredictedCharge = true;
        bLocalPredictedArrest = false;
        FootChargeDir = AimDir;
        FootChargeElapsed = 0.f;
        FootChargeMovedCM = 0.f;
        LocalState.ActiveChargeHeat = ActiveChargeHeatSnapshot;
        LocalState.ChargeUntil = Now + FootChargeDuration;
        LocalState.LastChargeDir = AimDir;
        if (auto* Move = Cast<UFPSCharacterMovementComponent>(Char->GetCharacterMovement()))
            Move->BeginMeleeLungeRequest(EFPSMeleeMove::FireLanceJetCharge, AimDir);
        StartChargePresentation(AimDir, FMath::Clamp(ActiveChargeHeatSnapshot / HeatMax, 0.f, 1.f));
        SetComponentTickEnabled(true);
        ServerTriggerJetCharge(AimDir, Token);
    }
}

void UAKMFireLanceKineticComponent::ServerTriggerJetCharge_Implementation(FVector_NetQuantizeNormal ClientAimDir, uint32 ClientToken)
{
    FVector Dir = FVector(ClientAimDir);
    if (Dir.ContainsNaN() || Dir.GetSafeNormal2D().IsNearlyZero())
        Dir = GetOwner() ? GetOwner()->GetActorForwardVector().GetSafeNormal2D() : FVector::ForwardVector;
    else
        Dir = Dir.GetSafeNormal2D();

    if (!ActivateJetChargeAuthority(Dir, ClientToken))
        ClientJetChargeRejected();
}

void UAKMFireLanceKineticComponent::ServerReportChargeImpact_Implementation(
    uint32 ClientToken, FVector_NetQuantize10 ImpactPos, FVector_NetQuantizeNormal ImpactNormal, AActor* DirectHitActor)
{
    if (!GetOwner() || !GetOwner()->HasAuthority()) return;
    if (!bChargePendingSettlement || bChargeImpactSettled || ClientToken != ActiveChargeToken) return;
    const double Now = ServerClock();
    if (Now > LocalState.ChargeUntil + 0.45) return;

    const FVector OwnerLoc = GetOwner()->GetActorLocation();
    const FVector RawPos = FVector(ImpactPos);
    const FVector SafePos = (!RawPos.ContainsNaN() && FVector::DistSquared(OwnerLoc, RawPos) <= FMath::Square(260.f))
        ? RawPos
        : (OwnerLoc + FootChargeDir * 44.f + FVector(0.f, 0.f, 24.f));
    FVector SafeNorm = FVector(ImpactNormal);
    if (SafeNorm.ContainsNaN() || SafeNorm.IsNearlyZero())
        SafeNorm = -FootChargeDir;
    else
        SafeNorm = SafeNorm.GetSafeNormal();

    AActor* ValidDirect = (IsValid(DirectHitActor) && FVector::DistSquared(OwnerLoc, DirectHitActor->GetActorLocation()) <= FMath::Square(420.f))
        ? DirectHitActor
        : nullptr;
    SettleChargeImpactAuthority(SafePos, SafeNorm, ValidDirect);
}

void UAKMFireLanceKineticComponent::ServerReportChargeUnobstructed_Implementation(uint32 ClientToken)
{
    if (!GetOwner() || !GetOwner()->HasAuthority()) return;
    if (!bChargePendingSettlement || bChargeImpactSettled || ClientToken != ActiveChargeToken) return;
    FinishUnobstructedChargeAuthority();
}

void UAKMFireLanceKineticComponent::ClientJetChargeRejected_Implementation()
{
    bFootChargeMoving = false;
    bChargePendingSettlement = false;
    bChargeImpactSettled = false;
    bLocalPredictedCharge = false;
    bLocalPredictedArrest = false;
    if (auto* Char = Cast<AFPSGAMECharacter>(GetOwner()))
        if (auto* Move = Cast<UFPSCharacterMovementComponent>(Char->GetCharacterMovement()))
            Move->CancelFireLanceChargeMove();
    LocalState = KineticState;
    StopActiveChargeVFX();
    if (auto* Char = Cast<AFPSGAMECharacter>(GetOwner()); Char && Char->IsLocallyControlled())
    {
        if (auto* M = Char->GetGameInstance() ? Char->GetGameInstance()->GetSubsystem<UColdSteelStatusModel>() : nullptr)
            M->PostNotice(TEXT("无法喷气突进"), TEXT("骑乘禁用、冷却中或动作被阻断"));
    }
}

void UAKMFireLanceKineticComponent::TriggerLocalRamHitSwitch(double LocalNow)
{
    if (IsDedicatedServerComp(this) || LanceThrustStartLocalTime < 0.) return;
    RamImpactLocalTime = LocalNow;
    ChargeEndLocalTime = LocalNow;
    bChargeEndedByImpact = true;
    VyronImpactYawSign = ((ActiveChargeToken & 1u) == 0u) ? 1.f : -1.f;
    if (bLanceThrustHit) return;
    bLanceThrustHit = true;
    LanceThrustHitLocalTime = LocalNow;
    // Jump cleanly into BayonetHitAnim's impact brace peak (f13 = 0.217 s) so the impact recoil snaps immediately!
    LanceThrustHitStartSourceTime = 0.217f;
}

void UAKMFireLanceKineticComponent::ClientNotifyChargeArrest_Implementation(
    uint32 ClientToken, FVector_NetQuantize10 BlastOrigin, FVector_NetQuantizeNormal BlastDir, float HeatFrac, bool bKilledReset, bool bHitTarget)
{
    if (IsDedicatedServerComp(this)) return;
    if (ClientToken != 0 && ClientToken != ActiveChargeToken && !bFootChargeMoving) return;

    const double Now = ServerClock();
    bFootChargeMoving = false;
    bChargePendingSettlement = false;
    bChargeImpactSettled = true;
    LocalState.ChargeUntil = Now;
    LocalState.ActiveChargeHeat = 0.f;
    if (bKilledReset)
    {
        LocalState.CooldownUntil = 0.;
        LocalState.HeatPoints = FMath::Max(LiveHeatPoints(), HeatMax * KillHeatRefundRatio);
        LocalState.CoolAt = Now + HeatCoolDelaySeconds;
        bAirChargeUsed = false;
        if (auto* Char = Cast<AFPSGAMECharacter>(GetOwner()); Char && Char->IsLocallyControlled())
        {
            if (auto* M = Char->GetGameInstance() ? Char->GetGameInstance()->GetSubsystem<UColdSteelStatusModel>() : nullptr)
                M->PostNotice(TEXT("突刺击杀重置"), TEXT("突进冷却已刷新，返还 50% 过热条"));
        }
    }
    else
    {
        LocalState.HeatPoints = 0.f;
        LocalState.CoolAt = 0.;
    }
    if (auto* Char = Cast<AFPSGAMECharacter>(GetOwner()))
        if (auto* Move = Cast<UFPSCharacterMovementComponent>(Char->GetCharacterMovement()))
            Move->CancelFireLanceChargeMove();

    TriggerLocalRamHitSwitch(LocalAnimClock());
    const double WorldNow = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.;
    if (!bLocalPredictedArrest && (WorldNow - LastLocalBlastTime) > 0.20)
    {
        LastLocalBlastTime = WorldNow;
        SpawnUmbrellaBlastLocal(FVector(BlastOrigin), FVector(BlastDir), FMath::Clamp(HeatFrac, 0.f, 1.f), true, bHitTarget);
    }
    else if (bHitTarget)
    {
        // Even if the arrest burst was predicted as a wall hit, fire melee hit feedback if umbrella AOE hit a monster!
        PlayMeleeTargetHitFeedbackLocal(FVector(BlastOrigin), FMath::Clamp(HeatFrac, 0.f, 1.f));
    }
    bLocalPredictedArrest = false;
    JetPlumeUntil = FMath::Min(JetPlumeUntil, Now + 0.35);
}

void UAKMFireLanceKineticComponent::MulticastPlayUmbrellaBlast_Implementation(
    FVector_NetQuantize10 BlastOrigin, FVector_NetQuantizeNormal BlastDir, float HeatFrac, bool bHitTarget)
{
    if (IsDedicatedServerComp(this) || !GetWorld()) return;
    const auto* Pawn = Cast<APawn>(GetOwner());
    const bool bLocalOwner = Pawn && Pawn->IsLocallyControlled();
    const double WorldNow = GetWorld()->GetTimeSeconds();
    if (bLocalOwner && (WorldNow - LastLocalBlastTime) < 0.85)
        return; // Already predicted at 0 ms on local client (wide 850 ms guard prevents high-RTT double burst!)
    SpawnUmbrellaBlastLocal(FVector(BlastOrigin), FVector(BlastDir), FMath::Clamp(HeatFrac, 0.f, 1.f), true, bHitTarget);
}

void UAKMFireLanceKineticComponent::SpawnBayonetContactSparkBurst(const FVector& ImpactPos, const FVector& ImpactNormal)
{
    if (IsDedicatedServerComp(this) || !GetWorld()) return;
    SpawnRamImpactLocal(ImpactPos, ImpactNormal, false);
}

bool UAKMFireLanceKineticComponent::ActivateJetChargeAuthority(const FVector& AimDir, uint32 ClientToken)
{
    auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
    if (!Char || !Char->HasAuthority() || ActiveInstance.IsEmpty() || !CanTriggerCharge()) return false;

    const double Now = ServerClock();
    if (Char->IsLocallyControlled())
        Char->PrepareWeaponForFireLanceCharge();
    if (Char->IsSliding())
        Char->ApplyNetSlideFlag(false, false);
    if (const auto* Move = Char->GetCharacterMovement(); Move && Move->IsFalling())
        bAirChargeUsed = true;

    // Snapshot accumulated firing heat at launch (pauses passive decay until impact or unobstructed finish!)
    ActiveChargeHeatSnapshot = LiveHeatPoints();
    ActiveChargeToken = ClientToken;
    bFootChargeMoving = true;
    bChargePendingSettlement = true;
    bChargeImpactSettled = false;
    FootChargeDir = AimDir;
    FootChargeElapsed = 0.f;
    FootChargeMovedCM = 0.f;

    LocalState.CooldownUntil = HasNoAbilityCooldown() ? 0. : (Now + ChargeCooldown);
    LocalState.HeatPoints = ActiveChargeHeatSnapshot;
    LocalState.CoolAt = Now + FootChargeDuration + HeatCoolDelaySeconds;
    LocalState.ActiveChargeHeat = ActiveChargeHeatSnapshot;
    LocalState.ChargeUntil = Now + FootChargeDuration;
    ++LocalState.PulseSerial;
    LocalState.LastChargeDir = AimDir;
    AuthorityDashOpenUntil = Now + FootChargeDuration + 0.55;

    PublishState(Now, true);

    if (!IsDedicatedServerComp(this))
    {
        PresentedPulseSerial = LocalState.PulseSerial;
        StartChargePresentation(AimDir, FMath::Clamp(ActiveChargeHeatSnapshot / HeatMax, 0.f, 1.f));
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
// Foot / Mid-Air Solid-Arrest Charge Step, 90-Deg Umbrella AOE & Opposite Knockback
// ─────────────────────────────────────────────────────────────────────────────
FVector UAKMFireLanceKineticComponent::ComputeSafeBlastOrigin(
    const FVector& RawImpactPos, const FVector& RawImpactNormal, const FVector& ChargeDir, bool bHitMonster) const
{
    const AActor* Owner = GetOwner();
    const FVector OwnerChest = Owner ? (Owner->GetActorLocation() + FVector(0.f, 0.f, 45.f)) : RawImpactPos;
    const FVector SafeDir = ChargeDir.GetSafeNormal2D(SMALL_NUMBER, FVector::ForwardVector);
    FVector Origin = RawImpactPos;

    if (bHitMonster)
    {
        // Anchor just in front of muzzle/impact interface so nearby targets in the 90-deg fan have clear LOS
        Origin = FMath::Lerp(OwnerChest, RawImpactPos, 0.58f) - SafeDir * 12.f;
        Origin.Z = OwnerChest.Z;
    }
    else
    {
        // Back off hard surface along impact normal + reverse charge dir so wall trace NEVER self-occludes!
        const FVector SafeNorm = RawImpactNormal.GetSafeNormal(SMALL_NUMBER, -SafeDir);
        Origin = RawImpactPos + SafeNorm * 16.f - SafeDir * 12.f;
        Origin.Z = FMath::Clamp(Origin.Z, OwnerChest.Z - 35.f, OwnerChest.Z + 35.f);
    }

    // Final safety guarantee: ensure BlastOrigin itself is on the unobstructed side of any wall from OwnerChest
    FHitResult SafetyHit;
    if (Owner && FireMagic::TraceSurface(const_cast<AActor*>(Owner), OwnerChest, Origin, SafetyHit, true))
        Origin = SafetyHit.ImpactPoint + SafetyHit.ImpactNormal * 14.f;
    return Origin;
}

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
    auto CurveAt = [](float T) -> float
    {
        const float U = FMath::Clamp(T / FootChargeDuration, 0.f, 1.f);
        return FMath::Pow(U, 0.82f) * (1.f - 0.12f * U * U) / 0.88f;
    };
    const float TargetDist = FMath::Min(FootChargeDistanceCM, CurveAt(FootChargeElapsed) * FootChargeDistanceCM);
    const float StepDist = FMath::Max(0.f, TargetDist - FootChargeMovedCM);
    const bool bFinishing = (FootChargeElapsed >= FootChargeDuration - KINDA_SMALL_NUMBER);

    const bool bDriveMovement = Char->IsLocallyControlled();
    bool bArrested = false;
    FHitResult BlockHit;

    if (bDriveMovement && StepDist > 0.05f)
    {
        const FVector Moved = Move->ApplyFireLanceChargeStep(FootChargeDir, StepDist, bFinishing, bArrested, BlockHit);
        const float ForwardMoved = FMath::Max(0.f, static_cast<float>(FVector::DotProduct(Moved, FootChargeDir)));
        FootChargeMovedCM += ForwardMoved;
        if (!Char->HasAuthority() && !bArrested)
            Move->RecordMeleeLungeStep(ForwardMoved);

        if (!bArrested && Move->IsFalling())
        {
            Move->Velocity.X = FootChargeDir.X * 680.f;
            Move->Velocity.Y = FootChargeDir.Y * 680.f;
            Move->Velocity.Z = FMath::Max(Move->Velocity.Z, -120.f);
            Move->UpdateComponentVelocity();
        }

        // Catch-all guard: anything else preventing forward movement arrests cleanly
        if (!bArrested && StepDist >= 10.f && ForwardMoved < StepDist * 0.20f)
        {
            bArrested = true;
            BlockHit.bBlockingHit = true;
            BlockHit.ImpactPoint = Char->GetActorLocation() + FootChargeDir * 44.f + FVector(0.f, 0.f, 24.f);
            BlockHit.ImpactNormal = -FootChargeDir;
        }
    }
    else if (!bDriveMovement)
    {
        // Remote server pawn: authoritative collision runs inside FPSMeleeMovementNetwork -> NotifyServerMovementArrest!
        FootChargeMovedCM = TargetDist;
    }

    if (bArrested)
    {
        bFootChargeMoving = false;
        Move->CancelFireLanceChargeMove();

        const FVector ImpactPos = !BlockHit.ImpactPoint.IsNearlyZero()
            ? FVector(BlockHit.ImpactPoint)
            : (Char->GetActorLocation() + FootChargeDir * 44.f + FVector(0.f, 0.f, 24.f));
        const FVector ImpactNormal = !BlockHit.ImpactNormal.IsNearlyZero()
            ? FVector(BlockHit.ImpactNormal)
            : -FootChargeDir;
        AActor* DirectActor = BlockHit.GetActor();

        if (Char->HasAuthority())
        {
            SettleChargeImpactAuthority(ImpactPos, ImpactNormal, DirectActor);
        }
        else if (Char->IsLocallyControlled())
        {
            // Zero-latency client prediction for impact brace, backward rebound, cleared heat & 90-deg umbrella burst!
            bChargePendingSettlement = false;
            bChargeImpactSettled = true;
            bLocalPredictedArrest = true;
            const float HeatFrac = FMath::Clamp(ActiveChargeHeatSnapshot / HeatMax, 0.f, 1.f);
            const bool bHitMonster = IsLivingHostileMonsterActor(Char, DirectActor);
            const FVector SafeOrigin = ComputeSafeBlastOrigin(ImpactPos, ImpactNormal, FootChargeDir, bHitMonster);

            LocalState.HeatPoints = 0.f;
            LocalState.CoolAt = 0.;
            LocalState.ActiveChargeHeat = 0.f;
            LocalState.ChargeUntil = Now;
            JetPlumeUntil = FMath::Min(JetPlumeUntil, Now + 0.35);

            TriggerLocalRamHitSwitch(LocalAnimClock());
            Move->ApplySelfRecoilPushLocal(-FootChargeDir, PlayerReboundDistanceCM);
            if (GetWorld())
                LastLocalBlastTime = GetWorld()->GetTimeSeconds();
            SpawnUmbrellaBlastLocal(SafeOrigin, FootChargeDir, HeatFrac, true, bHitMonster);
            ServerReportChargeImpact(ActiveChargeToken, ImpactPos, ImpactNormal, DirectActor);
        }
        return;
    }

    if (bFinishing || Now >= LocalState.ChargeUntil || PrevElapsed >= FootChargeDuration)
    {
        bFootChargeMoving = false;
        if (Char->HasAuthority())
        {
            // Standalone / Listen Host finished full unobstructed 9.5 m dash -> retain 50% heat!
            if (Char->IsLocallyControlled() && bChargePendingSettlement && !bChargeImpactSettled)
                FinishUnobstructedChargeAuthority();
        }
        else if (Char->IsLocallyControlled() && bChargePendingSettlement && !bChargeImpactSettled)
        {
            bChargePendingSettlement = false;
            LocalState.HeatPoints = FMath::Clamp(ActiveChargeHeatSnapshot * UnobstructedHeatRetainRatio, 0.f, HeatMax);
            LocalState.CoolAt = Now + HeatCoolDelaySeconds;
            LocalState.ActiveChargeHeat = 0.f;
            ServerReportChargeUnobstructed(ActiveChargeToken);
        }
    }
}

void UAKMFireLanceKineticComponent::SettleChargeImpactAuthority(
    const FVector& RawImpactPos, const FVector& RawImpactNormal, AActor* DirectHitActor)
{
    auto* OwnerChar = Cast<AFPSGAMECharacter>(GetOwner());
    if (!OwnerChar || !OwnerChar->HasAuthority() || bChargeImpactSettled) return;

    const double Now = ServerClock();
    bFootChargeMoving = false;
    bChargePendingSettlement = false;
    bChargeImpactSettled = true;
    AuthorityDashOpenUntil = 0.;

    const FVector ChargeDir = FootChargeDir.GetSafeNormal2D(SMALL_NUMBER, OwnerChar->GetActorForwardVector().GetSafeNormal2D());
    const float UsedHeat = FMath::Clamp(ActiveChargeHeatSnapshot, 0.f, HeatMax);
    const float HeatFrac = FMath::Clamp(UsedHeat / HeatMax, 0.f, 1.f);
    const bool bHitMonster = IsLivingHostileMonsterActor(OwnerChar, DirectHitActor);
    const FVector BlastOrigin = ComputeSafeBlastOrigin(RawImpactPos, RawImpactNormal, ChargeDir, bHitMonster);

    // 1) Stop any pending forward charge replay & apply opposite-direction player rebound (~2.8 m, native net root motion!)
    if (auto* Move = Cast<UFPSCharacterMovementComponent>(OwnerChar->GetCharacterMovement()))
    {
        Move->CancelFireLanceChargeMove();
        Move->ApplySelfRecoilPush(-ChargeDir, PlayerReboundDistanceCM);
    }

    // 2) Clear accumulated heat to 0 after detonation!
    LocalState.HeatPoints = 0.f;
    LocalState.CoolAt = 0.;
    LocalState.ActiveChargeHeat = 0.f;
    LocalState.ChargeUntil = Now;
    ++LocalState.DetonateSerial;

    // 3) Forward 90-degree umbrella small-range AOE (3.5 m, +/-45 deg) scaled by:
    //    - Primary: Overheat Overload magnitude (0.60x at 0% -> 2.08x at 50% -> 4.20x at 100% full overload)
    //    - Primary: Player Panel Physical Damage (Character Panel ATK + Active FireLance Weapon Physical Panel)
    //    - Secondary: Player Panel Magic Damage (Character Panel MATK + Magic Damage Bonus)
    float CharPhysAtk = 15.f;
    float WeaponPhysDmg = 44.f;
    float MagicAtk = 20.f;
    float CritChance = 10.f;
    float CritBonus = 0.50f;
    float FoodPhysDmgMul = 1.f;
    float MagicDmgBonus = 0.f;
    if (const UColdSteelStatusModel* Model = ResolveModel())
    {
        CharPhysAtk = FMath::Max(10.f, Model->Derived(TEXT("atk")));
        MagicAtk = FMath::Max(0.f, Model->Derived(TEXT("matk")));
        CritChance = FMath::Clamp(Model->Derived(TEXT("crit")), 0.f, 100.f);
        CritBonus = FMath::Max(0.f, float(Model->CriticalStrikeEffect().CriticalDamageBonus)
            + float(Model->EquipmentBonus(TEXT("critDamageBonus"))));
        FoodPhysDmgMul = FMath::Max(0.1f, Model->FoodPhysicalDamageMultiplier());
        const auto RuneMods = ColdSteelMelee::EquippedModifiers(Model);
        MagicDmgBonus = FMath::Max(0.f, float((1.0 + Model->SetEffect(TEXT("magicDamage"))) * RuneMods.MagicDamage - 1.0));

        if (const FColdSteelItem* ActiveGun = Model->ActiveFirearm())
        {
            if (const UGunsmithSystem* Gunsmith = OwnerChar->GetGameInstance()
                ? OwnerChar->GetGameInstance()->GetSubsystem<UGunsmithSystem>() : nullptr)
            {
                if (Gunsmith->Weapon(ActiveGun->Definition))
                {
                    const auto InstalledParts = Gunsmith->Installed(*ActiveGun);
                    const auto GunStats = Gunsmith->Calculate(ActiveGun->Definition, InstalledParts);
                    const FWeaponDamageParts Parts = ColdSteelWeaponStats::DamageParts(*ActiveGun, Model, GunStats);
                    WeaponPhysDmg = FMath::Max(15.f, float(Parts.BasePhysical + Parts.AddedPhysical));
                }
            }
        }
    }

    const float PhysTerm = (CharPhysAtk * ChargeCharPhysScale + WeaponPhysDmg * ChargeWeaponPhysScale) * FoodPhysDmgMul;
    const float MagicTerm = MagicAtk * ChargeMagicScale * (1.f + MagicDmgBonus);
    const float BasePanel = ChargeBaseFlat + PhysTerm + MagicTerm;
    const float HeatMult = ChargeHeatBaseScale + ChargeHeatLinearScale * HeatFrac + ChargeHeatOverloadQuad * HeatFrac * HeatFrac;
    const float BlastDamage = FMath::Max(25.f, FMath::FloorToFloat(BasePanel * HeatMult));
    const float BlastPenetration = FMath::Lerp(ChargePenMin, ChargePenMax, HeatFrac);
    const float ToughnessDmg = FMath::Lerp(ChargeToughnessMin, ChargeToughnessMax, HeatFrac);
    const int32 BurnStacks = (UsedHeat >= HeatHot) ? 3 : ((UsedHeat >= HeatWarm) ? 2 : 1);
    const float TargetKnockbackCM = FMath::Lerp(TargetKnockbackMinCM, TargetKnockbackMaxCM, HeatFrac);
    const float TargetStunSec = FMath::Lerp(0.45f, 0.90f, HeatFrac);
    const float CosHalf = FMath::Cos(FMath::DegreesToRadians(UmbrellaHalfAngleDeg));

    TArray<AActor*> Candidates;
    GatherHostileUmbrellaCandidates(OwnerChar, BlastOrigin, UmbrellaRangeCM, DirectHitActor, Candidates);

    bool bHitAnyTarget = bHitMonster;
    bool bKilledAnyTarget = false;
    for (AActor* Victim : Candidates)
    {
        if (!IsValid(Victim)) continue;
        const bool bIsDirect = (Victim == DirectHitActor);
        if (!bIsDirect)
        {
            const FVector TargetPos = Victim->GetActorLocation() + FVector(0.f, 0.f, 55.f);
            const FVector ToTarget = TargetPos - BlastOrigin;
            const float Dist = ToTarget.Size();
            if (Dist > UmbrellaRangeCM || FMath::Abs(ToTarget.Z) > 200.f) continue;
            const FVector ToDir2D = ToTarget.GetSafeNormal2D();
            if (!ToDir2D.IsNearlyZero())
            {
                const float Dot2D = static_cast<float>(FVector::DotProduct(ChargeDir, ToDir2D));
                if (Dist > UmbrellaCloseGraceCM && Dot2D < CosHalf) continue;
                if (Dist <= UmbrellaCloseGraceCM && Dot2D < 0.15f) continue;
            }
        }

        auto* Combat = Victim->FindComponentByClass<UMonsterCombatComponent>();
        if (!Combat || Combat->IsDead()) continue;

        bool bCrit = false;
        // MagicDmgBonus already applied strictly to the secondary MagicTerm above so mage sets don't double-scale PhysTerm!
        const CombatFormulaRuntime::MagicHit MagicCtx{CritChance, CritBonus, BlastPenetration, 0.f, &bCrit, false};
        TGuardValue<const CombatFormulaRuntime::MagicHit*> MagicScope(CombatFormulaRuntime::ActiveMagicHit, &MagicCtx);
        auto Deal = [&]()
        {
            return UGameplayStatics::ApplyDamage(
                Victim, BlastDamage, OwnerChar->GetController(), OwnerChar, UBurnStatusMagicDamage::StaticClass());
        };
        const float Applied = Combat->ApplyHitWithToughnessScale(1.f, Deal, -1.f, ToughnessDmg);
        const bool bVictimDied = !IsValid(Victim) || Combat->IsDead();
        if (Applied > 0.f || bVictimDied)
            bHitAnyTarget = true;
        if (bVictimDied)
            bKilledAnyTarget = true;
        if (Applied > 0.f)
        {
            ColdSteelSpellFeedback::NotifyHit(OwnerChar, Victim, Applied, *Combat, bCrit, true, EStaffSpellElement::Fire);
            if (!bVictimDied)
            {
                if (auto* St = UCombatStatusFormula::GetOrAdd(Victim))
                    St->AddBurn(OwnerChar, FMath::Max(10.f, MagicAtk), BurnStacks, 5.0f, 0.45f, 0.5f);

                // Knock back knockbackable targets outward along the 90-deg umbrella;
                // Bosses / Lords / immovable targets stay planted while eating full damage & heavy poise break!
                if (!Combat->IsShieldChargeImmovable()
                    && !Victim->ActorHasTag(TEXT("KnockbackImmune"))
                    && !Victim->ActorHasTag(TEXT("KnockdownImmune")))
                {
                    FVector Out2D = (Victim->GetActorLocation() - BlastOrigin).GetSafeNormal2D();
                    if (Out2D.IsNearlyZero()) Out2D = ChargeDir;
                    const FVector PushDir = (ChargeDir * 0.65f + Out2D * 0.35f).GetSafeNormal2D();
                    Combat->ReceiveDirectedStun(OwnerChar, TargetStunSec, PushDir, TargetKnockbackCM);
                }
            }
        }
    }

    // 3b) Kill Reset: killing ANY target with thrust detonation immediately refreshes CD & refunds 50% overheat bar!
    if (bKilledAnyTarget)
    {
        LocalState.CooldownUntil = 0.;
        ++LocalState.SlotFlashSerial;
        LocalState.HeatPoints = HeatMax * KillHeatRefundRatio;
        LocalState.CoolAt = Now + HeatCoolDelaySeconds;
        bAirChargeUsed = false;
        if (OwnerChar->IsLocallyControlled())
        {
            if (auto* M = OwnerChar->GetGameInstance() ? OwnerChar->GetGameInstance()->GetSubsystem<UColdSteelStatusModel>() : nullptr)
                M->PostNotice(TEXT("突刺击杀重置"), TEXT("突进冷却已刷新，返还 50% 过热条"));
        }
    }

    // 4) Sync presentation: local host impact brace + remote client arrest RPC + multicast 90-deg umbrella flame burst!
    if (!OwnerChar->IsLocallyControlled())
        ClientNotifyChargeArrest(ActiveChargeToken, BlastOrigin, ChargeDir, HeatFrac, bKilledAnyTarget, bHitAnyTarget);
    else if (!IsDedicatedServerComp(this))
    {
        TriggerLocalRamHitSwitch(LocalAnimClock());
        JetPlumeUntil = FMath::Min(JetPlumeUntil, Now + 0.35);
    }

    PublishState(Now, true);
    MulticastPlayUmbrellaBlast(BlastOrigin, ChargeDir, HeatFrac, bHitAnyTarget);
}

void UAKMFireLanceKineticComponent::FinishUnobstructedChargeAuthority()
{
    if (!GetOwner() || !GetOwner()->HasAuthority() || bChargeImpactSettled) return;
    const double Now = ServerClock();
    bFootChargeMoving = false;
    bChargePendingSettlement = false;
    AuthorityDashOpenUntil = 0.;

    // Unobstructed 9.5 m charge retains 50% of snapshotted heat with a fresh cool-down hold window!
    LocalState.HeatPoints = FMath::Clamp(ActiveChargeHeatSnapshot * UnobstructedHeatRetainRatio, 0.f, HeatMax);
    LocalState.CoolAt = Now + HeatCoolDelaySeconds;
    LocalState.ActiveChargeHeat = 0.f;
    LocalState.ChargeUntil = FMath::Min(LocalState.ChargeUntil, Now);
    PublishState(Now, true);
}

// ─────────────────────────────────────────────────────────────────────────────
// Replication & Tick
// ─────────────────────────────────────────────────────────────────────────────
void UAKMFireLanceKineticComponent::PublishState(double Now, bool bForceNet)
{
    if (GetOwner() && GetOwner()->HasAuthority())
    {
        const bool bEdge = bForceNet
            || KineticState.Instance != LocalState.Instance
            || KineticState.Sequence != LocalState.Sequence
            || FMath::Abs(KineticState.HeatPoints - LocalState.HeatPoints) >= 0.5f
            || KineticState.PulseSerial != LocalState.PulseSerial
            || KineticState.DetonateSerial != LocalState.DetonateSerial
            || KineticState.SlotFlashSerial != LocalState.SlotFlashSerial
            || (KineticState.ChargeUntil > Now) != (LocalState.ChargeUntil > Now);
        KineticState = LocalState;
        if (bEdge) GetOwner()->ForceNetUpdate();
    }
    const bool bShouldTick = !ActiveInstance.IsEmpty()
        || bFootChargeMoving
        || bChargePendingSettlement
        || LocalState.ChargeUntil > Now
        || LocalState.CooldownUntil > Now
        || LiveHeatPoints() > 0.01f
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
    const bool bDetonateAdvanced = KineticState.DetonateSerial != 0
        && int32(KineticState.DetonateSerial - PresentedDetonateSerial) > 0;

    // Preserve active client-predicted dash timers against stale pre-charge OnRep packets!
    const bool bHoldPredictedDash = bOwnerView && bLocalPredictedCharge && !bPulseAdvanced && !bDetonateAdvanced
        && (bFootChargeMoving || LocalState.ChargeUntil > Now);
    // Preserve newer client-predicted full-auto heat shots so HUD bar never jitters backward!
    const bool bHoldNewerShotHeat = bOwnerView && !bPulseAdvanced && !bDetonateAdvanced && !bFootChargeMoving
        && !bLocalPredictedArrest
        && LocalState.Instance == KineticState.Instance
        && LocalState.Sequence > KineticState.Sequence;

    const bool bStalePreEquipPacket = bHoldPredictedDash && !ActiveInstance.IsEmpty() && KineticState.Instance != ActiveInstance;
    if (!bStalePreEquipPacket)
    {
        if (LocalState.Instance != KineticState.Instance)
            StopActiveChargeVFX(true);
    }

    const FAKMFireLanceKineticState SavedLocal = LocalState;
    LocalState = KineticState;

    if (bHoldPredictedDash && (LocalState.Instance == ActiveInstance || bStalePreEquipPacket))
    {
        if (bStalePreEquipPacket) LocalState.Instance = SavedLocal.Instance;
        LocalState.ChargeUntil = FMath::Max(LocalState.ChargeUntil, SavedLocal.ChargeUntil);
        LocalState.ActiveChargeHeat = SavedLocal.ActiveChargeHeat;
        LocalState.HeatPoints = SavedLocal.HeatPoints;
        LocalState.CoolAt = SavedLocal.CoolAt;
    }
    else if (bHoldNewerShotHeat)
    {
        LocalState.Sequence = SavedLocal.Sequence;
        LocalState.HeatPoints = SavedLocal.HeatPoints;
        LocalState.CoolAt = SavedLocal.CoolAt;
    }

    if (!bReceivedInitialState)
    {
        bReceivedInitialState = true;
        PresentedPulseSerial = LocalState.PulseSerial;
        PresentedDetonateSerial = LocalState.DetonateSerial;
        if (!IsDedicatedServerComp(this) && LocalState.ChargeUntil > Now && LocalState.PulseSerial != 0)
            StartChargePresentation(FVector(LocalState.LastChargeDir), FMath::Clamp(LocalState.ActiveChargeHeat / HeatMax, 0.f, 1.f));
    }
    else
    {
        if (!IsDedicatedServerComp(this) && bPulseAdvanced)
        {
            PresentedPulseSerial = LocalState.PulseSerial;
            const bool bAlreadyPlayed = bOwnerView && bLocalPredictedCharge;
            bLocalPredictedCharge = false;
            if (!bAlreadyPlayed)
                StartChargePresentation(FVector(LocalState.LastChargeDir), FMath::Clamp(LocalState.ActiveChargeHeat / HeatMax, 0.f, 1.f));
        }
        if (bDetonateAdvanced)
        {
            PresentedDetonateSerial = LocalState.DetonateSerial;
            bLocalPredictedArrest = false;
            bFootChargeMoving = false;
            bChargePendingSettlement = false;
            bChargeImpactSettled = true;
            if (LocalState.CooldownUntil <= Now && LocalState.HeatPoints >= HeatMax * KillHeatRefundRatio - 0.5f)
                bAirChargeUsed = false;
        }
    }

    const bool bNeedTick = !LocalState.Instance.IsEmpty()
        || LocalState.ChargeUntil > Now
        || LiveHeatPoints() > 0.01f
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

    // Advance active foot/air solid-arrest jet charge movement
    if (bFootChargeMoving)
        ExecuteFootChargeStep(DeltaSeconds, Now);

    // Server safety fallback: if a remote client's charge window expired unobstructed (e.g. packet drop), retain 50% heat cleanly!
    if (Char && Char->HasAuthority() && bChargePendingSettlement && !bChargeImpactSettled && Now >= LocalState.ChargeUntil + 0.14)
        FinishUnobstructedChargeAuthority();

    // Reconcile passive heat decay on server cleanly once fully cooled
    if (Char && Char->HasAuthority() && LocalState.HeatPoints > 0.f && Now > LocalState.CoolAt && Now >= LocalState.ChargeUntil)
    {
        const float LivePts = HeatPointsAt(LocalState, Now);
        if (LivePts <= 0.01f)
        {
            LocalState.HeatPoints = 0.f;
            LocalState.CoolAt = 0.;
            PublishState(Now, true);
        }
    }

    TickPresentation(DeltaSeconds, Now);

    // Hibernate Tick cleanly when weapon unequipped and all timers/VFX/FOV finished
    bool bAnyBreakthrough = false;
    for (const auto& S : BreakthroughStates) if (S.Age >= 0.f) { bAnyBreakthrough = true; break; }
    if (ActiveInstance.IsEmpty() && !bFootChargeMoving && !bChargePendingSettlement && !IsLanceThrustPresenting()
        && !IsVyronCameraActive()
        && LocalState.ChargeUntil <= Now && LocalState.CooldownUntil <= Now
        && LiveHeatPoints() <= 0.01f && JetPlumeUntil <= Now && !bAnyBreakthrough
        && FlashLightAge < 0.f && CurrentFovBoost <= 0.01f)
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
    ImpactSound1P            = LoadObject<USoundBase>(nullptr, ImpactSound1PPath);
    ImpactSound3D            = LoadObject<USoundBase>(nullptr, ImpactSound3DPath);
    ImpactAttenuation        = LoadObject<USoundAttenuation>(nullptr, ImpactAttenuationPath);
    ImpactConcurrency        = LoadObject<USoundConcurrency>(nullptr, ImpactConcurrencyPath);
    MeleeHitFeedbackSound    = LoadObject<USoundBase>(nullptr, MeleeHitFeedbackSoundPath);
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
        PL->ComponentTags.AddUnique(TagTransientFX);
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

void UAKMFireLanceKineticComponent::StartChargePresentation(const FVector& Dir, float HeatFrac)
{
    if (IsDedicatedServerComp(this) || !GetWorld()) return;
    LazyLoadAssets();
    const double Now = ServerClock();
    const double LocalNow = LocalAnimClock();
    auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
    const bool bLocalOwner = Char && Char->IsLocallyControlled();

    bLanceThrustHit = false;
    LanceThrustHitLocalTime = -100.;
    LanceThrustHitStartSourceTime = 0.f;
    RamImpactLocalTime = -100.;
    ChargeStartLocalTime = LocalNow;
    ChargeEndLocalTime = -100.;
    bChargeEndedByImpact = false;
    bVyronChargeWasActive = true;
    bHasLastControlYaw = false;
    if (bLocalOwner)
        Char->PrepareWeaponForFireLanceCharge();
    LanceThrustStartLocalTime = LocalNow;
    LanceThrustStartShotsFired = Char ? Char->GetShotsFired() : 0;

    JetPlumeUntil = Now + FootChargeDuration + 0.55;

    const FVector BaseLoc = GetOwner() ? GetOwner()->GetActorLocation() : FVector::ZeroVector;
    const FVector Fwd = Dir.GetSafeNormal2D(SMALL_NUMBER, GetOwner() ? GetOwner()->GetActorForwardVector().GetSafeNormal2D() : FVector::ForwardVector);
    const float H = FMath::Clamp(HeatFrac, 0.f, 1.f);
    const float JetIntensity = FMath::Lerp(0.62f, 1.0f, H);

    // 1) Twin rear-facing fighter-jet Mach-diamond afterburner plumes (3P visibly blazing!)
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
            JetPlumeComps[I]->SetOwnerNoSee(bLocalOwner);
            JetPlumeComps[I]->SetVisibility(true);
            if (IsValid(JetPlumeMIDs[I]))
                JetPlumeMIDs[I]->SetScalarParameterValue(ParamThrottle01, JetIntensity);
        }
    }

    // 2) Twin Afterburner Niagara (dark smoke wake + exhaust sparks)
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
        AfterburnerNiagaraComp->SetOwnerNoSee(bLocalOwner);
        AfterburnerNiagaraComp->SetWorldLocationAndRotation(BaseLoc - Fwd * 26.f + FVector(0.f, 0.f, 18.f), (-Fwd).Rotation());
        AfterburnerNiagaraComp->SetVariableFloat(ParamUserScale, FMath::Lerp(0.82f, 1.08f, H));
        AfterburnerNiagaraComp->SetVariableFloat(ParamUserIntensity, JetIntensity);
        AfterburnerNiagaraComp->SetVariableFloat(ParamUserMounted, 0.0f);
        AfterburnerNiagaraComp->Activate(true);
    }

    // 3) G-key Ignition Wake Niagara (3P/world slipstream flames + sparks + dark charcoal smoke!)
    if (ChargeWakeNiagaraAsset && GetOwner())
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
        ChargeWakeComp->SetVariableFloat(ParamUserScale, FMath::Lerp(0.82f, 1.10f, H));
        ChargeWakeComp->SetVariableFloat(ParamUserIntensity, JetIntensity);
        ChargeWakeComp->SetVariableFloat(ParamUserActive, 1.0f);
        ChargeWakeComp->Activate(true);

        // 4) 1P-Only Screen-Edge Peripheral Jet Sparks & High-Speed Slipstream Streaks (center 70% clear!)
        if (bLocalOwner && Char && Char->FirstPersonCamera)
        {
            if (!IsValid(PeripheralDashNiagaraComp))
            {
                auto* PNC = NewObject<UNiagaraComponent>(GetOwner());
                GetOwner()->AddInstanceComponent(PNC);
                PNC->SetUsingAbsoluteLocation(true);
                PNC->SetUsingAbsoluteRotation(true);
                PNC->SetAutoActivate(false);
                PNC->SetAutoDestroy(false);
                PNC->SetAsset(ChargeWakeNiagaraAsset);
                ConfigureNoCostVFXComp(PNC);
                PNC->SetOnlyOwnerSee(true);
                PNC->RegisterComponent();
                PeripheralDashNiagaraComp = PNC;
            }
            const FVector CamLoc = Char->FirstPersonCamera->GetComponentLocation();
            const FRotator CamRot = Char->FirstPersonCamera->GetComponentRotation();
            const FVector CamFwd = CamRot.Vector();
            const FVector CamUp = FRotationMatrix(CamRot).GetUnitAxis(EAxis::Z);
            PeripheralDashNiagaraComp->SetWorldLocationAndRotation(CamLoc + CamFwd * 88.f - CamUp * 6.f, CamRot);
            PeripheralDashNiagaraComp->SetVariableFloat(ParamUserScale, 1.18f);
            PeripheralDashNiagaraComp->SetVariableFloat(ParamUserIntensity, FMath::Lerp(0.75f, 1.15f, H));
            PeripheralDashNiagaraComp->SetVariableFloat(ParamUserActive, 1.0f);
            PeripheralDashNiagaraComp->Activate(true);
        }
    }

    TriggerTransientFlashLight(BaseLoc + Fwd * 28.f + FVector(0.f, 0.f, 24.f), FMath::Lerp(2.4f, 4.0f, H), 0.24f, 260.f, FLinearColor(1.0f, 0.66f, 0.24f));

    auto PlaySfx = [&](USoundBase* Sfx, float Vol, float Pitch)
    {
        if (!Sfx) return;
        if (bLocalOwner) UGameplayStatics::PlaySound2D(this, Sfx, Vol, Pitch);
        else UGameplayStatics::PlaySoundAtLocation(this, Sfx, BaseLoc, Vol, Pitch, 0.f, GetFireLanceAttenuation(2600.f));
    };
    PlaySfx(ChargeCastSound, FMath::Lerp(0.75f, 0.96f, H), FMath::Lerp(1.08f, 1.24f, H));
    PlaySfx(ChargeWhooshSound, FMath::Lerp(0.56f, 0.74f, H), FMath::Lerp(1.20f, 1.38f, H));
    SetComponentTickEnabled(true);
}

void UAKMFireLanceKineticComponent::StopActiveChargeVFX(bool bCancelThrust)
{
    JetPlumeUntil = 0.;
    CurrentFovBoost = 0.f;
    bVyronChargeWasActive = false;
    VyronFovV = VyronCamZ = VyronCamX = VyronCamPitch = VyronCamRoll = VyronCamYaw = 0.f;
    VyronDynamicRollDeg = VyronFringe = VyronVignette = VyronMotionBlur = 0.f;
    if (bCancelThrust)
        CancelThrustPresentation();
    for (const auto& Comp : JetPlumeComps)
        if (IsValid(Comp.Get())) Comp->SetVisibility(false);
    if (IsValid(ChargeWakeComp))
    {
        ChargeWakeComp->SetVariableFloat(ParamUserActive, 0.f);
        ChargeWakeComp->Deactivate();
    }
    if (IsValid(PeripheralDashNiagaraComp))
    {
        PeripheralDashNiagaraComp->SetVariableFloat(ParamUserActive, 0.f);
        PeripheralDashNiagaraComp->Deactivate();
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

    TriggerTransientFlashLight(ImpactPos + ImpactNormal.GetSafeNormal() * 18.f, 4.4f, 0.24f, 300.f, FLinearColor(1.0f, 0.74f, 0.30f));

    if (bPlayAudio && RamImpactSound)
        UGameplayStatics::PlaySoundAtLocation(this, RamImpactSound, ImpactPos, 0.78f, 1.15f, 0.f, GetFireLanceAttenuation(2200.f));
}

void UAKMFireLanceKineticComponent::PlayMeleeTargetHitFeedbackLocal(const FVector& HitPos, float HeatFrac)
{
    if (IsDedicatedServerComp(this) || !GetWorld()) return;
    LazyLoadAssets();
    if (!MeleeHitFeedbackSound) return;

    const auto* Pawn = Cast<APawn>(GetOwner());
    const bool bLocalOwner = Pawn && Pawn->IsLocallyControlled();
    const float H = FMath::Clamp(HeatFrac, 0.f, 1.f);
    if (bLocalOwner)
    {
        const double WorldNow = GetWorld()->GetTimeSeconds();
        if ((WorldNow - LastLocalMeleeHitSoundTime) < 0.20)
            return;
        LastLocalMeleeHitSoundTime = WorldNow;
        // Reuse QuickCombat / Melee target hit feedback sound (S_MeleeHit_Quick) in crisp 2D!
        UGameplayStatics::PlaySound2D(
            this, MeleeHitFeedbackSound,
            FMath::Lerp(0.88f, 1.02f, H),
            FMath::RandRange(0.92f, 0.98f));
    }
    else
    {
        if (const APlayerController* PC = FindLocalPlayerController(GetWorld()))
        {
            const FVector ListenerPos = PC->GetPawn() ? PC->GetPawn()->GetActorLocation()
                : (PC->PlayerCameraManager ? PC->PlayerCameraManager->GetCameraLocation() : HitPos);
            if (FVector::DistSquared(ListenerPos, HitPos) > FMath::Square(2550.f))
                return;
        }
        UGameplayStatics::PlaySoundAtLocation(
            this, MeleeHitFeedbackSound, HitPos,
            0.85f, FMath::RandRange(0.92f, 0.98f), 0.f,
            GetFireLanceAttenuation(2400.f));
    }
}

void UAKMFireLanceKineticComponent::SpawnUmbrellaBlastLocal(
    const FVector& BlastOrigin, const FVector& BlastDir, float HeatFrac, bool bPlayAudio, bool bHitTarget)
{
    if (IsDedicatedServerComp(this) || !GetWorld() || !GetOwner()) return;
    LazyLoadAssets();

    const float H = FMath::Clamp(HeatFrac, 0.f, 1.f);
    const FVector SafeDir = BlastDir.GetSafeNormal2D(SMALL_NUMBER, FVector::ForwardVector);

    // 1) 3-lobe fanned 90-deg forward umbrella flame canopy (-30 / 0 / +30 deg, scaled 2.3 m -> 3.6 m by heat!)
    bool bNiagaraFired = false;
    if (BreakthroughMeshAsset && BreakthroughMatAsset)
    {
        static constexpr float YawOffsets[3] = {-30.f, 0.f, 30.f};
        static constexpr float RollOffsets[3] = {-110.f, 0.f, 110.f};

        for (int32 Lobe = 0; Lobe < 3; ++Lobe)
        {
            int32 SlotIdx = INDEX_NONE;
            for (int32 I = 0; I < BreakthroughStates.Num(); ++I)
                if (BreakthroughStates[I].Age < 0.f) { SlotIdx = I; break; }

            if (SlotIdx == INDEX_NONE && BreakthroughStates.Num() < UmbrellaLobePoolCapacity)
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
                if (BreakthroughNiagaraAsset && (SlotIdx % 3 == 0))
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
                BreakthroughStates.Add(FUmbrellaLobeSlot{});
            }
            if (SlotIdx == INDEX_NONE)
            {
                SlotIdx = 0;
                for (int32 I = 1; I < BreakthroughStates.Num(); ++I)
                    if (BreakthroughStates[I].Age > BreakthroughStates[SlotIdx].Age) SlotIdx = I;
            }

            const bool bCenter = (Lobe == 1);
            auto& St = BreakthroughStates[SlotIdx];
            St.Age = 0.f;
            St.Duration = FMath::Lerp(0.68f, 0.96f, H);
            St.TargetLengthScale = FMath::Lerp(0.56f, 0.90f, H) * (bCenter ? 1.0f : 0.88f);
            St.TargetWidthScale  = FMath::Lerp(0.76f, 1.24f, H) * (bCenter ? 1.05f : 0.92f);

            const FVector LobeDir = SafeDir.RotateAngleAxis(YawOffsets[Lobe], FVector::UpVector);
            FRotator LobeRot = LobeDir.Rotation();
            LobeRot.Roll = RollOffsets[Lobe];
            if (IsValid(BreakthroughComps[SlotIdx]))
            {
                BreakthroughComps[SlotIdx]->SetWorldLocationAndRotation(BlastOrigin, LobeRot);
                BreakthroughComps[SlotIdx]->SetWorldScale3D(FVector(St.TargetLengthScale * 0.35f, St.TargetWidthScale * 0.45f, St.TargetWidthScale * 0.45f));
                BreakthroughComps[SlotIdx]->SetVisibility(true);
            }
            if (IsValid(BreakthroughMIDs[SlotIdx]))
            {
                BreakthroughMIDs[SlotIdx]->SetScalarParameterValue(ParamProgress01, 0.f);
                BreakthroughMIDs[SlotIdx]->SetScalarParameterValue(ParamIntensity, FMath::Lerp(0.78f, 1.55f, H));
            }
            if (!bNiagaraFired && BreakthroughNiagaraComps.IsValidIndex(SlotIdx) && IsValid(BreakthroughNiagaraComps[SlotIdx]))
            {
                BreakthroughNiagaraComps[SlotIdx]->SetWorldLocationAndRotation(BlastOrigin, SafeDir.Rotation());
                BreakthroughNiagaraComps[SlotIdx]->SetVariableFloat(ParamUserScale, FMath::Lerp(0.66f, 1.04f, H));
                BreakthroughNiagaraComps[SlotIdx]->SetVariableFloat(ParamUserIntensity, FMath::Lerp(0.65f, 1.15f, H));
                BreakthroughNiagaraComps[SlotIdx]->Activate(true);
                bNiagaraFired = true;
            }
        }
    }

    // 2) Fallback: fire exactly one pooled thermobaric Niagara if none of the 3 mesh slots owned one
    if (!bNiagaraFired)
    {
        for (UNiagaraComponent* NC : BreakthroughNiagaraComps)
        {
            if (IsValid(NC))
            {
                NC->SetWorldLocationAndRotation(BlastOrigin, SafeDir.Rotation());
                NC->SetVariableFloat(ParamUserScale, FMath::Lerp(0.66f, 1.04f, H));
                NC->SetVariableFloat(ParamUserIntensity, FMath::Lerp(0.65f, 1.15f, H));
                NC->Activate(true);
                break;
            }
        }
    }

    // 3) Crisp armor/surface contact spark burst right at impact point + warm ember flash light
    SpawnRamImpactLocal(BlastOrigin + SafeDir * 12.f, -SafeDir, false);
    TriggerTransientFlashLight(
        BlastOrigin + SafeDir * 35.f,
        FMath::Lerp(3.6f, 6.0f, H),
        FMath::Lerp(0.24f, 0.34f, H),
        FMath::Lerp(260.f, 360.f, H),
        FMath::Lerp(FLinearColor(1.0f, 0.56f, 0.16f), FLinearColor(1.0f, 0.72f, 0.28f), H));

    if (bPlayAudio)
    {
        const auto* Pawn = Cast<APawn>(GetOwner());
        const bool bLocalOwner = Pawn && Pawn->IsLocallyControlled();
        if (bLocalOwner)
        {
            // Dedicated 1P stereo jet-detonation master (Candidate B, zero 3D concurrency theft!)
            USoundBase* Sfx1P = ImpactSound1P ? ImpactSound1P.Get() : BreakthroughSound.Get();
            if (Sfx1P)
                UGameplayStatics::PlaySound2D(this, Sfx1P, FMath::Lerp(0.86f, 1.04f, H), FMath::RandRange(0.985f, 1.015f));
        }
        else
        {
            // Remote observers & ListenServer watching client: distance early-cull (2800 + 150 cm) + 3D spatial mono master!
            bool bWithinRange = true;
            if (const APlayerController* PC = FindLocalPlayerController(GetWorld()))
            {
                const FVector ListenerPos = PC->GetPawn() ? PC->GetPawn()->GetActorLocation()
                    : (PC->PlayerCameraManager ? PC->PlayerCameraManager->GetCameraLocation() : BlastOrigin);
                bWithinRange = FVector::DistSquared(ListenerPos, BlastOrigin) <= FMath::Square(2950.f);
            }
            if (bWithinRange)
            {
                USoundBase* Sfx3D = ImpactSound3D ? ImpactSound3D.Get() : BreakthroughSound.Get();
                if (Sfx3D)
                    UGameplayStatics::PlaySoundAtLocation(
                        this, Sfx3D, BlastOrigin,
                        FMath::Lerp(0.82f, 1.00f, H), FMath::RandRange(0.98f, 1.02f), 0.f,
                        ImpactAttenuation ? ImpactAttenuation.Get() : GetFireLanceAttenuation(2800.f),
                        ImpactConcurrency.Get());
            }
        }
        // Layer reused melee target-hit feedback sound (S_MeleeHit_Quick) whenever hitting a hostile target!
        if (bHitTarget)
            PlayMeleeTargetHitFeedbackLocal(BlastOrigin, H);
    }
    SetComponentTickEnabled(true);
}

void UAKMFireLanceKineticComponent::TickVyronCameraSignals(float DeltaSeconds, double LocalNow)
{
    const auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
    const bool bLocalOwner = Char && Char->IsLocallyControlled();
    if (!bLocalOwner)
    {
        VyronFovV = VyronCamZ = VyronCamX = VyronCamPitch = VyronCamRoll = VyronCamYaw = 0.f;
        VyronDynamicRollDeg = VyronFringe = VyronVignette = VyronMotionBlur = 0.f;
        return;
    }

    const bool bCharging = bFootChargeMoving || ServerClock() < LocalState.ChargeUntil;
    if (bVyronChargeWasActive && !bCharging && ChargeEndLocalTime < ChargeStartLocalTime)
    {
        ChargeEndLocalTime = LocalNow;
        bChargeEndedByImpact = (RamImpactLocalTime >= ChargeStartLocalTime - 0.05);
    }
    bVyronChargeWasActive = bCharging;

    const float Dt = FMath::Clamp(DeltaSeconds, 0.001f, 0.05f);
    const float HeatFrac = FMath::Clamp(ActiveChargeHeatSnapshot / HeatMax, 0.f, 1.f);
    const float HeatGain = FMath::Lerp(0.84f, 1.12f, HeatFrac);

    // 1) Dynamic Centrifugal Turning Roll (±7.5 deg max, signature Delta Force Vyron propulsion tilt!)
    float TargetDynRoll = 0.f;
    if (bCharging && Char->GetController())
    {
        const float CurYaw = Char->GetController()->GetControlRotation().Yaw;
        if (bHasLastControlYaw)
        {
            const float YawRate = FMath::FindDeltaAngleDegrees(LastControlYawDeg, CurYaw) / Dt;
            TargetDynRoll += FMath::Clamp(YawRate * 0.032f, -6.5f, 6.5f);
        }
        LastControlYawDeg = CurYaw;
        bHasLastControlYaw = true;

        const FVector LastIn = Char->GetLastMovementInputVector();
        if (!LastIn.IsNearlyZero())
        {
            const float StrafeRight = static_cast<float>(FVector::DotProduct(LastIn.GetSafeNormal2D(), Char->GetActorRightVector().GetSafeNormal2D()));
            TargetDynRoll += StrafeRight * 2.8f;
        }
        TargetDynRoll = FMath::Clamp(TargetDynRoll, -7.5f, 7.5f);
    }
    else
    {
        bHasLastControlYaw = false;
    }
    VyronDynamicRollDeg = FMath::FInterpTo(VyronDynamicRollDeg, TargetDynRoll, Dt, bCharging ? 16.f : 10.f);

    // 2) Evaluate 4-stage high-tension Vyron propulsion targets (Vertical FOV degrees -> ~1.6x Horizontal FOV!)
    float TgtFovV = 0.f, TgtZ = 0.f, TgtX = 0.f, TgtPitch = 0.f, TgtRoll = 0.f, TgtYaw = 0.f;
    float TgtFringe = 0.f, TgtVig = 0.f, TgtBlur = 0.f;
    float FovRate = 12.f, PosRate = 14.f, RotRate = 15.f, PpRate = 14.f;

    const float SinceStart = (ChargeStartLocalTime > 0.) ? static_cast<float>(LocalNow - ChargeStartLocalTime) : 99.f;
    const float SinceImpact = (bChargeEndedByImpact && RamImpactLocalTime > 0.) ? static_cast<float>(LocalNow - RamImpactLocalTime) : -1.f;
    const float SinceEnd = (!bCharging && ChargeEndLocalTime > 0.) ? static_cast<float>(LocalNow - ChargeEndLocalTime) : -1.f;

    if (bCharging)
    {
        // Stage 1 (0..0.08s Ignition Burst): FOV slams to +12.8 deg V (~+20 deg H!) then cruises at +9.2 deg V (~+14.5 deg H)
        const float BurstPeak = FMath::SmoothStep(0.f, 0.045f, SinceStart) * (1.f - FMath::SmoothStep(0.055f, 0.145f, SinceStart));
        const float CruiseOn = FMath::SmoothStep(0.f, 0.065f, SinceStart);
        TgtFovV = (9.2f * CruiseOn + 3.6f * BurstPeak) * HeatGain;

        // Low aerodynamic glide posture (-9.5 cm launch crouch -> -7.8 cm cruise) + strong G-force X pullback (-6.0 cm -> -3.8 cm)
        TgtZ = -7.8f * CruiseOn - 1.7f * BurstPeak;
        TgtX = -3.8f * CruiseOn - 2.2f * BurstPeak;

        // Launch kick up (+2.4 deg) diving smoothly into aerodynamic pitch (-1.8 deg) + thruster vibration
        const float LaunchKick = FMath::Sin(FMath::Clamp(SinceStart / 0.085f, 0.f, 1.f) * PI) * (SinceStart < 0.085f ? 1.f : 0.f);
        const float IgnRumble = FMath::Exp(-SinceStart * 16.f) * FMath::Sin(SinceStart * 76.f);
        const float AeroHumP = FMath::Sin(SinceStart * 62.f) * 0.30f * HeatGain;
        const float AeroHumR = FMath::Cos(SinceStart * 79.f) * 0.34f * HeatGain;
        TgtPitch = 2.4f * LaunchKick - 1.8f * FMath::SmoothStep(0.05f, 0.14f, SinceStart) + 0.70f * IgnRumble + AeroHumP;
        TgtRoll  = -2.0f * CruiseOn + VyronDynamicRollDeg + 0.55f * IgnRumble + AeroHumR;
        TgtYaw   = VyronDynamicRollDeg * 0.18f;

        // High-tension cinematic screen-edge PP (strictly peripheral, zero center blur obstruction!)
        TgtFringe = (1.35f * CruiseOn + 1.50f * BurstPeak) * HeatGain;
        TgtVig    = 0.56f * CruiseOn + 0.08f * BurstPeak;
        TgtBlur   = 0.36f * CruiseOn + 0.12f * BurstPeak;

        FovRate = 32.f; PosRate = 26.f; RotRate = 24.f; PpRate = 26.f;
    }
    else if (bChargeEndedByImpact && SinceImpact >= 0.f && SinceImpact < 0.54f)
    {
        // Stage 3: Impact Crunch (0..0.075s) -> 2.8 m Backward Rebound Spring Arc synced cleanly to 1.05x MW19 extraction (0..0.54s)!
        const float T = SinceImpact;
        const float Crunch = FMath::SmoothStep(0.f, 0.020f, T) * (1.f - FMath::SmoothStep(0.055f, 0.18f, T));
        const float ReboundHop = FMath::Sin(FMath::Clamp((T - 0.03f) / 0.27f, 0.f, 1.f) * PI) * (T >= 0.03f && T <= 0.30f ? 1.f : 0.f);
        const float LandDip = FMath::Sin(FMath::Clamp((T - 0.25f) / 0.16f, 0.f, 1.f) * PI) * (T >= 0.25f && T <= 0.41f ? 1.f : 0.f);
        const float DampOsc = FMath::Exp(-T * 6.2f) * FMath::Cos(T * 14.5f);

        // Sudden FOV compression (-3.4 deg V ≈ -5.4 deg H) on solid impact -> elastic spring back to 0
        TgtFovV = -3.4f * HeatGain * Crunch;
        // Forward shock jolt (+5.0 cm) -> backward rebound pull (-4.4 cm) -> settle
        TgtX = (5.2f * Crunch - 4.4f * ReboundHop) * HeatGain;
        // Hop up +4.2 cm during 2.8 m backward slide -> crisp landing dip -1.8 cm -> 0
        TgtZ = (4.2f * ReboundHop - 1.8f * LandDip) * HeatGain;
        // Upward shock kick +5.2 deg -> damped elastic recovery nod -> 0
        TgtPitch = (5.2f * Crunch + 2.6f * DampOsc) * HeatGain;
        TgtRoll  = (-4.8f * Crunch - 2.0f * DampOsc) * HeatGain;
        TgtYaw   = (1.6f * VyronImpactYawSign * Crunch) * HeatGain;

        // Sharp impact chromatic fringe flash (3.8 -> 0) while clearing MotionBlur fast so follow-up shots are razor crisp!
        TgtFringe = 3.8f * HeatGain * FMath::Exp(-T * 12.f);
        TgtVig    = 0.68f * (1.f - FMath::SmoothStep(0.06f, 0.34f, T));
        TgtBlur   = 0.22f * (1.f - FMath::SmoothStep(0.0f, 0.13f, T));

        FovRate = 34.f; PosRate = 24.f; RotRate = 26.f; PpRate = 24.f;
    }
    else if (!bChargeEndedByImpact && SinceEnd >= 0.f && SinceEnd < 0.36f)
    {
        // Stage 4: Smooth unobstructed 9.5 m deceleration brake with subtle aerodynamic nod!
        const float T = SinceEnd;
        const float Brake = FMath::Sin(FMath::Clamp(T / 0.28f, 0.f, 1.f) * PI) * (T < 0.28f ? 1.f : 0.f);
        TgtFovV  = -0.95f * Brake;
        TgtPitch = -1.85f * Brake;
        FovRate = 12.f; PosRate = 12.f; RotRate = 13.f; PpRate = 14.f;
    }
    else
    {
        FovRate = 12.f; PosRate = 12.f; RotRate = 12.f; PpRate = 14.f;
    }

    VyronFovV       = FMath::FInterpTo(VyronFovV,       TgtFovV,   Dt, FovRate);
    VyronCamZ       = FMath::FInterpTo(VyronCamZ,       TgtZ,      Dt, PosRate);
    VyronCamX       = FMath::FInterpTo(VyronCamX,       TgtX,      Dt, PosRate);
    VyronCamPitch   = FMath::FInterpTo(VyronCamPitch,   TgtPitch,  Dt, RotRate);
    VyronCamRoll    = FMath::FInterpTo(VyronCamRoll,    TgtRoll,   Dt, RotRate);
    VyronCamYaw     = FMath::FInterpTo(VyronCamYaw,     TgtYaw,    Dt, RotRate);
    VyronFringe     = FMath::FInterpTo(VyronFringe,     TgtFringe, Dt, PpRate);
    VyronVignette   = FMath::FInterpTo(VyronVignette,   TgtVig,    Dt, PpRate);
    VyronMotionBlur = FMath::FInterpTo(VyronMotionBlur, TgtBlur,   Dt, PpRate);

    if (!bCharging && TgtFovV == 0.f && FMath::Abs(VyronFovV) < 0.03f) VyronFovV = 0.f;
    if (!bCharging && TgtZ == 0.f && FMath::Abs(VyronCamZ) < 0.04f) VyronCamZ = 0.f;
    if (!bCharging && TgtX == 0.f && FMath::Abs(VyronCamX) < 0.04f) VyronCamX = 0.f;
    if (!bCharging && TgtPitch == 0.f && FMath::Abs(VyronCamPitch) < 0.03f) VyronCamPitch = 0.f;
    if (!bCharging && TgtRoll == 0.f && FMath::Abs(VyronCamRoll) < 0.03f) VyronCamRoll = 0.f;
    if (!bCharging && TgtYaw == 0.f && FMath::Abs(VyronCamYaw) < 0.03f) VyronCamYaw = 0.f;
    if (!bCharging && TgtFringe == 0.f && VyronFringe < 0.008f) VyronFringe = 0.f;
    if (!bCharging && TgtVig == 0.f && VyronVignette < 0.004f) VyronVignette = 0.f;
    if (!bCharging && TgtBlur == 0.f && VyronMotionBlur < 0.004f) VyronMotionBlur = 0.f;
    CurrentFovBoost = VyronFovV;
}

void UAKMFireLanceKineticComponent::TickPresentation(float DeltaSeconds, double Now)
{
    if (IsDedicatedServerComp(this)) return;

    // 1) Advance 4-stage Delta Force Vyron camera, dynamic turning roll & screen-edge PP signals
    const bool bCharging = bFootChargeMoving || Now < LocalState.ChargeUntil;
    TickVyronCameraSignals(DeltaSeconds, LocalAnimClock());

    // 2) Keep world-space Charge Wake & 1P Peripheral Edge Sparks tracking the dashing knight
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
    if (IsValid(PeripheralDashNiagaraComp))
    {
        const auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
        if (bCharging && Char && Char->IsLocallyControlled() && Char->FirstPersonCamera)
        {
            const FVector CamLoc = Char->FirstPersonCamera->GetComponentLocation();
            const FRotator CamRot = Char->FirstPersonCamera->GetComponentRotation();
            const FVector CamFwd = CamRot.Vector();
            const FVector CamUp = FRotationMatrix(CamRot).GetUnitAxis(EAxis::Z);
            PeripheralDashNiagaraComp->SetWorldLocationAndRotation(CamLoc + CamFwd * 88.f - CamUp * 6.f, CamRot);
            PeripheralDashNiagaraComp->SetVariableFloat(ParamUserActive, 1.0f);
        }
        else if (PeripheralDashNiagaraComp->IsActive())
        {
            PeripheralDashNiagaraComp->SetVariableFloat(ParamUserActive, 0.0f);
        }
    }

    // 3) Update twin rear-facing Mach-diamond afterburner plumes + Afterburner Niagara exhaust
    if (Now < JetPlumeUntil && GetOwner())
    {
        const FVector BaseLoc = GetOwner()->GetActorLocation();
        const FVector Fwd = (bCharging ? FootChargeDir : GetOwner()->GetActorForwardVector()).GetSafeNormal2D();
        const FVector Right = FVector::CrossProduct(FVector::UpVector, Fwd).GetSafeNormal();
        const FRotator BackRot = (-Fwd).Rotation();
        const float Throttle = FMath::Clamp(static_cast<float>((JetPlumeUntil - Now) / 0.55), 0.f, 1.f);
        for (int32 I = 0; I < JetPlumeComps.Num(); ++I)
        {
            if (!IsValid(JetPlumeComps[I])) continue;
            const float Sign = (I == 0) ? -1.f : 1.f;
            JetPlumeComps[I]->SetWorldLocationAndRotation(BaseLoc - Fwd * 26.f + Right * (Sign * 24.f) + FVector(0.f, 0.f, 18.f), BackRot);
            JetPlumeComps[I]->SetWorldScale3D(FVector(1.0f, 0.88f, 0.88f));
            if (IsValid(JetPlumeMIDs[I]))
                JetPlumeMIDs[I]->SetScalarParameterValue(ParamThrottle01, Throttle);
        }
        if (IsValid(AfterburnerNiagaraComp))
        {
            AfterburnerNiagaraComp->SetWorldLocationAndRotation(BaseLoc - Fwd * 26.f + FVector(0.f, 0.f, 18.f), BackRot);
            AfterburnerNiagaraComp->SetVariableFloat(ParamUserIntensity, Throttle);
            AfterburnerNiagaraComp->SetVariableFloat(ParamUserMounted, 0.0f);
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

    // 4) Advance pooled 90-deg umbrella flame lobes (snappy burst -> smooth 0.96 s ember dissolution!)
    for (int32 I = 0; I < BreakthroughStates.Num(); ++I)
    {
        auto& St = BreakthroughStates[I];
        if (St.Age < 0.f) continue;
        St.Age += DeltaSeconds;
        const float P = FMath::Clamp(St.Age / FMath::Max(0.08f, St.Duration), 0.f, 1.f);
        if (IsValid(BreakthroughComps[I]))
        {
            const float LengthScale = St.TargetLengthScale * FMath::Lerp(0.32f, 1.08f, FMath::SmoothStep(0.f, 0.34f, P));
            const float WidthScale  = St.TargetWidthScale  * FMath::Lerp(0.45f, 1.15f, FMath::SmoothStep(0.f, 0.62f, P));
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
    if (IsValid(PeripheralDashNiagaraComp)) { PeripheralDashNiagaraComp->DeactivateImmediate(); PeripheralDashNiagaraComp->DestroyComponent(); }
    PeripheralDashNiagaraComp = nullptr;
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
