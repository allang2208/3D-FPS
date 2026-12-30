#include "QBZ191HeatComponent.h"
#include "QBZ191Obsidian.h"
#include "GunsmithSystem.h"
#include "../FPSGAMECharacter.h"
#include "../Characters/FPSPlayerBodyComponent.h"
#include "../Monsters/FPSCombatHealthComponent.h"
#include "../Multiplayer/ColdSteelAuthorityContext.h"
#include "../UI/ColdSteelInventoryTypes.h"
#include "../UI/ColdSteelStatusModel.h"
#include "../UI/StatusEffectsComponent.h"
#include "../WorldGeneration/VillageSmartTurret.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/PointLightComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/SkinnedMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/GameInstance.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/GameStateBase.h"
#include "GameFramework/Pawn.h"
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

namespace
{
    const FName ParamHeat01(TEXT("Heat01"));
    const FName ParamOverload01(TEXT("Overload01"));
    const FName ParamShotPulse01(TEXT("ShotPulse01"));
    const FName ParamBurst01(TEXT("Burst01"));
    const FName ParamAdsDim(TEXT("AdsDim"));
    const FName TagTransientFX(TEXT("WeaponTransientFX"));

    // Mid-barrel origin in WPN_root meter space (+Y muzzle forward, +Z up, +X right)
    const FVector MidBarrelRootMeters(0.000688, 0.340, 0.060775);

    bool IsDedicatedServerComp(const UActorComponent* Comp)
    {
        if (!Comp || Comp->GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer() || !FApp::CanEverRender())
            return true;
        if (const UWorld* W = Comp->GetWorld())
            if (const UGameInstance* GI = W->GetGameInstance(); GI && GI->IsDedicatedServerInstance())
                return true;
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

    USoundAttenuation* GetOverloadAttenuation(float FalloffCM)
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

float UQBZ191HeatComponent::RecoilMultiplierFor(const AFPSGAMECharacter* Character)
{
    if (!Character || !Character->bUseQBZ191) return 1.f;
    const auto* Heat = Character->FindComponentByClass<UQBZ191HeatComponent>();
    if (!Heat || Heat->ActiveInstance.IsEmpty() || Heat->ActiveInstance != Character->GetActiveWeaponInstance())
        return 1.f;
    return Heat->IsOverloadActive() ? OverloadRecoilMultiplier : 1.f;
}

float UQBZ191HeatComponent::StabilityMultiplierFor(const AFPSGAMECharacter* Character)
{
    if (!Character || !Character->bUseQBZ191) return 1.f;
    const auto* Heat = Character->FindComponentByClass<UQBZ191HeatComponent>();
    if (!Heat || Heat->ActiveInstance.IsEmpty() || Heat->ActiveInstance != Character->GetActiveWeaponInstance())
        return 1.f;
    return Heat->IsOverloadActive() ? OverloadStabilityMultiplier : 1.f;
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

float UQBZ191HeatComponent::PointsAt(const FQBZ191ThermalSample& Sample, double Now)
{
    if (Sample.Points <= 0.f) return 0.f;
    if (Now <= Sample.CoolAt) return FMath::Clamp(Sample.Points, 0.f, Full);
    return FMath::Clamp(Sample.Points - static_cast<float>((Now - Sample.CoolAt) * LossPerSecond), 0.f, Full);
}

bool UQBZ191HeatComponent::IsOverloadedAt(const FQBZ191ThermalSample& Sample, double Now)
{
    const float Live = PointsAt(Sample, Now);
    if (Live >= Full - KINDA_SMALL_NUMBER) return true;
    return Sample.bOverloadActive && Live >= OverloadExitThreshold - KINDA_SMALL_NUMBER;
}

// ─────────────────────────────────────────────────────────────────────────────
// Equipment Lifecycle (Switch / Reload NEVER Clear Heat; Natural Cooling Runs!)
// ─────────────────────────────────────────────────────────────────────────────
void UQBZ191HeatComponent::Equip(const FString& NewInstance)
{
    if (ActiveInstance == NewInstance) return;
    if (!GetOwner() || !GetOwner()->HasAuthority())
    {
        const auto* Pawn = Cast<APawn>(GetOwner());
        if (!Pawn || !Pawn->IsLocallyControlled()) return;
    }

    const double Now = LastClock();
    // Prune fully cooled holstered entries
    for (auto It = Holstered.CreateIterator(); It; ++It)
    {
        if (PointsAt(It.Value(), Now) <= 0.f)
            It.RemoveCurrent();
    }
    // Save current weapon's live heat & overload state seamlessly on weapon switch
    if (!ActiveInstance.IsEmpty())
    {
        const float LivePts = PointsAt(Current, Now);
        if (LivePts > 0.f)
        {
            FQBZ191ThermalSample Saved = Current;
            Saved.bOverloadActive = IsOverloadedAt(Current, Now);
            Holstered.Add(ActiveInstance, Saved);
        }
    }

    ActiveInstance = NewInstance;
    Current = FQBZ191ThermalSample();
    if (!ActiveInstance.IsEmpty())
    {
        if (Holstered.RemoveAndCopyValue(ActiveInstance, Current))
        {
            Current.bOverloadActive = IsOverloadedAt(Current, Now);
            if (PointsAt(Current, Now) <= 0.f)
            {
                Current.Points = 0.f;
                Current.CoolAt = 0.;
                Current.bOverloadActive = false;
            }
        }
    }
    Current.Instance = NewInstance;
    bLocalPredictedOverloadPulse = false;
    OverloadBurstAge = -1.f;
    ShotPulse = 0.f;
    StopAllVFX();
    ResetVisual();
    Publish(Now, true);
}

void UQBZ191HeatComponent::HandleOwnerDeath()
{
    if (!GetOwner() || !GetOwner()->HasAuthority()) return;
    Current.Points = 0.f;
    Current.CoolAt = 0.;
    Current.bOverloadActive = false;
    bLocalPredictedOverloadPulse = false;
    OverloadBurstAge = -1.f;
    ShotPulse = 0.f;
    Holstered.Reset();
    StopAllVFX();
    ResetVisual();
    Publish(LastClock(), true);
}

// ─────────────────────────────────────────────────────────────────────────────
// Fire Rate Ramp (+0% -> +50% Linear) & Per-Shot Heat Commit
// ─────────────────────────────────────────────────────────────────────────────
double UQBZ191HeatComponent::IntervalScale(const FString& Instance) const
{
    if (ActiveInstance.IsEmpty() || ActiveInstance != Instance) return 1.;
    const float LivePts = LiveHeatPoints();
    const double HeatFrac = FMath::Clamp(static_cast<double>(LivePts) / static_cast<double>(Full), 0., 1.);
    return 1.0 / (1.0 + MaxFireRateBonus * HeatFrac);
}

double UQBZ191HeatComponent::FastestIntervalScale(const FString& Instance) const
{
    if (ActiveInstance.IsEmpty() || ActiveInstance != Instance) return 1.;
    return FastestIntervalScaleValue;
}

uint8 UQBZ191HeatComponent::Commit(const FString& Instance, uint32 Sequence, bool* OutOverload)
{
    if (OutOverload) *OutOverload = false;
    if (ActiveInstance.IsEmpty() || ActiveInstance != Instance || !GetWorld()) return 0;

    const double Now = LastClock();
    const float LivePts = PointsAt(Current, Now);
    const bool bWasOverloaded = IsOverloadedAt(Current, Now);

    Current.Sequence = Sequence;
    float NextPts = FMath::Min(Full, LivePts + PointsPerShot);
    if (Full - NextPts <= 0.05f) NextPts = Full;
    Current.Points = NextPts;
    Current.CoolAt = Now + CoolAfter;

    const bool bNowOverloaded = (NextPts >= Full - KINDA_SMALL_NUMBER) || (bWasOverloaded && NextPts >= OverloadExitThreshold - KINDA_SMALL_NUMBER);
    const bool bEnteredOverloadNow = !bWasOverloaded && bNowOverloaded;
    Current.bOverloadActive = bNowOverloaded;

    if (OutOverload) *OutOverload = bNowOverloaded;

    const bool bAuth = GetOwner() && GetOwner()->HasAuthority();
    if (bEnteredOverloadNow)
    {
        if (bAuth)
            Current.OverloadPulseSerial = ++NextOverloadPulseSerial;
        else
            bLocalPredictedOverloadPulse = true;
    }

    if (!IsDedicatedServerComp(this))
    {
        LastShotClientTime = GetWorld()->GetTimeSeconds();
        ShotPulse = 1.0f;
        LastVisualShotSeq = Sequence;
        if (bEnteredOverloadNow)
        {
            if (bAuth) PresentedOverloadSerial = Current.OverloadPulseSerial;
            TriggerOverloadIgnitionPresentation(Now);
        }
    }

    Publish(Now, bEnteredOverloadNow || (bWasOverloaded != bNowOverloaded));
    return static_cast<uint8>(FMath::RoundToInt(Current.Points));
}

// ─────────────────────────────────────────────────────────────────────────────
// Live Queries for HUD Bar & Status Effect Card
// ─────────────────────────────────────────────────────────────────────────────
bool UQBZ191HeatComponent::IsEquippedBarVisible() const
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

float UQBZ191HeatComponent::LiveHeatPoints() const
{
    if (bAuditOverride) return AuditHeat;
    return PointsAt(Current, LastClock());
}

float UQBZ191HeatComponent::LiveFireRateBonusPercent() const
{
    return FMath::Clamp(LiveHeatPoints() / Full, 0.f, 1.f) * static_cast<float>(MaxFireRateBonus * 100.0);
}

bool UQBZ191HeatComponent::IsOverloadActive() const
{
    if (bAuditOverride) return bAuditOverload;
    return IsOverloadedAt(Current, LastClock());
}

float UQBZ191HeatComponent::OverloadHoldRemainingSeconds() const
{
    if (!IsOverloadActive()) return 0.f;
    if (bAuditOverride) return OverloadHoldMaxSeconds();
    const double Now = LastClock();
    const float Live = PointsAt(Current, Now);
    const double DelayLeft = FMath::Max(0.0, Current.CoolAt - Now);
    const double CoolToExit = FMath::Max(0.0, static_cast<double>(Live - OverloadExitThreshold) / LossPerSecond);
    return static_cast<float>(DelayLeft + CoolToExit);
}

float UQBZ191HeatComponent::OverloadHoldMaxSeconds() const
{
    return static_cast<float>(CoolAfter + static_cast<double>(Full - OverloadExitThreshold) / LossPerSecond);
}

// ─────────────────────────────────────────────────────────────────────────────
// Replication & Tick
// ─────────────────────────────────────────────────────────────────────────────
void UQBZ191HeatComponent::Publish(double Now, bool bForceNet)
{
    if (GetOwner() && GetOwner()->HasAuthority())
    {
        const float PrevPts = PointsAt(Thermal, Now);
        const float NextPts = PointsAt(Current, Now);
        const bool bEdge = bForceNet
            || Thermal.Instance != Current.Instance
            || Thermal.bOverloadActive != Current.bOverloadActive
            || Thermal.OverloadPulseSerial != Current.OverloadPulseSerial
            || (PrevPts > 0.f) != (NextPts > 0.f)
            || FMath::Abs(PrevPts - NextPts) >= 4.9f;
        Thermal = Current;
        if (bEdge) GetOwner()->ForceNetUpdate();
    }

    const float LivePts = PointsAt(Current, Now);
    const bool bOverloaded = IsOverloadedAt(Current, Now);
    const bool bNeedsTick = bAuditOverride
        || LivePts > 0.f
        || bOverloaded
        || OverloadBurstAge >= 0.f
        || ShotPulse > 0.01f
        || Shown > 0.005f;
    SetComponentTickEnabled(bNeedsTick);
    NotifyOverloadStatusIfChanged(bOverloaded);
    UpdateVisual(LivePts, bOverloaded, 0.f, Now);
}

void UQBZ191HeatComponent::OnRep_Thermal()
{
    const auto* Pawn = Cast<APawn>(GetOwner());
    const bool bOwnerView = Pawn && Pawn->IsLocallyControlled();
    const double Now = LastClock();

    // Preserve newer client-predicted heat shots so RoF ramp & HUD bar never jitter backward!
    if (bOwnerView && Thermal.Instance == ActiveInstance
        && Current.Sequence != 0 && int32(Thermal.Sequence - Current.Sequence) < 0
        && Thermal.OverloadPulseSerial == Current.OverloadPulseSerial)
    {
        return;
    }

    if (Current.Instance != Thermal.Instance)
    {
        OverloadBurstAge = -1.f;
        ShotPulse = 0.f;
        StopAllVFX();
        ResetVisual();
    }
    const uint32 PrevSeq = Current.Sequence;
    Current = Thermal;

    if (!bReceivedInitialThermal)
    {
        // Late-join / net-relevancy entry: sync live glow cleanly, never replay stale historical ignition bursts!
        bReceivedInitialThermal = true;
        PresentedOverloadSerial = Current.OverloadPulseSerial;
        LastVisualShotSeq = Current.Sequence;
    }
    else if (!IsDedicatedServerComp(this))
    {
        if (Current.Sequence != PrevSeq && Current.Sequence != LastVisualShotSeq)
        {
            LastVisualShotSeq = Current.Sequence;
            if (GetWorld()) LastShotClientTime = GetWorld()->GetTimeSeconds();
            ShotPulse = 1.0f;
        }
        if (Current.OverloadPulseSerial != 0 && int32(Current.OverloadPulseSerial - PresentedOverloadSerial) > 0)
        {
            PresentedOverloadSerial = Current.OverloadPulseSerial;
            const bool bAlreadyPlayed = bOwnerView && bLocalPredictedOverloadPulse;
            bLocalPredictedOverloadPulse = false;
            if (!bAlreadyPlayed)
                TriggerOverloadIgnitionPresentation(Now);
        }
    }

    const float LivePts = PointsAt(Current, Now);
    const bool bOverloaded = IsOverloadedAt(Current, Now);
    if (!bOverloaded) bLocalPredictedOverloadPulse = false;

    const bool bNeedTick = bOwnerView
        ? (LivePts > 0.f || bOverloaded || OverloadBurstAge >= 0.f || ShotPulse > 0.01f || Shown > 0.005f)
        : (LivePts >= Warm || bOverloaded || OverloadBurstAge >= 0.f || Shown > 0.005f);
    SetComponentTickEnabled(bNeedTick);
    NotifyOverloadStatusIfChanged(bOverloaded);
    UpdateVisual(LivePts, bOverloaded, 0.f, Now);
}

void UQBZ191HeatComponent::TickComponent(float DeltaSeconds, ELevelTick TickType, FActorComponentTickFunction* TickFunction)
{
    Super::TickComponent(DeltaSeconds, TickType, TickFunction);
    const double Now = LastClock();
    const float LivePts = bAuditOverride ? AuditHeat : PointsAt(Current, Now);
    const bool bOverloaded = bAuditOverride ? bAuditOverload : IsOverloadedAt(Current, Now);
    const bool bObserver = ActiveInstance.IsEmpty();

    if (!bAuditOverride)
    {
        // Reconcile Overload hysteresis exit cleanly on server & local owner when heat cools below 85
        if (Current.bOverloadActive && !bOverloaded)
        {
            Current.bOverloadActive = false;
            bLocalPredictedOverloadPulse = false;
            if (!bObserver) Publish(Now, true);
        }

        if (ShotPulse > 0.f)
            ShotPulse = FMath::Max(0.f, ShotPulse * FMath::Exp(-13.5f * DeltaSeconds) - 0.01f * DeltaSeconds);
        if (OverloadBurstAge >= 0.f)
        {
            OverloadBurstAge += DeltaSeconds;
            if (OverloadBurstAge >= OverloadBurstDuration)
                OverloadBurstAge = -1.f;
        }

        const bool bAllIdle = LivePts <= 0.f && !bOverloaded && OverloadBurstAge < 0.f && ShotPulse <= 0.005f && Shown <= 0.005f;
        if (bAllIdle || (bObserver && LivePts < Warm && !bOverloaded && OverloadBurstAge < 0.f && Shown <= 0.005f))
        {
            if (LivePts <= 0.f)
            {
                Current.Points = 0.f;
                Current.CoolAt = 0.;
                Current.bOverloadActive = false;
            }
            if (!bObserver) Publish(Now, false);
            StopAllVFX();
            ResetVisual();
            SetComponentTickEnabled(false);
            return;
        }
    }

    UpdateVisual(LivePts, bOverloaded, DeltaSeconds, Now);
}

// ─────────────────────────────────────────────────────────────────────────────
// Presentation & V3 Plan A VFX (100% Skipped on Dedicated Server!)
// ─────────────────────────────────────────────────────────────────────────────
USkinnedMeshComponent* UQBZ191HeatComponent::ResolveLiveWeaponHost(bool& OutFirstPerson) const
{
    OutFirstPerson = false;
    if (auto* Pawn = Cast<AFPSGAMECharacter>(GetOwner()))
    {
        const auto* Body = Pawn->FindComponentByClass<UFPSPlayerBodyComponent>();
        const bool bFirst = Pawn->IsLocallyControlled() && (!Body || !Body->IsThirdPersonViewEnabled());
        if (bFirst && IsValid(Pawn->AKMViewmodel) && QBZ191Obsidian::On(Pawn->AKMViewmodel)
            && (bAuditOverride || Pawn->GetActiveWeaponInstance() == Current.Instance))
        {
            OutFirstPerson = true;
            return Pawn->AKMViewmodel;
        }
        if (Body)
        {
            TArray<FFPSWeatherWeaponMesh> Parts;
            Body->GetWeatherWeaponMeshes(Parts, true);
            for (const auto& Part : Parts)
            {
                if (bAuditOverride || Part.Instance == Current.Instance)
                    if (auto* Sk = Cast<USkinnedMeshComponent>(Part.Mesh); IsValid(Sk) && QBZ191Obsidian::On(Sk))
                        return Sk;
            }
        }
    }
    else if (const auto* Turret = Cast<AVillageSmartTurret>(GetOwner());
             Turret && (bAuditOverride || Turret->GetMountedWeapon().InstanceId == Current.Instance))
    {
        TInlineComponentArray<USkinnedMeshComponent*> Pieces(GetOwner());
        for (auto* Host : Pieces)
            if (IsValid(Host) && QBZ191Obsidian::On(Host))
                return Host;
    }
    return nullptr;
}

void UQBZ191HeatComponent::LazyLoadVFX()
{
    if (bAssetsLoaded || IsDedicatedServerComp(this)) return;
    bAssetsLoaded = true;
    HeatSheathMeshAsset     = LoadObject<UStaticMesh>(nullptr, HeatSheathMeshPath);
    HeatSheathMatAsset      = LoadObject<UMaterialInterface>(nullptr, HeatSheathMatPath);
    OverloadBladesMeshAsset = LoadObject<UStaticMesh>(nullptr, OverloadBladesMeshPath);
    OverloadBladesMatAsset  = LoadObject<UMaterialInterface>(nullptr, OverloadBladesMatPath);
    ThermalRiseNiagaraAsset = LoadObject<UNiagaraSystem>(nullptr, ThermalRiseNiagaraPath);
    OverloadJetNiagaraAsset = LoadObject<UNiagaraSystem>(nullptr, OverloadJetNiagaraPath);
    OverloadSustainedAsset  = LoadObject<UNiagaraSystem>(nullptr, OverloadSustainedPath);
    OverloadIgniteSound     = LoadObject<USoundBase>(nullptr, OverloadIgniteSfxPath);
    OverloadHissSound       = LoadObject<USoundBase>(nullptr, OverloadHissSfxPath);
}

void UQBZ191HeatComponent::TriggerOverloadIgnitionPresentation(double Now)
{
    if (IsDedicatedServerComp(this) || !GetWorld()) return;
    LazyLoadVFX();
    OverloadBurstAge = 0.f;
    SetComponentTickEnabled(true);

    bool bFirst = false;
    USkinnedMeshComponent* Host = ResolveLiveWeaponHost(bFirst);
    const FVector SoundPos = IsValid(Host)
        ? Host->GetSocketTransform(TEXT("WPN_root")).TransformPosition(MidBarrelRootMeters)
        : GetOwner()->GetActorLocation();

    // 1) Fire One-Shot Supersonic Lateral Gas-Blade & Spark Eruption (NS_QBZ191_OverloadJetSparks)
    if (IsValid(Host) && OverloadJetNiagaraAsset)
    {
        if (!IsValid(OverloadBurstNiagara))
        {
            OverloadBurstNiagara = NewObject<UNiagaraComponent>(GetOwner());
            GetOwner()->AddInstanceComponent(OverloadBurstNiagara);
            OverloadBurstNiagara->SetAutoActivate(false);
            OverloadBurstNiagara->SetAutoDestroy(false);
            OverloadBurstNiagara->SetAsset(OverloadJetNiagaraAsset);
            OverloadBurstNiagara->SetTickBehavior(ENiagaraTickBehavior::ForceTickLast);
            ConfigureNoCostVFXComp(OverloadBurstNiagara);
            OverloadBurstNiagara->RegisterComponent();
        }
        const FTransform Root = Host->GetSocketTransform(TEXT("WPN_root"));
        OverloadBurstNiagara->SetOnlyOwnerSee(bFirst);
        OverloadBurstNiagara->SetFirstPersonPrimitiveType(Host->FirstPersonPrimitiveType);
        OverloadBurstNiagara->SetWorldLocationAndRotation(Root.TransformPosition(MidBarrelRootMeters), Root.GetRotation());
        OverloadBurstNiagara->SetWorldScale3D(FVector::OneVector);
        float AdsDim = 0.f;
        if (const auto* Pawn = Cast<AFPSGAMECharacter>(GetOwner()); Pawn && Pawn->IsLocallyControlled())
            AdsDim = FMath::Clamp(Pawn->GetWeaponADSFactor(), 0.f, 1.f);
        OverloadBurstNiagara->SetVariableFloat(TEXT("User.Scale"), bFirst ? 0.92f : 1.05f);
        OverloadBurstNiagara->SetVariableFloat(TEXT("User.AdsDim"), AdsDim);
        OverloadBurstNiagara->ReinitializeSystem();
        OverloadBurstNiagara->Activate(true);
    }

    // 2) Crisp Layered Industrial Pressurized Overdrive Sound (1P 2D / 3P 3D Attenuated, 2200 cm distance cull!)
    const auto* Pawn = Cast<APawn>(GetOwner());
    const bool bLocal = Pawn && Pawn->IsLocallyControlled();
    if (!bLocal)
    {
        if (const APlayerController* LocalPC = FindLocalPlayerController(GetWorld());
            LocalPC && LocalPC->PlayerCameraManager)
        {
            if (FVector::DistSquared(LocalPC->PlayerCameraManager->GetCameraLocation(), SoundPos) > FMath::Square(2400.f))
                return;
        }
    }
    auto PlaySfx = [&](USoundBase* Sfx, float Vol, float Pitch)
    {
        if (!Sfx) return;
        if (bLocal) UGameplayStatics::PlaySound2D(this, Sfx, Vol, Pitch);
        else UGameplayStatics::PlaySoundAtLocation(this, Sfx, SoundPos, Vol, Pitch, 0.f, GetOverloadAttenuation(2200.f));
    };
    PlaySfx(OverloadIgniteSound, 0.56f, 1.44f);
    PlaySfx(OverloadHissSound,   0.48f, 1.32f);
}

void UQBZ191HeatComponent::ResetVisual()
{
    if (Target > 0.f || Shown > 0.f || ShownOverload > 0.f || !Bindings.IsEmpty())
        ClearArt();
    Target = Shown = ShownOverload = ShownShotPulse = 0.f;
    ShownAdsDim = -1.f;
    bRefreshArt = false;
}

void UQBZ191HeatComponent::ResetVFXDirtyCaches()
{
    LastSheathHeat = LastSheathOverload = LastSheathAds = -1.f;
    LastBladesBurst = LastBladesOverload = LastBladesShot = LastBladesAds = -1.f;
    LastThermalHeat = LastThermalOverload = LastThermalSmoke = LastThermalAds = -1.f;
    LastSustainedShot = LastSustainedAds = -1.f;
    LastGlowIntensity = -1.f;
}

void UQBZ191HeatComponent::NotifyOverloadStatusIfChanged(bool bOverloaded)
{
    if (bNotifiedOverloadTile == bOverloaded) return;
    AActor* Owner = GetOwner();
    if (!Owner) return;
    const auto* Pawn = Cast<APawn>(Owner);
    // Never let a SimulatedProxy broadcast StatusEffectsComponent::Notify into another player's HUD.
    if (!Owner->HasAuthority() && !(Pawn && Pawn->IsLocallyControlled())) return;
    bNotifiedOverloadTile = bOverloaded;
    UStatusEffectsComponent::Notify(Owner);
}

void UQBZ191HeatComponent::StopAllVFX()
{
    if (IsValid(HeatSheathComp) && HeatSheathComp->IsVisible())
        HeatSheathComp->SetVisibility(false);
    if (IsValid(OverloadBladesComp) && OverloadBladesComp->IsVisible())
        OverloadBladesComp->SetVisibility(false);
    if (IsValid(BarrelThermalNiagara) && BarrelThermalNiagara->IsActive())
    {
        BarrelThermalNiagara->SetVariableFloat(TEXT("User.Heat01"), 0.f);
        BarrelThermalNiagara->SetVariableFloat(TEXT("User.Overload01"), 0.f);
        BarrelThermalNiagara->SetVariableFloat(TEXT("User.CoolSmoke01"), 0.f);
        BarrelThermalNiagara->Deactivate();
    }
    if (IsValid(OverloadSustainedNiagara) && OverloadSustainedNiagara->IsActive())
    {
        OverloadSustainedNiagara->SetVariableFloat(TEXT("User.Intensity"), 0.f);
        OverloadSustainedNiagara->SetVariableFloat(TEXT("User.ShotPulse"), 0.f);
        OverloadSustainedNiagara->Deactivate();
    }
    if (IsValid(BarrelGlowLight) && BarrelGlowLight->IsVisible())
    {
        BarrelGlowLight->SetIntensity(0.f);
        BarrelGlowLight->SetVisibility(false);
    }
    ResetVFXDirtyCaches();
}

void UQBZ191HeatComponent::UpdateVFXRig(float Heat01, bool bOverloaded, float DeltaSeconds, double Now, float AdsDim)
{
    if (IsDedicatedServerComp(this)) return;
    bool bFirst = false;
    USkinnedMeshComponent* Host = ResolveLiveWeaponHost(bFirst);
    if (!IsValid(Host))
    {
        StopAllVFX();
        return;
    }

    // 3P distance cull (matches 4500 cm LDMaxDrawDistance so distant players/turrets skip Niagara + MID churn!)
    if (!bFirst && !bAuditOverride)
    {
        if (const APlayerController* LocalPC = FindLocalPlayerController(GetWorld());
            LocalPC && LocalPC->PlayerCameraManager)
        {
            if (FVector::DistSquared(LocalPC->PlayerCameraManager->GetCameraLocation(), Host->GetComponentLocation()) > FMath::Square(4500.f))
            {
                StopAllVFX();
                return;
            }
        }
    }

    LazyLoadVFX();
    const FTransform Root = Host->GetSocketTransform(TEXT("WPN_root"));
    const bool bHostChanged = (VFXBoundHost.Get() != Host) || (bVFXBoundFirstPerson != bFirst);
    if (bHostChanged)
    {
        VFXBoundHost = Host;
        bVFXBoundFirstPerson = bFirst;
        ResetVFXDirtyCaches();
    }

    const float Burst01 = bAuditOverride
        ? FMath::Clamp(AuditBurst, 0.f, 1.f)
        : ((OverloadBurstAge >= 0.f)
            ? FMath::SmoothStep(0.f, 0.05f, OverloadBurstAge) * FMath::Pow(1.f - FMath::Clamp(OverloadBurstAge / OverloadBurstDuration, 0.f, 1.f), 1.35f)
            : 0.f);
    const float CurShotPulse = bAuditOverride ? FMath::Clamp(AuditShotPulse, 0.f, 1.f) : FMath::Clamp(ShotPulse, 0.f, 1.f);
    const float OverloadF = bOverloaded ? 1.f : 0.f;

    // 1) Conformal Optical Heat-Haze Sheath (visible smoothly from Heat >= 12%, zero silhouette edge!)
    const bool bWantSheath = Heat01 >= 0.12f;
    if (bWantSheath && HeatSheathMeshAsset && HeatSheathMatAsset)
    {
        if (!IsValid(HeatSheathComp))
        {
            HeatSheathComp = NewObject<UStaticMeshComponent>(GetOwner());
            GetOwner()->AddInstanceComponent(HeatSheathComp);
            HeatSheathComp->SetStaticMesh(HeatSheathMeshAsset);
            ConfigureNoCostVFXComp(HeatSheathComp);
            HeatSheathComp->RegisterComponent();
        }
        if (bHostChanged || HeatSheathComp->GetAttachParent() != Host)
        {
            HeatSheathComp->AttachToComponent(Host, FAttachmentTransformRules::SnapToTargetNotIncludingScale, TEXT("WPN_root"));
            HeatSheathComp->SetRelativeLocationAndRotation(FVector::ZeroVector, FRotator::ZeroRotator);
            HeatSheathComp->SetRelativeScale3D(FVector(0.01f));
            HeatSheathComp->SetOnlyOwnerSee(bFirst);
            HeatSheathComp->SetFirstPersonPrimitiveType(Host->FirstPersonPrimitiveType);
        }
        if (!IsValid(HeatSheathMID))
        {
            HeatSheathMID = UMaterialInstanceDynamic::Create(HeatSheathMatAsset, this);
            HeatSheathComp->SetMaterial(0, HeatSheathMID);
            LastSheathHeat = LastSheathOverload = LastSheathAds = -1.f;
        }
        else if (HeatSheathComp->GetMaterial(0) != HeatSheathMID.Get())
        {
            HeatSheathComp->SetMaterial(0, HeatSheathMID);
        }
        if (HeatSheathMID)
        {
            if (FMath::Abs(Heat01 - LastSheathHeat) > 0.004f) { HeatSheathMID->SetScalarParameterValue(ParamHeat01, Heat01); LastSheathHeat = Heat01; }
            if (FMath::Abs(OverloadF - LastSheathOverload) > 0.004f) { HeatSheathMID->SetScalarParameterValue(ParamOverload01, OverloadF); LastSheathOverload = OverloadF; }
            if (FMath::Abs(AdsDim - LastSheathAds) > 0.008f) { HeatSheathMID->SetScalarParameterValue(ParamAdsDim, AdsDim); LastSheathAds = AdsDim; }
        }
        if (!HeatSheathComp->IsVisible()) HeatSheathComp->SetVisibility(true);
    }
    else if (IsValid(HeatSheathComp) && HeatSheathComp->IsVisible())
    {
        HeatSheathComp->SetVisibility(false);
    }

    // 2) Swept 4-Pair Supersonic Overload Gas-Blades (erupts explosively on 100 entry + pulses crisply while Overloaded!)
    const bool bWantBlades = (Burst01 > 0.01f) || bOverloaded;
    if (bWantBlades && OverloadBladesMeshAsset && OverloadBladesMatAsset)
    {
        if (!IsValid(OverloadBladesComp))
        {
            OverloadBladesComp = NewObject<UStaticMeshComponent>(GetOwner());
            GetOwner()->AddInstanceComponent(OverloadBladesComp);
            OverloadBladesComp->SetStaticMesh(OverloadBladesMeshAsset);
            ConfigureNoCostVFXComp(OverloadBladesComp);
            OverloadBladesComp->RegisterComponent();
        }
        if (bHostChanged || OverloadBladesComp->GetAttachParent() != Host)
        {
            OverloadBladesComp->AttachToComponent(Host, FAttachmentTransformRules::SnapToTargetNotIncludingScale, TEXT("WPN_root"));
            OverloadBladesComp->SetRelativeLocationAndRotation(FVector::ZeroVector, FRotator::ZeroRotator);
            OverloadBladesComp->SetRelativeScale3D(FVector(0.01f));
            OverloadBladesComp->SetOnlyOwnerSee(bFirst);
            OverloadBladesComp->SetFirstPersonPrimitiveType(Host->FirstPersonPrimitiveType);
        }
        if (!IsValid(OverloadBladesMID))
        {
            OverloadBladesMID = UMaterialInstanceDynamic::Create(OverloadBladesMatAsset, this);
            OverloadBladesComp->SetMaterial(0, OverloadBladesMID);
            LastBladesBurst = LastBladesOverload = LastBladesShot = LastBladesAds = -1.f;
        }
        else if (OverloadBladesComp->GetMaterial(0) != OverloadBladesMID.Get())
        {
            OverloadBladesComp->SetMaterial(0, OverloadBladesMID);
        }
        if (OverloadBladesMID)
        {
            if (FMath::Abs(Burst01 - LastBladesBurst) > 0.004f) { OverloadBladesMID->SetScalarParameterValue(ParamBurst01, Burst01); LastBladesBurst = Burst01; }
            if (FMath::Abs(OverloadF - LastBladesOverload) > 0.004f) { OverloadBladesMID->SetScalarParameterValue(ParamOverload01, OverloadF); LastBladesOverload = OverloadF; }
            if (FMath::Abs(CurShotPulse - LastBladesShot) > 0.004f) { OverloadBladesMID->SetScalarParameterValue(ParamShotPulse01, CurShotPulse); LastBladesShot = CurShotPulse; }
            if (FMath::Abs(AdsDim - LastBladesAds) > 0.008f) { OverloadBladesMID->SetScalarParameterValue(ParamAdsDim, AdsDim); LastBladesAds = AdsDim; }
        }
        if (!OverloadBladesComp->IsVisible()) OverloadBladesComp->SetVisibility(true);
    }
    else if (IsValid(OverloadBladesComp) && OverloadBladesComp->IsVisible())
    {
        OverloadBladesComp->SetVisibility(false);
    }

    // 3) Barrel Thermal Rise & Natural Cooldown Wispy Smoke + Flute Micro-Embers (world-space)
    const double WorldNow = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.;
    const float IdleSec = static_cast<float>(FMath::Max(0.0, WorldNow - LastShotClientTime));
    const float NaturalCoolSmoke = bAuditOverride
        ? FMath::Clamp(AuditCoolSmoke, 0.f, 1.f)
        : ((Heat01 > 0.08f && IdleSec >= 0.30f)
            ? FMath::Clamp(Heat01 * 1.15f, 0.f, 1.f) * FMath::SmoothStep(0.30f, 1.10f, IdleSec)
            : 0.f);

    const FVector MidWorld = Root.TransformPosition(MidBarrelRootMeters);
    const FQuat RootRot = Root.GetRotation();

    if ((Heat01 > 0.20f || NaturalCoolSmoke > 0.05f) && ThermalRiseNiagaraAsset)
    {
        bool bCreatedOrChanged = bHostChanged;
        if (!IsValid(BarrelThermalNiagara))
        {
            BarrelThermalNiagara = NewObject<UNiagaraComponent>(GetOwner());
            GetOwner()->AddInstanceComponent(BarrelThermalNiagara);
            BarrelThermalNiagara->SetAutoActivate(false);
            BarrelThermalNiagara->SetAutoDestroy(false);
            BarrelThermalNiagara->SetAsset(ThermalRiseNiagaraAsset);
            BarrelThermalNiagara->SetTickBehavior(ENiagaraTickBehavior::ForceTickLast);
            ConfigureNoCostVFXComp(BarrelThermalNiagara);
            BarrelThermalNiagara->RegisterComponent();
            bCreatedOrChanged = true;
        }
        if (bCreatedOrChanged)
        {
            BarrelThermalNiagara->SetOnlyOwnerSee(bFirst);
            BarrelThermalNiagara->SetFirstPersonPrimitiveType(Host->FirstPersonPrimitiveType);
            BarrelThermalNiagara->SetWorldScale3D(FVector::OneVector);
            BarrelThermalNiagara->SetVariableFloat(TEXT("User.Scale"), bFirst ? 0.90f : 1.05f);
            LastThermalHeat = LastThermalOverload = LastThermalSmoke = LastThermalAds = -1.f;
        }
        BarrelThermalNiagara->SetWorldLocationAndRotation(MidWorld, RootRot);
        if (FMath::Abs(Heat01 - LastThermalHeat) > 0.004f) { BarrelThermalNiagara->SetVariableFloat(TEXT("User.Heat01"), Heat01); LastThermalHeat = Heat01; }
        if (FMath::Abs(OverloadF - LastThermalOverload) > 0.004f) { BarrelThermalNiagara->SetVariableFloat(TEXT("User.Overload01"), OverloadF); LastThermalOverload = OverloadF; }
        if (FMath::Abs(NaturalCoolSmoke - LastThermalSmoke) > 0.004f) { BarrelThermalNiagara->SetVariableFloat(TEXT("User.CoolSmoke01"), NaturalCoolSmoke); LastThermalSmoke = NaturalCoolSmoke; }
        if (FMath::Abs(AdsDim - LastThermalAds) > 0.008f) { BarrelThermalNiagara->SetVariableFloat(TEXT("User.AdsDim"), AdsDim); LastThermalAds = AdsDim; }
        if (!BarrelThermalNiagara->IsActive()) BarrelThermalNiagara->Activate(false);
    }
    else if (IsValid(BarrelThermalNiagara) && BarrelThermalNiagara->IsActive())
    {
        BarrelThermalNiagara->SetVariableFloat(TEXT("User.Heat01"), 0.f);
        BarrelThermalNiagara->SetVariableFloat(TEXT("User.Overload01"), 0.f);
        BarrelThermalNiagara->SetVariableFloat(TEXT("User.CoolSmoke01"), 0.f);
        BarrelThermalNiagara->Deactivate();
        LastThermalHeat = LastThermalOverload = LastThermalSmoke = -1.f;
    }

    // 4) Sustained Overload Lateral Rapid-Venting Sparks & Fine Steam Wisps
    if (bOverloaded && OverloadSustainedAsset)
    {
        bool bCreatedOrChanged = bHostChanged;
        if (!IsValid(OverloadSustainedNiagara))
        {
            OverloadSustainedNiagara = NewObject<UNiagaraComponent>(GetOwner());
            GetOwner()->AddInstanceComponent(OverloadSustainedNiagara);
            OverloadSustainedNiagara->SetAutoActivate(false);
            OverloadSustainedNiagara->SetAutoDestroy(false);
            OverloadSustainedNiagara->SetAsset(OverloadSustainedAsset);
            OverloadSustainedNiagara->SetTickBehavior(ENiagaraTickBehavior::ForceTickLast);
            ConfigureNoCostVFXComp(OverloadSustainedNiagara);
            OverloadSustainedNiagara->RegisterComponent();
            bCreatedOrChanged = true;
        }
        if (bCreatedOrChanged)
        {
            OverloadSustainedNiagara->SetOnlyOwnerSee(bFirst);
            OverloadSustainedNiagara->SetFirstPersonPrimitiveType(Host->FirstPersonPrimitiveType);
            OverloadSustainedNiagara->SetWorldScale3D(FVector::OneVector);
            OverloadSustainedNiagara->SetVariableFloat(TEXT("User.Scale"), bFirst ? 0.88f : 1.02f);
            OverloadSustainedNiagara->SetVariableFloat(TEXT("User.Intensity"), 1.0f);
            LastSustainedShot = LastSustainedAds = -1.f;
        }
        OverloadSustainedNiagara->SetWorldLocationAndRotation(MidWorld, RootRot);
        if (FMath::Abs(CurShotPulse - LastSustainedShot) > 0.004f) { OverloadSustainedNiagara->SetVariableFloat(TEXT("User.ShotPulse"), CurShotPulse); LastSustainedShot = CurShotPulse; }
        if (FMath::Abs(AdsDim - LastSustainedAds) > 0.008f) { OverloadSustainedNiagara->SetVariableFloat(TEXT("User.AdsDim"), AdsDim); LastSustainedAds = AdsDim; }
        if (!OverloadSustainedNiagara->IsActive())
        {
            OverloadSustainedNiagara->SetVariableFloat(TEXT("User.Intensity"), 1.0f);
            OverloadSustainedNiagara->Activate(false);
        }
    }
    else if (IsValid(OverloadSustainedNiagara) && OverloadSustainedNiagara->IsActive())
    {
        OverloadSustainedNiagara->SetVariableFloat(TEXT("User.Intensity"), 0.f);
        OverloadSustainedNiagara->SetVariableFloat(TEXT("User.ShotPulse"), 0.f);
        OverloadSustainedNiagara->Deactivate();
        LastSustainedShot = -1.f;
    }

    // 5) Keep active one-shot ignition burst anchored to barrel while playing
    if (IsValid(OverloadBurstNiagara) && OverloadBurstNiagara->IsActive())
    {
        OverloadBurstNiagara->SetWorldLocationAndRotation(MidWorld, RootRot);
        OverloadBurstNiagara->SetVariableFloat(TEXT("User.AdsDim"), AdsDim);
    }

    // 6) Subtle 1P-only NoShadow Warm Barrel Rim Light (ue5-lighting-workflow: Unitless k=7.0, R=140 cm, OwnerOnly)
    if (bFirst && Heat01 >= 0.40f)
    {
        if (!IsValid(BarrelGlowLight))
        {
            BarrelGlowLight = NewObject<UPointLightComponent>(GetOwner());
            GetOwner()->AddInstanceComponent(BarrelGlowLight);
            BarrelGlowLight->SetCastShadows(false);
            BarrelGlowLight->bUseInverseSquaredFalloff = false;
            BarrelGlowLight->LightFalloffExponent = 7.0f;
            BarrelGlowLight->SetIntensityUnits(ELightUnits::Unitless);
            BarrelGlowLight->SetAttenuationRadius(140.f);
            BarrelGlowLight->SetSourceRadius(3.5f);
            BarrelGlowLight->bAffectTranslucentLighting = false;
            BarrelGlowLight->ComponentTags.AddUnique(TagTransientFX);
            BarrelGlowLight->RegisterComponent();
            LastGlowIntensity = -1.f;
        }
        const float LightGain = (FMath::SmoothStep(0.40f, 1.0f, Heat01) * 1.15f + OverloadF * 0.75f + Burst01 * 1.85f) * (1.f - 0.50f * AdsDim);
        BarrelGlowLight->SetWorldLocation(MidWorld + Root.GetRotation().GetAxisZ() * 6.f);
        if (FMath::Abs(LightGain - LastGlowIntensity) > 0.02f)
        {
            const FLinearColor WarmCol = FMath::Lerp(FLinearColor(1.0f, 0.28f, 0.04f), FLinearColor(1.0f, 0.72f, 0.30f), FMath::Clamp(OverloadF * 0.65f + Burst01 * 0.35f, 0.f, 1.f));
            BarrelGlowLight->SetLightColor(WarmCol);
            BarrelGlowLight->SetIntensity(LightGain);
            LastGlowIntensity = LightGain;
        }
        if (!BarrelGlowLight->IsVisible()) BarrelGlowLight->SetVisibility(true);
    }
    else if (IsValid(BarrelGlowLight) && BarrelGlowLight->IsVisible())
    {
        BarrelGlowLight->SetIntensity(0.f);
        BarrelGlowLight->SetVisibility(false);
        LastGlowIntensity = 0.f;
    }
}

void UQBZ191HeatComponent::UpdateVisual(float Points, bool bOverloaded, float DeltaSeconds, double Now)
{
    if (IsDedicatedServerComp(this)) return;

    const float EffPoints = bAuditOverride ? AuditHeat : Points;
    const bool EffOverload = bAuditOverride ? bAuditOverload : bOverloaded;
    const float Heat01 = FMath::Clamp(EffPoints / Full, 0.f, 1.f);

    if (Heat01 <= 0.01f && !EffOverload && OverloadBurstAge < 0.f)
    {
        StopAllVFX();
        ResetVisual();
        return;
    }

    const bool bFirst = (Target <= 0.f && Shown <= 0.f && Bindings.IsEmpty());
    Target = Heat01;
    const float OverloadTarget = EffOverload ? 1.f : 0.f;
    const float ShotPulseTarget = bAuditOverride ? FMath::Clamp(AuditShotPulse, 0.f, 1.f) : FMath::Clamp(ShotPulse, 0.f, 1.f);

    float AdsDim = 0.f;
    if (const auto* Pawn = Cast<AFPSGAMECharacter>(GetOwner()); Pawn && Pawn->IsLocallyControlled())
        AdsDim = FMath::Clamp(Pawn->GetWeaponADSFactor(), 0.f, 1.f);

    if (bFirst || bRefreshArt) BindArt();

    float NextHeat = Target;
    float NextOverload = OverloadTarget;
    if (!bFirst && DeltaSeconds > 0.f && !bAuditOverride)
    {
        NextHeat = FMath::FInterpConstantTo(Shown, Target, DeltaSeconds, 3.2f);
        NextOverload = FMath::FInterpConstantTo(ShownOverload, OverloadTarget, DeltaSeconds, 5.5f);
    }

    if (bFirst || !FMath::IsNearlyEqual(Shown, NextHeat, 0.002f)
        || !FMath::IsNearlyEqual(ShownOverload, NextOverload, 0.002f)
        || !FMath::IsNearlyEqual(ShownShotPulse, ShotPulseTarget, 0.004f)
        || !FMath::IsNearlyEqual(ShownAdsDim, AdsDim, 0.01f))
    {
        ApplyParams(NextHeat, NextOverload, ShotPulseTarget, AdsDim);
    }

    UpdateVFXRig(NextHeat, EffOverload, DeltaSeconds, Now, AdsDim);
}

void UQBZ191HeatComponent::ForceAuditVisualState(float HeatPts, bool bOverload, float BurstAlpha, float ShotPulseAlpha, float CoolSmokeAlpha)
{
    bAuditOverride = true;
    AuditHeat = FMath::Clamp(HeatPts, 0.f, Full);
    bAuditOverload = bOverload;
    AuditBurst = FMath::Clamp(BurstAlpha, 0.f, 1.f);
    AuditShotPulse = FMath::Clamp(ShotPulseAlpha, 0.f, 1.f);
    AuditCoolSmoke = FMath::Clamp(CoolSmokeAlpha, 0.f, 1.f);
    bRefreshArt = true;
    const double Now = LastClock();
    UpdateVisual(AuditHeat, bAuditOverload, 0.f, Now);
    if (AuditBurst > 0.05f)
        TriggerOverloadIgnitionPresentation(Now);
    SetComponentTickEnabled(true);
}

void UQBZ191HeatComponent::RefreshArt()
{
    if (Target > 0.f || Shown > 0.f || bAuditOverride) bRefreshArt = true;
}

void UQBZ191HeatComponent::ApplyParams(float HeatLevel, float OverloadLevel, float ShotPulseLevel, float AdsDim)
{
    Shown = HeatLevel;
    ShownOverload = OverloadLevel;
    ShownShotPulse = ShotPulseLevel;
    ShownAdsDim = AdsDim;
    auto SetAll = [&](UMaterialInstanceDynamic* MID)
    {
        if (!MID) return;
        MID->SetScalarParameterValue(ParamHeat01, HeatLevel);
        MID->SetScalarParameterValue(ParamOverload01, OverloadLevel);
        MID->SetScalarParameterValue(ParamShotPulse01, ShotPulseLevel);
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
    ApplyParams(Shown, ShownOverload, ShownShotPulse, FMath::Max(0.f, ShownAdsDim));
}

void UQBZ191HeatComponent::EndPlay(const EEndPlayReason::Type Reason)
{
    ClearArt();
    if (IsValid(HeatSheathComp))           { HeatSheathComp->DestroyComponent();           HeatSheathComp = nullptr; }
    if (IsValid(OverloadBladesComp))       { OverloadBladesComp->DestroyComponent();       OverloadBladesComp = nullptr; }
    if (IsValid(BarrelThermalNiagara))     { BarrelThermalNiagara->DestroyComponent();     BarrelThermalNiagara = nullptr; }
    if (IsValid(OverloadBurstNiagara))     { OverloadBurstNiagara->DestroyComponent();     OverloadBurstNiagara = nullptr; }
    if (IsValid(OverloadSustainedNiagara)) { OverloadSustainedNiagara->DestroyComponent(); OverloadSustainedNiagara = nullptr; }
    if (IsValid(BarrelGlowLight))          { BarrelGlowLight->DestroyComponent();          BarrelGlowLight = nullptr; }
    Super::EndPlay(Reason);
}
