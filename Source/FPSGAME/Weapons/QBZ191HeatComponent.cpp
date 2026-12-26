#include "QBZ191HeatComponent.h"
#include "QBZ191Obsidian.h"
#include "GunsmithSystem.h"
#include "../Combat/CombatFormulaRuntime.h"
#include "../Combat/CombatStatusFormula.h"
#include "../Combat/RangedAttackQuery.h"
#include "../Combat/WeaponDamageTypes.h"
#include "../FPSGAMECharacter.h"
#include "../Characters/FPSPlayerBodyComponent.h"
#include "../Monsters/FPSCombatHealthComponent.h"
#include "../Monsters/MonsterCombatComponent.h"
#include "../Multiplayer/ColdSteelAuthorityContext.h"
#include "../Multiplayer/ColdSteelPlayerState.h"
#include "../Skills/ColdSteelSpellFeedback.h"
#include "../Skills/FireMagicArea.h"
#include "../Skills/HolyLightTargets.h"
#include "../UI/ColdSteelInventoryTypes.h"
#include "../UI/ColdSteelStatusModel.h"
#include "../WorldGeneration/VillageSmartTurret.h"
#include "Camera/CameraComponent.h"
#include "CollisionQueryParams.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/SkinnedMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/GameInstance.h"
#include "Engine/OverlapResult.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/Character.h"
#include "GameFramework/GameStateBase.h"
#include "GameFramework/Pawn.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "Net/UnrealNetwork.h"
#include "NiagaraComponent.h"
#include "NiagaraSystem.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"

namespace
{
    constexpr int32 SlagPoolCapacity = 4;
    const FName ParamHeat01(TEXT("Heat01"));
    const FName ParamOverlimit01(TEXT("Overlimit01"));
    const FName ParamQuench01(TEXT("Quench01"));
    const FName ParamAdsDim(TEXT("AdsDim"));
    const FName ParamProgress01(TEXT("Progress01"));
    const FName ParamIntensity(TEXT("Intensity"));
    const FName ParamDetonate01(TEXT("Detonate01"));
    const FName TagTransientFX(TEXT("WeaponTransientFX"));

    bool IsDedicatedServerComp(const UActorComponent* Comp)
    {
        if (!Comp || Comp->GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer()) return true;
        if (const UWorld* W = Comp->GetWorld())
            if (const UGameInstance* GI = W->GetGameInstance(); GI && GI->IsDedicatedServerInstance()) return true;
        return false;
    }

    USoundAttenuation* GetThermalAttenuation(float FalloffCM)
    {
        static TMap<int32, TWeakObjectPtr<USoundAttenuation>> Cache;
        const int32 Key = FMath::Max(600, FMath::RoundToInt(FalloffCM / 100.f) * 100);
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
        Comp->LDMaxDrawDistance = 4500.f;
        Comp->SetCachedMaxDrawDistance(4500.f);
        Comp->ComponentTags.AddUnique(TagTransientFX);
    }

    void GatherHostileSphereTargets(AActor* Owner, const FVector& Center, float RadiusCM, TArray<AActor*>& OutTargets)
    {
        OutTargets.Reset();
        UWorld* World = Owner ? Owner->GetWorld() : nullptr;
        if (!World || RadiusCM <= 0.f) return;

        TArray<FOverlapResult> Overlaps;
        FCollisionObjectQueryParams ObjParams;
        ObjParams.AddObjectTypesToQuery(ECC_Pawn);
        ObjParams.AddObjectTypesToQuery(ECC_WorldDynamic);
        FCollisionQueryParams QueryParams(SCENE_QUERY_STAT(QBZ191ThermalArea), false, Owner);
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
            // Solid cover check (area sight allows open railings / low cover)
            FHitResult BlockHit;
            const FVector TargetPt = Actor->GetActorLocation() + FVector(0.f, 0.f, 65.f);
            if (FireMagic::TraceSurface(Owner, Center, TargetPt, BlockHit, true) && BlockHit.GetActor() != Actor)
                continue;
            OutTargets.Add(Actor);
        }
    }
}

UQBZ191HeatComponent::UQBZ191HeatComponent()
{
    SetIsReplicatedByDefault(true);
    PrimaryComponentTick.bCanEverTick = true;
    PrimaryComponentTick.bStartWithTickEnabled = false;
    PrimaryComponentTick.TickGroup = TG_PostPhysics;
}

void UQBZ191HeatComponent::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
    Super::GetLifetimeReplicatedProps(OutLifetimeProps);
    DOREPLIFETIME(UQBZ191HeatComponent, Thermal);
}

bool UQBZ191HeatComponent::Selected(const FString& Definition, const TMap<FString, FString>& Parts)
{
    return Definition == QBZ191Obsidian::Weapon && Parts.FindRef(TEXT("body")) == QBZ191Obsidian::Id;
}

double UQBZ191HeatComponent::LastClock() const
{
    const UWorld* W = GetWorld();
    const AGameStateBase* GS = W ? W->GetGameState() : nullptr;
    return GS ? GS->GetServerWorldTimeSeconds() : (W ? W->GetTimeSeconds() : 0.);
}

const UColdSteelStatusModel* UQBZ191HeatComponent::ResolveModel() const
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

bool UQBZ191HeatComponent::HasNoAbilityCooldown() const
{
    const UColdSteelStatusModel* Model = ResolveModel();
    return Model && Model->HasNoAbilityCooldown();
}

float UQBZ191HeatComponent::PointsAt(const FQBZ191ThermalSample& Sample, double Now)
{
    if (Sample.ForcedLockUntil > Now) return 0.f;
    if (Sample.bReloading || Now <= Sample.CoolAt) return Sample.Points;
    return FMath::Max(0.f, Sample.Points - float((Now - Sample.CoolAt) * LossPerSecond));
}

void UQBZ191HeatComponent::Equip(const FString& NewInstance)
{
    if (ActiveInstance == NewInstance) return;
    if (!GetOwner()->HasAuthority())
    {
        const auto* Pawn = Cast<APawn>(GetOwner());
        if (!Pawn || !Pawn->IsLocallyControlled()) return;
    }
    const double Now = LastClock();
    for (auto It = Holstered.CreateIterator(); It; ++It)
    {
        const auto& S = It.Value();
        if (PointsAt(S, Now) <= 0.f && S.QuenchUntil <= Now && S.VentCooldownUntil <= Now && S.ForcedLockUntil <= Now)
            It.RemoveCurrent();
    }
    if (!ActiveInstance.IsEmpty())
    {
        const bool bKeep = PointsAt(Current, Now) > 0.f || Current.QuenchUntil > Now
            || Current.VentCooldownUntil > Now || Current.ForcedLockUntil > Now;
        if (bKeep)
        {
            if (Current.bReloading)
            {
                Current.bReloading = false;
                Current.CoolAt = FMath::Max(Current.CoolAt, Now);
            }
            Holstered.Add(ActiveInstance, Current);
        }
    }
    ActiveInstance = NewInstance;
    Current = FQBZ191ThermalSample();
    if (!ActiveInstance.IsEmpty())
        Holstered.RemoveAndCopyValue(ActiveInstance, Current);
    Current.Instance = NewInstance;
    if (PointsAt(Current, Now) < Full)
        Current.OverlimitShots = 0;
    bLocalPredictedForcedLock = false;
    StopActiveVentVFX();
    ResetVisual();
    Publish(Now, true);
}

void UQBZ191HeatComponent::HandleOwnerDeath()
{
    if (!GetOwner() || !GetOwner()->HasAuthority()) return;
    Current.Points = 0.f;
    Current.OverlimitShots = 0;
    Current.CoolAt = 0.;
    Current.bReloading = false;
    Current.ForcedLockUntil = 0.;
    Current.QuenchUntil = 0.;
    Current.VentActionUntil = 0.;
    bLocalPredictedForcedLock = false;
    Holstered.Reset();
    StopActiveVentVFX();
    ResetVisual();
    Publish(LastClock(), true);
}

bool UQBZ191HeatComponent::IsFiringBlocked(const FString& Instance) const
{
    if (ActiveInstance.IsEmpty() || ActiveInstance != Instance) return false;
    const double Now = LastClock();
    return Now < Current.ForcedLockUntil || Now < Current.VentActionUntil;
}

double UQBZ191HeatComponent::IntervalScale(const FString& Instance) const
{
    if (ActiveInstance.IsEmpty() || ActiveInstance != Instance) return 1.;
    // Approved Plan A: NO RoF penalty at 50..100! During 4s Quench Temper, RoF accelerates 115% -> 130%!
    const double Now = LastClock();
    return (Now < Current.QuenchUntil) ? (ColdRate / QuenchRate) : 1.;
}

uint8 UQBZ191HeatComponent::Commit(const FString& Instance, uint32 Sequence, bool* OutOverlimit)
{
    if (OutOverlimit) *OutOverlimit = false;
    if (ActiveInstance.IsEmpty() || ActiveInstance != Instance || !GetWorld()) return 0;
    const double Now = LastClock();
    if (Now < Current.ForcedLockUntil || Now < Current.VentActionUntil) return 0;

    Current.Sequence = Sequence;
    const float LivePts = PointsAt(Current, Now);
    const bool bQuenched = (Now < Current.QuenchUntil);
    const float Gain = bQuenched ? QuenchPointsPerShot : PointsPerShot;

    uint8 ShotPoints = 0;
    bool bWasOverlimitShot = false;
    bool bTriggerForcedLock = false;
    bool bTriggerTurretAutoVent = false;

    if (LivePts >= Full - KINDA_SMALL_NUMBER)
    {
        // Already at 100 heat -> advance Overlimit counter (1..6 shots with +20% crit!)
        Current.Points = Full;
        Current.OverlimitShots = uint8(FMath::Min<int32>(MaxOverlimitShots, int32(Current.OverlimitShots) + 1));
        ShotPoints = uint8(Full);
        bWasOverlimitShot = true;
        if (int32(Current.OverlimitShots) >= MaxOverlimitShots)
        {
            if (Cast<AVillageSmartTurret>(GetOwner()))
                bTriggerTurretAutoVent = true;
            else
                bTriggerForcedLock = true;
        }
    }
    else
    {
        Current.Points = FMath::Min(Full, LivePts + Gain);
        Current.OverlimitShots = 0;
        ShotPoints = static_cast<uint8>(Current.Points);
    }

    Current.CoolAt = Now + CoolAfter;
    Current.bReloading = false;
    if (OutOverlimit) *OutOverlimit = bWasOverlimitShot;

    if (bTriggerForcedLock)
    {
        // 6th Overlimit shot fires with full bonus, then immediately enters 2.2s forced overheat steam vent!
        const bool bAuth = GetOwner() && GetOwner()->HasAuthority();
        Current.Points = 0.f;
        Current.OverlimitShots = 0;
        Current.CoolAt = 0.;
        Current.ForcedLockUntil = Now + ForcedLockSeconds;
        // VentPulseSerial is strictly server-owned so client prediction never diverges or double-plays on Rep!
        if (bAuth)
        {
            ++Current.VentPulseSerial;
            Current.bLastVentForced = true;
            Current.bLastVentMolten = true;
        }
        else
        {
            bLocalPredictedForcedLock = true;
        }
        FVector MOrig, MDir;
        ResolveMuzzlePose(MOrig, MDir);
        Current.LastVentOrigin = MOrig;
        Current.LastVentDir = MDir;
        Publish(Now, true);
        if (!IsDedicatedServerComp(this))
        {
            if (bAuth) PresentedVentSerial = Current.VentPulseSerial;
            StartVentPresentation(MOrig, MDir, true, true);
        }
        if (auto* Char = Cast<AFPSGAMECharacter>(GetOwner()); Char && Char->IsLocallyControlled())
        {
            if (auto* M = Char->GetGameInstance() ? Char->GetGameInstance()->GetSubsystem<UColdSteelStatusModel>() : nullptr)
                M->PostNotice(TEXT("枪管过热排汽"), TEXT("超限 6 发未泄压，强制冷却 2.2 s"));
        }
        return ShotPoints;
    }

    if (bTriggerTurretAutoVent && GetOwner()->HasAuthority())
    {
        // Smart Turret auto-vents forward thermal vortex cone + enters 4s Quench Temper!
        Publish(Now, false);
        ActivateThermalVentAuthority(true);
        return ShotPoints;
    }

    Publish(Now, bWasOverlimitShot);
    return ShotPoints;
}

bool UQBZ191HeatComponent::Reloading(double Now) const
{
    if (const auto* Character = Cast<AFPSGAMECharacter>(GetOwner()))
    {
        if (Character->GetActiveWeaponInstance() != ActiveInstance) return false;
        if (Character->IsLocallyControlled() || !Character->HasAuthority()) return Character->IsReloading();
        if (const auto* Body = Character->FindComponentByClass<UFPSPlayerBodyComponent>())
        {
            const auto& State = Body->CurrentBodyState();
            const bool bReload = State.Action == EFPSBodyAction::Reload || State.Action == EFPSBodyAction::ReloadEmpty;
            if (!bReload || State.WeaponInstance != ActiveInstance || State.ActionStartedAt > Now) return false;
            const double Limit = FMath::Max(Character->GetReloadSeconds(false), Character->GetReloadSeconds(true)) + .25;
            return Now < State.ActionStartedAt + FMath::Min<double>(State.ActionDuration, Limit);
        }
    }
    if (const auto* Turret = Cast<AVillageSmartTurret>(GetOwner())) return Turret->IsReloading();
    return false;
}

void UQBZ191HeatComponent::Publish(double Now, bool bForceNet)
{
    if (GetOwner() && GetOwner()->HasAuthority())
    {
        const auto Tier = [](float P) { return P >= Full ? 3 : P >= Hot ? 2 : P >= Warm ? 1 : 0; };
        const bool Edge = bForceNet
            || Thermal.Instance != Current.Instance
            || Thermal.bReloading != Current.bReloading
            || Thermal.OverlimitShots != Current.OverlimitShots
            || Thermal.VentPulseSerial != Current.VentPulseSerial
            || Tier(Thermal.Points) != Tier(Current.Points)
            || (Thermal.Points > 0.f) != (Current.Points > 0.f)
            || (Thermal.QuenchUntil > Now) != (Current.QuenchUntil > Now)
            || (Thermal.ForcedLockUntil > Now) != (Current.ForcedLockUntil > Now);
        Thermal = Current;
        if (Edge) GetOwner()->ForceNetUpdate();
    }
    const bool bNeedsTick = bAuditOverride
        || Current.Points > 0.f
        || Current.QuenchUntil > Now
        || Current.ForcedLockUntil > Now
        || Current.VentCooldownUntil > Now
        || VortexAge >= 0.f
        || SteamEmitUntil > Now
        || !SlagStates.IsEmpty();
    SetComponentTickEnabled(bNeedsTick);
    UpdateVisual(PointsAt(Current, Now), 0.f, Now);
}

void UQBZ191HeatComponent::OnRep_Thermal()
{
    const auto* Pawn = Cast<APawn>(GetOwner());
    const bool OwnerView = Pawn && Pawn->IsLocallyControlled();
    const double Now = LastClock();
    if (OwnerView && Thermal.Instance == ActiveInstance
        && Current.Sequence && int32(Thermal.Sequence - Current.Sequence) < 0
        && Thermal.VentPulseSerial == Current.VentPulseSerial)
    {
        return;
    }
    if (Current.Instance != Thermal.Instance)
    {
        StopActiveVentVFX();
        ResetVisual();
    }
    Current = Thermal;

    if (!bReceivedInitialThermal)
    {
        // Late-join / net-relevancy entry: suppress stale historical vent blasts & sounds!
        bReceivedInitialThermal = true;
        PresentedVentSerial = Current.VentPulseSerial;
        const bool bVentLiveNow = (Current.VentActionUntil > Now) || (Current.ForcedLockUntil > Now);
        if (!IsDedicatedServerComp(this) && bVentLiveNow && Current.VentPulseSerial != 0)
            StartVentPresentation(FVector(Current.LastVentOrigin), FVector(Current.LastVentDir), Current.bLastVentForced, Current.bLastVentMolten);
    }
    else if (!IsDedicatedServerComp(this) && Current.VentPulseSerial != 0
        && int32(Current.VentPulseSerial - PresentedVentSerial) > 0)
    {
        PresentedVentSerial = Current.VentPulseSerial;
        // Consume local forced-lock prediction cleanly without double-playing forced vent sound/VFX!
        const bool bAlreadyPlayedForced = OwnerView && Current.bLastVentForced && bLocalPredictedForcedLock;
        bLocalPredictedForcedLock = false;
        if (!bAlreadyPlayedForced)
            StartVentPresentation(FVector(Current.LastVentOrigin), FVector(Current.LastVentDir), Current.bLastVentForced, Current.bLastVentMolten);
    }
    if (Current.ForcedLockUntil <= Now) bLocalPredictedForcedLock = false;

    const float Points = PointsAt(Current, Now);
    const bool bNeedTick = OwnerView
        ? (Points > 0.f || Current.QuenchUntil > Now || Current.ForcedLockUntil > Now || Current.VentCooldownUntil > Now || VortexAge >= 0.f || SteamEmitUntil > Now)
        : (Points >= Warm || Current.QuenchUntil > Now || VortexAge >= 0.f || SteamEmitUntil > Now);
    SetComponentTickEnabled(bNeedTick);
    UpdateVisual(Points, 0.f, Now);
}

// ─────────────────────────────────────────────────────────────────────────────
// Active G-Key Thermal Vortex Vent & Live Queries
// ─────────────────────────────────────────────────────────────────────────────
bool UQBZ191HeatComponent::IsWeaponActiveForG() const
{
    const auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
    if (!Char || !Char->bUseQBZ191 || !Char->HasInventoryWeapon()) return false;
    if (const auto* Health = Char->FindComponentByClass<UFPSCombatHealthComponent>(); Health && Health->IsDead()) return false;
    if (const UColdSteelStatusModel* Model = ResolveModel())
    {
        if (Model->ActiveProductionTool()) return false;
        const FColdSteelItem* Eq = Model->ActiveFirearm();
        const UGunsmithSystem* G = Char->GetGameInstance() ? Char->GetGameInstance()->GetSubsystem<UGunsmithSystem>() : nullptr;
        if (!Eq || !G || !Selected(Eq->Definition, G->Installed(*Eq))) return false;
        return Eq->InstanceId == Char->GetActiveWeaponInstance();
    }
    return !ActiveInstance.IsEmpty() && ActiveInstance == Char->GetActiveWeaponInstance() && QBZ191Obsidian::On(Char->AKMViewmodel);
}

bool UQBZ191HeatComponent::IsEquippedBarVisible() const
{
    return IsWeaponActiveForG();
}

float UQBZ191HeatComponent::LiveHeatPoints() const
{
    if (bAuditOverride) return AuditHeat;
    return PointsAt(Current, LastClock());
}

int32 UQBZ191HeatComponent::LiveOverlimitShots() const
{
    if (bAuditOverride) return AuditOverlimit;
    return LiveHeatPoints() >= Full - KINDA_SMALL_NUMBER ? int32(Current.OverlimitShots) : 0;
}

float UQBZ191HeatComponent::QuenchRemainingSeconds() const
{
    if (bAuditOverride) return AuditQuench > 0.f ? AuditQuench * QuenchDuration : 0.f;
    return FMath::Max(0.f, float(Current.QuenchUntil - LastClock()));
}

float UQBZ191HeatComponent::ForcedLockRemainingSeconds() const
{
    return FMath::Max(0.f, float(Current.ForcedLockUntil - LastClock()));
}

float UQBZ191HeatComponent::CooldownRemainingSeconds() const
{
    if (HasNoAbilityCooldown()) return 0.f;
    return FMath::Max(0.f, float(Current.VentCooldownUntil - LastClock()));
}

float UQBZ191HeatComponent::CooldownFraction() const
{
    const float Rem = CooldownRemainingSeconds();
    return Rem > 0.f ? FMath::Clamp(Rem / VentCooldown, 0.f, 1.f) : 0.f;
}

bool UQBZ191HeatComponent::CanTriggerVent() const
{
    if (!IsWeaponActiveForG()) return false;
    const double Now = LastClock();
    if (Now < Current.ForcedLockUntil || Now < Current.VentActionUntil) return false;
    if (!HasNoAbilityCooldown() && Now < Current.VentCooldownUntil) return false;
    return PointsAt(Current, Now) >= VentMinHeat;
}

void UQBZ191HeatComponent::Trigger()
{
    auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
    if (!Char || !IsWeaponActiveForG()) return;
    if (!CanTriggerVent())
    {
        if (Char->IsLocallyControlled())
        {
            if (auto* M = Char->GetGameInstance() ? Char->GetGameInstance()->GetSubsystem<UColdSteelStatusModel>() : nullptr)
            {
                if (IsForcedLockActive())
                    M->PostNotice(TEXT("强制排汽中"), TEXT("枪管冷却完成后方可继续射击"));
                else if (CooldownRemainingSeconds() > 0.f)
                    M->PostNotice(TEXT("泄压冷却中"), FString::Printf(TEXT("剩余 %.1f s"), CooldownRemainingSeconds()));
                else
                    M->PostNotice(TEXT("热量不足"), FString::Printf(TEXT("需达到 %.0f 点热量（当前 %.0f）"), VentMinHeat, LiveHeatPoints()));
            }
        }
        return;
    }
    if (Char->HasAuthority())
        ActivateThermalVentAuthority(false);
    else
        ServerTriggerThermalVent();
}

void UQBZ191HeatComponent::ServerTriggerThermalVent_Implementation()
{
    if (!ActivateThermalVentAuthority(false))
        ClientThermalVentRejected();
}

void UQBZ191HeatComponent::ClientThermalVentRejected_Implementation()
{
    if (auto* Char = Cast<AFPSGAMECharacter>(GetOwner()); Char && Char->IsLocallyControlled())
    {
        if (auto* M = Char->GetGameInstance() ? Char->GetGameInstance()->GetSubsystem<UColdSteelStatusModel>() : nullptr)
            M->PostNotice(TEXT("无法泄压"), TEXT("热量未达 50 点或冷却中"));
    }
}

void UQBZ191HeatComponent::ReduceCooldown(float Seconds, bool bNotifyFlash)
{
    if (Seconds <= 0.f || !GetOwner() || !GetOwner()->HasAuthority()) return;
    const double Now = LastClock();
    if (Current.VentCooldownUntil <= Now) return;
    Current.VentCooldownUntil = FMath::Max(Now, Current.VentCooldownUntil - double(Seconds));
    if (bNotifyFlash) ++Current.SlotFlashSerial;
    Publish(Now, true);
}

void UQBZ191HeatComponent::ResolveMuzzlePose(FVector& OutOrigin, FVector& OutForward) const
{
    if (const auto* Char = Cast<AFPSGAMECharacter>(GetOwner()))
    {
        if (Char->FirstPersonCamera && Char->IsLocallyControlled())
        {
            const FVector CamLoc = Char->FirstPersonCamera->GetComponentLocation();
            const FVector CamFwd = Char->FirstPersonCamera->GetForwardVector();
            const FVector CamRight = Char->FirstPersonCamera->GetRightVector();
            const FVector CamUp = Char->FirstPersonCamera->GetUpVector();
            OutForward = CamFwd.GetSafeNormal();
            OutOrigin = CamLoc + OutForward * 58.f + CamRight * (1.f - Char->GetWeaponADSFactor()) * 7.f - CamUp * 5.f;
            return;
        }
        OutForward = Char->GetBaseAimRotation().Vector().GetSafeNormal();
        OutOrigin = Char->GetPawnViewLocation() + OutForward * 55.f;
        return;
    }
    if (const auto* Turret = Cast<AVillageSmartTurret>(GetOwner()))
    {
        OutForward = Turret->GetActorForwardVector().GetSafeNormal();
        OutOrigin = Turret->GetActorLocation() + FVector(0.f, 0.f, 110.f) + OutForward * 65.f;
        return;
    }
    OutOrigin = GetOwner() ? GetOwner()->GetActorLocation() : FVector::ZeroVector;
    OutForward = GetOwner() ? GetOwner()->GetActorForwardVector() : FVector::ForwardVector;
}

bool UQBZ191HeatComponent::ActivateThermalVentAuthority(bool bForcedAutoTurret)
{
    AActor* Owner = GetOwner();
    if (!Owner || !Owner->HasAuthority() || ActiveInstance.IsEmpty()) return false;
    const double Now = LastClock();
    const float VentedPoints = PointsAt(Current, Now);
    if (!bForcedAutoTurret)
    {
        if (!IsWeaponActiveForG()) return false;
        if (Now < Current.ForcedLockUntil || Now < Current.VentActionUntil) return false;
        if (!HasNoAbilityCooldown() && Now < Current.VentCooldownUntil) return false;
        if (VentedPoints < VentMinHeat) return false;
    }

    const bool bWasMolten = (VentedPoints >= Hot - KINDA_SMALL_NUMBER) || bForcedAutoTurret;
    const float EffectiveVented = bForcedAutoTurret ? Full : VentedPoints;

    // 1) Reset heat -> enter 4s Quench Temper + 6s cooldown + 0.55s brief firing lock (movement unaffected!)
    Current.Points = 0.f;
    Current.OverlimitShots = 0;
    Current.CoolAt = 0.;
    Current.bReloading = false;
    Current.ForcedLockUntil = 0.;
    Current.QuenchUntil = Now + QuenchDuration;
    Current.VentActionUntil = Now + (bForcedAutoTurret ? 0.35 : VentActionLockSeconds);
    Current.VentCooldownUntil = (bForcedAutoTurret || HasNoAbilityCooldown()) ? 0. : (Now + VentCooldown);
    ++Current.VentPulseSerial;
    Current.bLastVentForced = false;
    Current.bLastVentMolten = bWasMolten;

    FVector Origin, Forward;
    ResolveMuzzlePose(Origin, Forward);
    Current.LastVentOrigin = Origin;
    Current.LastVentDir = Forward;

    // 2) Instant Reserve-to-Magazine Refill (40% warm / 75% molten)
    // Remote guest on Listen/Dedicated Server uses PS->ShadowModel; Standalone & Listen Host use local GI StatusModel!
    if (auto* Char = Cast<AFPSGAMECharacter>(Owner))
    {
        const float RefillRatio = bWasMolten ? VentMoltenRefillRatio : VentWarmRefillRatio;
        if (!Char->IsLocallyControlled())
        {
            if (auto* PS = Char->GetPlayerState<AColdSteelPlayerState>())
                PS->RefillThermalVentFromReserve(Char, ActiveInstance, RefillRatio);
        }
        else if (auto* Model = Char->GetGameInstance() ? Char->GetGameInstance()->GetSubsystem<UColdSteelStatusModel>() : nullptr)
        {
            const int32 Cap = Char->GetMagazineCapacity();
            const int32 Wanted = FMath::Max(1, FMath::RoundToInt(float(Cap) * RefillRatio));
            Model->ConsumeAmmo(Wanted, false, true, 0);
        }
    }

    // 3) Forward 5.5 m x 55 deg Thermal Vortex Cone AoE + 180 Poise + Knockback + Fire Vuln + 150% Burn Detonation!
    ExecuteThermalVortexConeAuthority(Origin, Forward, EffectiveVented, bWasMolten);

    Publish(Now, true);

    if (!IsDedicatedServerComp(this))
    {
        PresentedVentSerial = Current.VentPulseSerial;
        StartVentPresentation(Origin, Forward, false, bWasMolten);
    }
    return true;
}

void UQBZ191HeatComponent::ExecuteThermalVortexConeAuthority(const FVector& Origin, const FVector& Forward, float VentedPoints, bool bWasMolten)
{
    AActor* Owner = GetOwner();
    if (!Owner || !Owner->HasAuthority()) return;
    APawn* OwnerPawn = Cast<APawn>(Owner);

    // Derive authoritative magic/physical scaling from status model (cleanly works for Players & Turrets)
    float MagicAtk = 45.f, PhysAtk = 45.f, CritChance = 10.f, CritBonus = 0.5f, MagicBonus = 0.f;
    if (const UColdSteelStatusModel* Model = ResolveModel())
    {
        MagicAtk = FMath::Max(10.f, Model->Derived(TEXT("magicAttack")));
        PhysAtk = FMath::Max(10.f, Model->Derived(TEXT("physicalAttack")));
        CritChance = FMath::Clamp(Model->Derived(TEXT("critRate")), 0.f, 100.f);
        CritBonus = FMath::Max(0.f, Model->Derived(TEXT("critDamage")) / 100.f);
        MagicBonus = FMath::Max(0.f, Model->Derived(TEXT("magicDamageBonus")) / 100.f);
    }
    const float HeatScale = 0.65f + 0.55f * FMath::Clamp(VentedPoints / Full, 0.5f, 1.f);
    const float ConeBaseDamage = (55.f + MagicAtk * 0.85f + PhysAtk * 0.35f) * HeatScale * (bWasMolten ? 1.15f : 1.0f);
    const float CosHalf = FMath::Cos(FMath::DegreesToRadians(VentConeHalfAngleDeg));

    TArray<AActor*> Candidates;
    GatherHostileSphereTargets(Owner, Origin, VentConeRangeCM, Candidates);

    for (AActor* Victim : Candidates)
    {
        if (!IsValid(Victim)) continue;
        const FVector TargetPos = Victim->GetActorLocation() + FVector(0.f, 0.f, 65.f);
        const FVector ToTarget = TargetPos - Origin;
        const float Dist = ToTarget.Size();
        if (Dist > VentConeRangeCM) continue;
        // Generous 115 cm point-blank grace right in front of muzzle; beyond that enforce 55 deg cone
        const FVector Dir = ToTarget.GetSafeNormal();
        const float Dot = FVector::DotProduct(Forward, Dir);
        if (Dist > 115.f && Dot < CosHalf) continue;
        if (Dist <= 115.f && Dot < 0.15f) continue;

        auto* Combat = Victim->FindComponentByClass<UMonsterCombatComponent>();
        if (!Combat || Combat->IsDead()) continue;

        // Apply 4s +20% Fire Vulnerability BEFORE detonation so burn burst benefits cleanly!
        float RemainingBurnDmg = 0.f;
        int32 DetonatedStacks = 0;
        if (auto* Status = UCombatStatusFormula::GetOrAdd(Victim))
        {
            Status->AddFireVulnerability(VentFireVulnBonus, VentFireVulnSeconds);
            DetonatedStacks = Status->DetonateAllBurns(RemainingBurnDmg);
        }

        const float DetonateBonus = DetonatedStacks > 0 ? (RemainingBurnDmg * VentBurnDetonateScale) : 0.f;
        const float TotalBlast = ConeBaseDamage + DetonateBonus;

        bool bCrit = false;
        const CombatFormulaRuntime::MagicHit MagicCtx{CritChance, CritBonus, 0.15f, MagicBonus, &bCrit, false};
        TGuardValue<const CombatFormulaRuntime::MagicHit*> MagicScope(CombatFormulaRuntime::ActiveMagicHit, &MagicCtx);

        auto Deal = [&]()
        {
            return UGameplayStatics::ApplyDamage(
                Victim, TotalBlast, OwnerPawn ? OwnerPawn->GetController() : nullptr, Owner, UBurnStatusMagicDamage::StaticClass());
        };
        const float Applied = Combat->ApplyHitWithToughnessScale(1.f, Deal, -1.f, VentToughnessDamage);
        if (Applied > 0.f)
        {
            if (OwnerPawn)
                ColdSteelSpellFeedback::NotifyHit(OwnerPawn, Victim, Applied, *Combat, bCrit, true, EStaffSpellElement::Fire);
            if (DetonatedStacks > 0)
                MulticastPlaySlagBurst(TargetPos, true);
            if (!Combat->IsDead())
            {
                if (auto* VictimChar = Cast<ACharacter>(Victim); VictimChar && !Victim->ActorHasTag(TEXT("KnockdownImmune")))
                {
                    FVector Push = ToTarget.GetSafeNormal2D();
                    if (Push.IsNearlyZero()) Push = Forward.GetSafeNormal2D();
                    VictimChar->LaunchCharacter(Push * VentKnockbackSpeed + FVector(0.f, 0.f, 175.f), false, false);
                }
            }
        }
    }
}

// ─────────────────────────────────────────────────────────────────────────────
// Authoritative On-Hit Thermal Effects (50+ Scorch/Burn, 90+ 1.8m Slag Splash)
// ─────────────────────────────────────────────────────────────────────────────
void UQBZ191HeatComponent::OnAuthoritativeWeaponHit(AActor* Victim, const FHitResult& Hit, float ShotBaseDamage, uint8 HeatPoints, bool bOverlimit)
{
    AActor* Owner = GetOwner();
    if (!Owner || !Owner->HasAuthority() || HeatPoints < uint8(Warm) || !IsValid(Victim)) return;
    if (HolyLightTargets::IsFriendly(Victim) || RangedAttackQuery::IsFriendlyUnit(Owner, Victim)) return;

    float MagicAtk = 35.f, CritChance = 10.f, CritBonus = 0.5f, MagicBonus = 0.f;
    if (const UColdSteelStatusModel* Model = ResolveModel())
    {
        MagicAtk = FMath::Max(15.f, Model->Derived(TEXT("magicAttack")));
        CritChance = FMath::Clamp(Model->Derived(TEXT("critRate")), 0.f, 100.f);
        CritBonus = FMath::Max(0.f, Model->Derived(TEXT("critDamage")) / 100.f);
        MagicBonus = FMath::Max(0.f, Model->Derived(TEXT("magicDamageBonus")) / 100.f);
    }

    const bool bMolten = (HeatPoints >= uint8(Hot));
    const int32 BurnStacks = bMolten ? 2 : 1;
    if (auto* Status = UCombatStatusFormula::GetOrAdd(Victim))
    {
        // Stage 1+ (50..100): Burn DoT + -3%/stack physical def shred (capped at 10 stacks = -30%, 5s)
        Status->AddBurn(Owner, MagicAtk, BurnStacks, ScorchShredSeconds, 0.45f, 0.5f);
        Status->AddScorchArmorShred(1, ScorchShredSeconds);
    }

    // Stage 2 (90..100): 1.8 m Molten Slag Splash (35% of shot damage as fire magic AoE!)
    if (bMolten && ShotBaseDamage > 0.f)
    {
        const FVector ImpactPt = Hit.ImpactPoint.IsNearlyZero() ? Victim->GetActorLocation() + FVector(0.f, 0.f, 65.f) : FVector(Hit.ImpactPoint);
        const float SlagDamage = FMath::Max(4.f, ShotBaseDamage * SlagSplashDamageScale * (bOverlimit ? 1.15f : 1.0f));
        APawn* OwnerPawn = Cast<APawn>(Owner);

        TArray<AActor*> SplashTargets;
        GatherHostileSphereTargets(Owner, ImpactPt, SlagSplashRadiusCM, SplashTargets);
        for (AActor* T : SplashTargets)
        {
            if (!IsValid(T)) continue;
            auto* Combat = T->FindComponentByClass<UMonsterCombatComponent>();
            if (!Combat || Combat->IsDead()) continue;
            bool bCrit = false;
            const CombatFormulaRuntime::MagicHit MagicCtx{CritChance * 0.5f, CritBonus, 0.f, MagicBonus, &bCrit, false};
            TGuardValue<const CombatFormulaRuntime::MagicHit*> MagicScope(CombatFormulaRuntime::ActiveMagicHit, &MagicCtx);
            auto Deal = [&]()
            {
                return UGameplayStatics::ApplyDamage(
                    T, SlagDamage, OwnerPawn ? OwnerPawn->GetController() : nullptr, Owner, UBurnStatusMagicDamage::StaticClass());
            };
            const float Applied = Combat->ApplyHitWithReactionScale(0.f, [&]()
            {
                return Combat->ApplyHitWithToughnessScale(0.f, Deal, 0.f);
            });
            if (Applied > 0.f && OwnerPawn)
                ColdSteelSpellFeedback::NotifyHit(OwnerPawn, T, Applied, *Combat, bCrit, true, EStaffSpellElement::Fire);
            if (T != Victim && !Combat->IsDead())
            {
                if (auto* St = UCombatStatusFormula::GetOrAdd(T))
                    St->AddBurn(Owner, MagicAtk, 1, ScorchShredSeconds, 0.45f, 0.5f);
            }
        }
        MulticastPlaySlagBurst(ImpactPt, false);
    }
}

void UQBZ191HeatComponent::MulticastPlaySlagBurst_Implementation(FVector_NetQuantize10 ImpactPoint, bool bDetonation)
{
    if (IsDedicatedServerComp(this)) return;
    SpawnSlagBurstLocal(FVector(ImpactPoint), bDetonation);
}

// ─────────────────────────────────────────────────────────────────────────────
// Tick & Visual Presentation (100% Skipped on Dedicated Server!)
// ─────────────────────────────────────────────────────────────────────────────
void UQBZ191HeatComponent::ResetVisual()
{
    if (Target > 0.f || Shown > 0.f || ShownQuench > 0.f || ShownOverlimit > 0.f || !Bindings.IsEmpty())
        ClearArt();
    Target = Shown = ShownOverlimit = ShownQuench = 0.f;
    ShownAdsDim = -1.f;
    bRefreshArt = false;
}

void UQBZ191HeatComponent::LazyLoadVFX()
{
    if (bAssetsLoaded || IsDedicatedServerComp(this)) return;
    bAssetsLoaded = true;
    VortexMeshAsset = LoadObject<UStaticMesh>(nullptr, VortexMeshPath);
    VortexMatAsset  = LoadObject<UMaterialInterface>(nullptr, VortexMatPath);
    SlagMeshAsset   = LoadObject<UStaticMesh>(nullptr, SlagMeshPath);
    SlagMatAsset    = LoadObject<UMaterialInterface>(nullptr, SlagMatPath);
    SteamAsset      = LoadObject<UNiagaraSystem>(nullptr, SteamPath);
    VentCastSound   = LoadObject<USoundBase>(nullptr, VentCastSoundPath);
    VentPopSound    = LoadObject<USoundBase>(nullptr, VentPopSoundPath);
    ForcedVentSound = LoadObject<USoundBase>(nullptr, ForcedVentSoundPath);
    SlagSound       = LoadObject<USoundBase>(nullptr, SlagSoundPath);
    DetonateSound   = LoadObject<USoundBase>(nullptr, DetonateSoundPath);
}

void UQBZ191HeatComponent::UpdateVisual(float Points, float DeltaSeconds, double Now)
{
    if (IsDedicatedServerComp(this)) return;

    const float EffPoints = bAuditOverride ? AuditHeat : Points;
    const int32 EffOverlimit = bAuditOverride ? AuditOverlimit : (EffPoints >= Full - KINDA_SMALL_NUMBER ? int32(Current.OverlimitShots) : 0);
    const float QuenchTarget = bAuditOverride
        ? FMath::Clamp(AuditQuench, 0.f, 1.f)
        : (Current.QuenchUntil > Now ? FMath::Clamp(float((Current.QuenchUntil - Now) / QuenchDuration), 0.f, 1.f) : 0.f);

    if (EffPoints < Warm && QuenchTarget <= 0.005f)
    {
        ResetVisual();
        return;
    }

    const bool bFirst = (Target <= 0.f && ShownQuench <= 0.f && Bindings.IsEmpty());
    // Smooth two-tier ramp: 50..89 -> [0.18..0.72] crimson; 90..100 -> [0.80..1.00] white-gold molten!
    if (EffPoints >= Hot)
        Target = 0.80f + 0.20f * FMath::Clamp((EffPoints - Hot) / (Full - Hot), 0.f, 1.f);
    else if (EffPoints >= Warm)
        Target = 0.18f + 0.54f * FMath::Clamp((EffPoints - Warm) / (Hot - Warm), 0.f, 1.f);
    else
        Target = 0.f;

    const float OverlimitTarget = EffOverlimit > 0 ? FMath::Clamp(float(EffOverlimit) / float(MaxOverlimitShots), 0.25f, 1.f) : 0.f;
    float AdsDim = 0.f;
    if (const auto* Pawn = Cast<AFPSGAMECharacter>(GetOwner()); Pawn && Pawn->IsLocallyControlled())
        AdsDim = FMath::Clamp(Pawn->GetWeaponADSFactor(), 0.f, 1.f);

    if (bFirst || bRefreshArt) BindArt();

    float NextHeat = Target;
    float NextQuench = QuenchTarget;
    if (!bFirst && DeltaSeconds > 0.f && !bAuditOverride)
    {
        NextHeat = (EffPoints >= Hot) ? Target : FMath::FInterpConstantTo(Shown, Target, DeltaSeconds, 3.8f);
        NextQuench = FMath::FInterpConstantTo(ShownQuench, QuenchTarget, DeltaSeconds, 3.2f);
    }

    if (bFirst || !FMath::IsNearlyEqual(Shown, NextHeat, 0.002f)
        || !FMath::IsNearlyEqual(ShownOverlimit, OverlimitTarget, 0.002f)
        || !FMath::IsNearlyEqual(ShownQuench, NextQuench, 0.002f)
        || !FMath::IsNearlyEqual(ShownAdsDim, AdsDim, 0.01f))
    {
        ApplyParams(NextHeat, OverlimitTarget, NextQuench, AdsDim);
    }
}

void UQBZ191HeatComponent::StartVentPresentation(const FVector& Origin, const FVector& Forward, bool bForced, bool bMolten)
{
    if (IsDedicatedServerComp(this) || !GetWorld()) return;
    LazyLoadVFX();
    const double Now = LastClock();

    // 1) Pressurized lateral white steam jets from carbon-fiber shroud slots (0.65 s active / 2.0 s forced!)
    SteamEmitUntil = Now + (bForced ? 2.0 : 0.68);
    SetComponentTickEnabled(true);

    // 2) Active G-vent spawns 3D forward thermal vortex cone + shockwave rings!
    if (!bForced && VortexMeshAsset && VortexMatAsset)
    {
        if (!IsValid(VortexMeshComp))
        {
            VortexMeshComp = NewObject<UStaticMeshComponent>(GetOwner());
            GetOwner()->AddInstanceComponent(VortexMeshComp);
            VortexMeshComp->SetStaticMesh(VortexMeshAsset);
            ConfigureNoCostVFXComp(VortexMeshComp);
            VortexMeshComp->RegisterComponent();
        }
        if (!IsValid(VortexMID))
            VortexMID = UMaterialInstanceDynamic::Create(VortexMatAsset, this);
        if (VortexMID)
        {
            VortexMeshComp->SetMaterial(0, VortexMID);
            VortexMID->SetScalarParameterValue(ParamProgress01, 0.0f);
            VortexMID->SetScalarParameterValue(ParamIntensity, bMolten ? 1.35f : 1.0f);
        }
        const auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
        bVortexFirstPerson = Char && Char->IsLocallyControlled();
        VortexMeshComp->SetWorldLocationAndRotation(Origin, Forward.GetSafeNormal().Rotation());
        VortexMeshComp->SetWorldScale3D(FVector(bMolten ? 1.08f : 0.92f));
        VortexMeshComp->SetVisibility(true);
        VortexAge = 0.f;
        VortexDuration = VentActionLockSeconds;
    }

    // 3) Crisp layered audio feedback (2D for local owner, spatialized 3D for 3P observers)
    const auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
    const bool bLocal = Char && Char->IsLocallyControlled();
    auto PlaySfx = [&](USoundBase* Sfx, float Vol, float Pitch)
    {
        if (!Sfx) return;
        if (bLocal) UGameplayStatics::PlaySound2D(this, Sfx, Vol, Pitch);
        else UGameplayStatics::PlaySoundAtLocation(this, Sfx, Origin, Vol, Pitch, 0.f, GetThermalAttenuation(2400.f));
    };
    if (bForced)
    {
        PlaySfx(ForcedVentSound, 0.85f, 1.12f);
    }
    else
    {
        PlaySfx(VentCastSound, bMolten ? 0.92f : 0.78f, bMolten ? 1.08f : 1.18f);
        PlaySfx(VentPopSound, 0.62f, 1.38f);
    }
}

void UQBZ191HeatComponent::SpawnSlagBurstLocal(const FVector& Point, bool bDetonation)
{
    if (IsDedicatedServerComp(this) || !GetWorld()) return;
    LazyLoadVFX();
    if (!SlagMeshAsset || !SlagMatAsset) return;

    int32 SlotIdx = INDEX_NONE;
    for (int32 I = 0; I < SlagStates.Num(); ++I)
    {
        if (SlagStates[I].Age < 0.f) { SlotIdx = I; break; }
    }
    if (SlotIdx == INDEX_NONE && SlagStates.Num() < SlagPoolCapacity)
    {
        SlotIdx = SlagStates.Num();
        auto* Comp = NewObject<UStaticMeshComponent>(GetOwner());
        GetOwner()->AddInstanceComponent(Comp);
        Comp->SetStaticMesh(SlagMeshAsset);
        ConfigureNoCostVFXComp(Comp);
        Comp->RegisterComponent();
        auto* MID = UMaterialInstanceDynamic::Create(SlagMatAsset, this);
        Comp->SetMaterial(0, MID);
        SlagComps.Add(Comp);
        SlagMIDs.Add(MID);
        SlagStates.Add(FSlagSlotState{});
    }
    if (SlotIdx == INDEX_NONE)
    {
        // Recycle oldest slot cleanly
        SlotIdx = 0;
        for (int32 I = 1; I < SlagStates.Num(); ++I)
            if (SlagStates[I].Age > SlagStates[SlotIdx].Age) SlotIdx = I;
    }

    auto& St = SlagStates[SlotIdx];
    St.Age = 0.f;
    St.Duration = bDetonation ? 0.42f : 0.28f;
    St.TargetScale = bDetonation ? 2.25f : (SlagSplashRadiusCM / 100.f);
    St.bDetonation = bDetonation;

    if (IsValid(SlagComps[SlotIdx]))
    {
        SlagComps[SlotIdx]->SetWorldLocationAndRotation(Point, FRotator(0.f, FMath::FRandRange(0.f, 360.f), 0.f));
        SlagComps[SlotIdx]->SetWorldScale3D(FVector(0.25f));
        SlagComps[SlotIdx]->SetVisibility(true);
    }
    if (IsValid(SlagMIDs[SlotIdx]))
    {
        SlagMIDs[SlotIdx]->SetScalarParameterValue(ParamProgress01, 0.f);
        SlagMIDs[SlotIdx]->SetScalarParameterValue(ParamDetonate01, bDetonation ? 1.f : 0.f);
    }

    USoundBase* Sfx = bDetonation ? DetonateSound.Get() : SlagSound.Get();
    if (Sfx)
    {
        UGameplayStatics::PlaySoundAtLocation(
            this, Sfx, Point, bDetonation ? 0.78f : 0.36f, bDetonation ? 1.18f : FMath::FRandRange(1.45f, 1.65f),
            0.f, GetThermalAttenuation(bDetonation ? 2400.f : 1400.f));
    }
    SetComponentTickEnabled(true);
}

void UQBZ191HeatComponent::StopSteamJets()
{
    if (!bSteamEmitting) return;
    for (const auto& Jet : SteamJets)
        if (IsValid(Jet.Get())) Jet->SetVariableFloat(TEXT("User.SpawnRate"), 0.f);
    bSteamEmitting = false;
}

void UQBZ191HeatComponent::StopActiveVentVFX()
{
    VortexAge = -1.f;
    SteamEmitUntil = 0.;
    if (IsValid(VortexMeshComp)) VortexMeshComp->SetVisibility(false);
    StopSteamJets();
}

void UQBZ191HeatComponent::UpdateSteamJets(double Now, float Intensity, float AimDim)
{
    if (IsDedicatedServerComp(this)) return;
    const bool bWant = bAuditSteam || (Now < SteamEmitUntil);
    if (!bWant)
    {
        StopSteamJets();
        return;
    }
    LazyLoadVFX();
    if (!SteamAsset) return;

    // Locate live weapon mesh host (1P viewmodel or 3P/Turret mesh)
    USkinnedMeshComponent* Host = nullptr;
    bool bFirst = false;
    if (auto* Pawn = Cast<AFPSGAMECharacter>(GetOwner()))
    {
        const auto* Body = Pawn->FindComponentByClass<UFPSPlayerBodyComponent>();
        bFirst = Pawn->IsLocallyControlled() && (!Body || !Body->IsThirdPersonViewEnabled());
        if (bFirst && IsValid(Pawn->AKMViewmodel) && QBZ191Obsidian::On(Pawn->AKMViewmodel))
            Host = Pawn->AKMViewmodel;
        else if (Body)
        {
            TArray<FFPSWeatherWeaponMesh> Parts;
            Body->GetWeatherWeaponMeshes(Parts, true);
            for (const auto& Part : Parts)
                if (auto* Sk = Cast<USkinnedMeshComponent>(Part.Mesh); IsValid(Sk) && QBZ191Obsidian::On(Sk)) { Host = Sk; break; }
        }
    }
    if (!IsValid(Host))
    {
        StopSteamJets();
        return;
    }

    const FTransform Root = Host->GetSocketTransform(TEXT("WPN_root"));
    const FVector Carry = GetOwner()->GetVelocity().GetClampedToMaxSize(420.) * 0.22;
    if (SteamJets.Num() < 2) SteamJets.SetNum(2);
    for (int32 I = 0; I < 2; ++I)
    {
        auto* Jet = SteamJets[I].Get();
        if (!IsValid(Jet))
        {
            Jet = NewObject<UNiagaraComponent>(GetOwner());
            GetOwner()->AddInstanceComponent(Jet);
            Jet->SetAutoActivate(false);
            Jet->SetAutoDestroy(false);
            Jet->SetAsset(SteamAsset);
            Jet->SetTickBehavior(ENiagaraTickBehavior::ForceTickLast);
            ConfigureNoCostVFXComp(Jet);
            Jet->SetVariableFloat(TEXT("User.SmokeTailBlend"), 0.10f);
            Jet->SetVariableFloat(TEXT("User.HHSteamSecondsLeft"), 1.25f);
            Jet->SetCullDistance(2200.f);
            Jet->SetOnlyOwnerSee(bFirst);
            Jet->SetFirstPersonPrimitiveType(Host->FirstPersonPrimitiveType);
            Jet->RegisterComponent();
            SteamJets[I] = Jet;
        }
        // Carbon-fiber handguard left/right cutouts: WPN_root +Y points toward muzzle
        const double Side = I ? 1. : -1.;
        const FVector Anchor(Side * 0.024, 0.305, 0.056);
        const FVector Dir = Root.TransformVectorNoScale(FVector(0.88 * Side, -0.25, 0.38)).GetSafeNormal();
        Jet->SetWorldLocationAndRotation(Root.TransformPosition(Anchor), Dir.Rotation());
        Jet->SetVariableFloat(TEXT("User.SmokeScale"), (bFirst ? 0.24f : 0.34f) * (1.f - 0.28f * AimDim));
        Jet->SetVariableFloat(TEXT("User.SmokeForwardSpeed"), 165.f * Intensity);
        Jet->SetVariableFloat(TEXT("User.SmokeSpreadScale"), 1.35f);
        Jet->SetVariableFloat(TEXT("User.SightProtection"), 0.45f + 0.50f * AimDim);
        Jet->SetVariableVec3(TEXT("User.SmokeDrift"), Carry + Dir * 38.);
        Jet->SetVariableLinearColor(TEXT("User.Smoke Color"), FLinearColor(0.95f, 0.98f, 1.f, (0.56f * Intensity) * (1.f - 0.58f * AimDim)));
        Jet->SetVariableFloat(TEXT("User.SpawnRate"), (bFirst ? 68.f : 48.f) * Intensity);
        bSteamEmitting = true;
        if (!Jet->IsActive()) Jet->Activate(false);
    }
}

void UQBZ191HeatComponent::TickVentPresentation(float DeltaSeconds, double Now)
{
    if (IsDedicatedServerComp(this)) return;

    float AdsDim = 0.f;
    if (const auto* Pawn = Cast<AFPSGAMECharacter>(GetOwner()); Pawn && Pawn->IsLocallyControlled())
        AdsDim = FMath::Clamp(Pawn->GetWeaponADSFactor(), 0.f, 1.f);

    if (VortexAge >= 0.f && IsValid(VortexMeshComp))
    {
        if (!bAuditOverride) VortexAge += DeltaSeconds;
        const float P = FMath::Clamp(VortexAge / FMath::Max(0.1f, VortexDuration), 0.f, 1.f);
        if (bVortexFirstPerson && !bAuditOverride)
        {
            FVector MOrig, MDir;
            ResolveMuzzlePose(MOrig, MDir);
            VortexMeshComp->SetWorldLocationAndRotation(MOrig, MDir.Rotation());
        }
        if (IsValid(VortexMID))
        {
            VortexMID->SetScalarParameterValue(ParamProgress01, P);
            VortexMID->SetScalarParameterValue(ParamAdsDim, AdsDim);
        }
        const float Growth = FMath::Lerp(0.35f, 1.12f, FMath::SmoothStep(0.f, 0.65f, P));
        VortexMeshComp->SetWorldScale3D(FVector(Growth, Growth * 0.92f, Growth * 0.92f));
        if (!bAuditOverride && VortexAge >= VortexDuration)
        {
            VortexAge = -1.f;
            VortexMeshComp->SetVisibility(false);
        }
    }

    for (int32 I = 0; I < SlagStates.Num(); ++I)
    {
        auto& St = SlagStates[I];
        if (St.Age < 0.f) continue;
        St.Age += DeltaSeconds;
        const float P = FMath::Clamp(St.Age / FMath::Max(0.08f, St.Duration), 0.f, 1.f);
        if (IsValid(SlagComps[I]))
        {
            const float Sc = FMath::Lerp(0.22f, St.TargetScale, FMath::Pow(P, 0.55f));
            SlagComps[I]->SetWorldScale3D(FVector(Sc));
            if (St.Age >= St.Duration)
            {
                St.Age = -1.f;
                SlagComps[I]->SetVisibility(false);
            }
        }
        if (IsValid(SlagMIDs[I]))
            SlagMIDs[I]->SetScalarParameterValue(ParamProgress01, P);
    }

    UpdateSteamJets(Now, bAuditSteam ? 1.0f : FMath::Clamp(float((SteamEmitUntil - Now) / 0.65), 0.25f, 1.0f), AdsDim);
}

void UQBZ191HeatComponent::TickComponent(float DeltaSeconds, ELevelTick Type, FActorComponentTickFunction* Tick)
{
    Super::TickComponent(DeltaSeconds, Type, Tick);
    const double Now = LastClock();
    const float Points = PointsAt(Current, Now);
    const bool bObserver = ActiveInstance.IsEmpty();

    if (!bAuditOverride)
    {
        if (Points < Full - KINDA_SMALL_NUMBER && Current.OverlimitShots > 0)
            Current.OverlimitShots = 0;

        bool bAnySlagActive = false;
        for (const auto& St : SlagStates) if (St.Age >= 0.f) { bAnySlagActive = true; break; }

        const bool bTimersDone = Current.QuenchUntil <= Now && Current.ForcedLockUntil <= Now
            && Current.VentCooldownUntil <= Now && VortexAge < 0.f && SteamEmitUntil <= Now && !bAnySlagActive;

        if ((Points <= 0.f || (bObserver && Points < Warm)) && bTimersDone)
        {
            if (Points <= 0.f)
            {
                Current.Points = 0.f;
                Current.OverlimitShots = 0;
                Current.bReloading = false;
                Current.CoolAt = 0.;
            }
            if (bObserver)
            {
                ResetVisual();
                StopSteamJets();
                SetComponentTickEnabled(false);
            }
            else
            {
                Publish(Now, false);
                StopSteamJets();
                SetComponentTickEnabled(false);
            }
            return;
        }

        if (!bObserver && Points > 0.f)
        {
            const bool bReload = Reloading(Now);
            if (bReload != Current.bReloading)
            {
                Current.Points = Points;
                Current.CoolAt = FMath::Max(Current.CoolAt, Now);
                Current.bReloading = bReload;
                Publish(Now, false);
            }
        }
    }

    UpdateVisual(Points, DeltaSeconds, Now);
    TickVentPresentation(DeltaSeconds, Now);
}

void UQBZ191HeatComponent::ForceAuditVisualState(float HeatPts, int32 OverlimitCount, float QuenchAlpha, bool bPlayVortex, bool bPlaySteam)
{
    bAuditOverride = true;
    AuditHeat = FMath::Clamp(HeatPts, 0.f, Full);
    AuditOverlimit = FMath::Clamp(OverlimitCount, 0, MaxOverlimitShots);
    AuditQuench = FMath::Clamp(QuenchAlpha, 0.f, 1.f);
    bAuditSteam = bPlaySteam;
    bRefreshArt = true;
    const double Now = LastClock();
    UpdateVisual(AuditHeat, 0.f, Now);
    if (bPlayVortex)
    {
        FVector MOrig, MDir;
        ResolveMuzzlePose(MOrig, MDir);
        StartVentPresentation(MOrig, MDir, false, true);
        VortexAge = 0.16f; // Freeze mid-blast for crisp D3D12 hero capture!
        TickVentPresentation(0.f, Now);
    }
    else
    {
        VortexAge = -1.f;
        if (IsValid(VortexMeshComp)) VortexMeshComp->SetVisibility(false);
    }
    UpdateSteamJets(Now, 1.0f, 0.f);
    SetComponentTickEnabled(true);
}

void UQBZ191HeatComponent::RefreshArt()
{
    if (Target > 0.f || ShownQuench > 0.f || bAuditOverride) bRefreshArt = true;
}

void UQBZ191HeatComponent::ApplyParams(float HeatLevel, float OverlimitLevel, float QuenchLevel, float AdsDim)
{
    Shown = HeatLevel;
    ShownOverlimit = OverlimitLevel;
    ShownQuench = QuenchLevel;
    ShownAdsDim = AdsDim;
    auto SetAll = [&](UMaterialInstanceDynamic* MID)
    {
        if (!MID) return;
        MID->SetScalarParameterValue(ParamHeat01, HeatLevel);
        MID->SetScalarParameterValue(ParamOverlimit01, OverlimitLevel);
        MID->SetScalarParameterValue(ParamQuench01, QuenchLevel);
        MID->SetScalarParameterValue(ParamAdsDim, AdsDim);
    };
    SetAll(Spiral);
    SetAll(Crown);
}

void UQBZ191HeatComponent::ClearArt()
{
    for (int32 I = 0; I < Bindings.Num(); ++I)
    {
        const auto& B = Bindings[I];
        auto* Mesh = B.Mesh.Get();
        if (!Mesh) continue;
        const auto& Slots = Mesh->GetComponentMaterialSlotsOverlayMaterial();
        if (Slots.IsValidIndex(B.Index) && Slots[B.Index].Get() == (B.bCap ? Crown.Get() : Spiral.Get()))
            Mesh->SetOverlayMaterial(Previous[I].Get(), true, B.Index);
    }
    Bindings.Reset();
    Previous.Reset();
    ApplyParams(0.f, 0.f, 0.f, 0.f);
}

void UQBZ191HeatComponent::BindArt()
{
    bRefreshArt = false;
    ClearArt();
    if (!Spiral)
        if (auto* Material = LoadObject<UMaterialInterface>(nullptr, SpiralPath)) Spiral = UMaterialInstanceDynamic::Create(Material, this);
    if (!Crown)
        if (auto* Material = LoadObject<UMaterialInterface>(nullptr, CrownPath)) Crown = UMaterialInstanceDynamic::Create(Material, this);
    auto Bind = [this](UMeshComponent* Mesh, int32 Index, bool Cap)
    {
        auto* Heat = Cap ? Crown.Get() : Spiral.Get();
        if (!Heat || Index < 0 || Index >= Mesh->GetNumMaterials()) return;
        const auto& Existing = Mesh->GetComponentMaterialSlotsOverlayMaterial();
        Previous.Add(Existing.IsValidIndex(Index) ? Existing[Index].Get() : nullptr);
        Bindings.Add({Mesh, Index, Cap});
        Mesh->SetOverlayMaterial(Heat, true, Index);
    };
    auto BindHost = [&](USkinnedMeshComponent* Host)
    {
        if (!IsValid(Host) || !QBZ191Obsidian::On(Host)) return;
        Bind(Host, Host->GetMaterialIndex(TEXT("M_Obsidian_B")), false);
        Bind(Host, Host->GetMaterialIndex(TEXT("M_QBZ191_Flash_Hider")), true);
        for (const auto& Child : Host->GetAttachChildren())
            if (auto* Part = Cast<UStaticMeshComponent>(Child.Get()); Part && Part->ComponentHasTag(EndTag))
                for (int32 I = 0; I < Part->GetNumMaterials(); ++I) Bind(Part, I, true);
    };
    if (auto* Pawn = Cast<AFPSGAMECharacter>(GetOwner()))
    {
        if (Pawn->IsLocallyControlled() && (bAuditOverride || Pawn->GetActiveWeaponInstance() == Current.Instance))
            BindHost(Pawn->AKMViewmodel);
        if (auto* Body = Pawn->FindComponentByClass<UFPSPlayerBodyComponent>())
        {
            TArray<FFPSWeatherWeaponMesh> Parts;
            Body->GetWeatherWeaponMeshes(Parts, true);
            for (const auto& Part : Parts)
                if (bAuditOverride || Part.Instance == Current.Instance) BindHost(Cast<USkinnedMeshComponent>(Part.Mesh));
        }
    }
    else if (const auto* Turret = Cast<AVillageSmartTurret>(GetOwner());
             Turret && (bAuditOverride || Turret->GetMountedWeapon().InstanceId == Current.Instance))
    {
        TInlineComponentArray<USkinnedMeshComponent*> Pieces(GetOwner());
        for (auto* Host : Pieces) BindHost(Host);
    }
    ApplyParams(Shown, ShownOverlimit, ShownQuench, FMath::Max(0.f, ShownAdsDim));
}

void UQBZ191HeatComponent::EndPlay(const EEndPlayReason::Type Reason)
{
    ClearArt();
    if (IsValid(VortexMeshComp)) { VortexMeshComp->DestroyComponent(); VortexMeshComp = nullptr; }
    for (const auto& Jet : SteamJets) if (IsValid(Jet.Get())) Jet->DestroyComponent();
    SteamJets.Reset();
    for (const auto& Comp : SlagComps) if (IsValid(Comp.Get())) Comp->DestroyComponent();
    SlagComps.Reset();
    SlagMIDs.Reset();
    SlagStates.Reset();
    Super::EndPlay(Reason);
}

void UQBZ191HeatComponent::ApplyPhysical(FWeaponDamageParts& Damage, uint8 Points)
{
    if (Points < uint8(Warm)) return;
    const double Scale = Points >= uint8(Hot) ? HotDamageScale : WarmDamageScale;
    Damage.BasePhysical *= Scale;
    Damage.AddedPhysical *= Scale;
}
