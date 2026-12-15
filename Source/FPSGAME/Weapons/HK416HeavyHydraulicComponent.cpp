#include "HK416HeavyHydraulicComponent.h"
#include "HK416HeavyHydraulic.h"
#include "GunsmithSystem.h"
#include "../FPSGAMECharacter.h"
#include "../FPSGAMEPlayerController.h"
#include "../Building/VoxelBuildComponent.h"
#include "../Monsters/BoundCongregateCaptureComponent.h"
#include "../Monsters/FPSCombatHealthComponent.h"
#include "../Multiplayer/ColdSteelAuthorityContext.h"
#include "../UI/ColdSteelInventoryTypes.h"
#include "../UI/ColdSteelStatusModel.h"
#include "../UI/StatusEffectsComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/GameInstance.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/GameStateBase.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "Net/UnrealNetwork.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"

namespace
{
    const FName SlotHydraulicPistons(TEXT("M_HK416_HeavyHydraulic_Pistons"));
    const FName SlotThermalBarrel(TEXT("M_HK416_HeavyHydraulic_ThermalBarrel"));
    const FName SlotThermalCore(TEXT("M_HK416_HeavyHydraulic_ThermalCore"));

    const FName ParamPistonWorldOffset(TEXT("PistonWorldOffset"));
    const FName ParamHeatGlow(TEXT("HeatGlow"));
    const FName ParamPierceMode(TEXT("PierceMode"));
    const FName ParamAdsDim(TEXT("AdsDim"));
    const FName ParamTrailAge(TEXT("TrailAge"));
    const FName ParamTrailLengthM(TEXT("TrailLengthM"));
    const FName ParamStackAlpha(TEXT("StackAlpha"));
    const FName TagTransientFX(TEXT("WeaponTransientFX"));

    bool IsDedicatedServerComp(const UActorComponent* Comp)
    {
        return !Comp || Comp->GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer();
    }

    int32 FindSlotIndexByName(const USkeletalMeshComponent* Mesh, const FName& SlotName)
    {
        const USkeletalMesh* Skel = Mesh ? Mesh->GetSkeletalMeshAsset() : nullptr;
        if (!Skel)
            return INDEX_NONE;
        const TArray<FSkeletalMaterial>& Mats = Skel->GetMaterials();
        for (int32 i = 0; i < Mats.Num(); ++i)
        {
            if (Mats[i].MaterialSlotName == SlotName)
                return i;
        }
        return INDEX_NONE;
    }

    UMaterialInstanceDynamic* EnsureCachedSlotMID(USkeletalMeshComponent* Mesh, int32 SlotIdx,
                                                  TObjectPtr<UMaterialInstanceDynamic>& CacheMID)
    {
        if (!IsValid(Mesh) || SlotIdx == INDEX_NONE)
            return nullptr;
        UMaterialInterface* Cur = Mesh->GetMaterial(SlotIdx);
        if (IsValid(CacheMID) && Cur == CacheMID)
            return CacheMID;
        if (auto* Existing = Cast<UMaterialInstanceDynamic>(Cur))
        {
            CacheMID = Existing;
            return Existing;
        }
        CacheMID = Mesh->CreateDynamicMaterialInstance(SlotIdx, Cur);
        return CacheMID;
    }

    FVector ResolveBoreForwardWorld(const USkeletalMeshComponent* Mesh)
    {
        if (!IsValid(Mesh))
            return FVector::ForwardVector;
        if (Mesh->DoesSocketExist(TEXT("WPN_SOCKET_Muzzle")) && Mesh->DoesSocketExist(TEXT("WPN_root")))
        {
            const FVector Dir = Mesh->GetSocketLocation(TEXT("WPN_SOCKET_Muzzle")) - Mesh->GetSocketLocation(TEXT("WPN_root"));
            if (!Dir.IsNearlyZero())
                return Dir.GetSafeNormal();
        }
        if (Mesh->DoesSocketExist(TEXT("WPN_root")))
            return Mesh->GetSocketTransform(TEXT("WPN_root")).GetUnitAxis(EAxis::Y).GetSafeNormal();
        return Mesh->GetForwardVector();
    }
}

UHK416HeavyHydraulicComponent::UHK416HeavyHydraulicComponent()
{
    SetIsReplicatedByDefault(true);
    PrimaryComponentTick.bCanEverTick = true;
    PrimaryComponentTick.bStartWithTickEnabled = false;
    PrimaryComponentTick.TickGroup = TG_PostUpdateWork;
}

void UHK416HeavyHydraulicComponent::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
    Super::GetLifetimeReplicatedProps(OutLifetimeProps);
    DOREPLIFETIME(UHK416HeavyHydraulicComponent, State);
}

double UHK416HeavyHydraulicComponent::ServerClock() const
{
    const UWorld* W = GetWorld();
    const AGameStateBase* GS = W ? W->GetGameState() : nullptr;
    return GS ? GS->GetServerWorldTimeSeconds() : (W ? W->GetTimeSeconds() : 0.);
}

const UColdSteelStatusModel* UHK416HeavyHydraulicComponent::ResolveModel() const
{
    const auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
    if (!Char)
        return Profile.Get();
    if (Char->HasAuthority())
    {
        if (const UColdSteelStatusModel* Auth = ColdSteelAuthority::ForPawn(Char))
            return Auth;
        if (const UColdSteelStatusModel* Shadow = Char->GetNetShadowProfile())
            return Shadow;
    }
    if (Profile.IsValid())
        return Profile.Get();
    if (Char->IsLocallyControlled() && Char->GetGameInstance())
        return Char->GetGameInstance()->GetSubsystem<UColdSteelStatusModel>();
    return nullptr;
}

bool UHK416HeavyHydraulicComponent::NoAbilityCooldown() const
{
    const UColdSteelStatusModel* Model = ResolveModel();
    return Model && Model->HasNoAbilityCooldown();
}

bool UHK416HeavyHydraulicComponent::IsEquippedOnAuthority(FString* OutInstance) const
{
    const auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
    if (!Char)
        return false;
    if (const auto* Health = Char->FindComponentByClass<UFPSCombatHealthComponent>(); Health && Health->IsDead())
        return false;
    const UColdSteelStatusModel* Model = ResolveModel();
    if (!Model || Model->ActiveProductionTool())
        return false;
    const FColdSteelItem* Eq = Model->ActiveFirearm();
    if (!Eq || Eq->Definition != HK416HeavyHydraulic::Weapon)
        return false;
    const UGameInstance* GI = Char->GetGameInstance();
    const UGunsmithSystem* Gunsmith = GI ? GI->GetSubsystem<UGunsmithSystem>() : nullptr;
    if (!Gunsmith || !HK416HeavyHydraulic::InstalledOnItem(*Eq, Gunsmith))
        return false;
    if (OutInstance)
        *OutInstance = Eq->InstanceId;
    return true;
}

bool UHK416HeavyHydraulicComponent::IsWeaponActiveForG() const
{
    const auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
    if (!Char)
        return false;
    if (const auto* Health = Char->FindComponentByClass<UFPSCombatHealthComponent>(); Health && Health->IsDead())
        return false;
    const UColdSteelStatusModel* Model = ResolveModel();
    if (Model)
    {
        if (Model->ActiveProductionTool())
            return false;
        const FColdSteelItem* Item = Model->ActiveFirearm();
        const UGunsmithSystem* Gunsmith = Char->GetGameInstance()
            ? Char->GetGameInstance()->GetSubsystem<UGunsmithSystem>() : nullptr;
        return Item && HK416HeavyHydraulic::InstalledOnItem(*Item, Gunsmith);
    }
    return bLocalEquipped || State.bEquipped;
}

bool UHK416HeavyHydraulicComponent::IsHeavyPierceActive() const
{
    const double Now = ServerClock();
    if (State.HeavyPierceEndServerTime > Now)
        return true;
    if (LocalPredictedPierceUntil > Now && LocalPredictedPendingUntil > Now)
        return true;
    return false;
}

bool UHK416HeavyHydraulicComponent::IsCooldownActive() const
{
    if (NoAbilityCooldown())
        return false;
    return State.CooldownEndServerTime > ServerClock();
}

bool UHK416HeavyHydraulicComponent::CanActivateHeavyPierce() const
{
    const auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
    if (!Char || !IsWeaponActiveForG())
        return false;
    if (const auto* Health = Char->FindComponentByClass<UFPSCombatHealthComponent>(); Health && Health->IsDead())
        return false;
    if (UBoundCongregateCaptureComponent::IsCaptured(Char) || Char->IsTraversing() || Char->IsLeftHandHeldForCast())
        return false;
    if (const auto* PC = Cast<APlayerController>(Char->GetController()))
    {
        if (PC->IsLocalController() && AFPSGAMEPlayerController::BlocksOngoingActions(PC))
            return false;
        if (const auto* Build = PC->FindComponentByClass<UVoxelBuildComponent>(); Build && Build->IsBuilding())
            return false;
    }
    if (IsHeavyPierceActive() || IsCooldownActive())
        return false;
    return true;
}

int32 UHK416HeavyHydraulicComponent::StabilizeStacks() const
{
    if (!IsEquipped())
        return 0;
    const int32 Raw = FMath::Clamp(State.StabilizeStacks, 0, HK416HeavyHydraulic::MaxStabilizeStacks);
    if (Raw <= 0)
        return 0;
    if (IsHeavyPierceActive())
        return Raw;
    const double Now = ServerClock();
    if (State.StabilizeDecayAtServerTime > 0. && Now >= State.StabilizeDecayAtServerTime)
    {
        const int32 Drop = 1 + FMath::FloorToInt(static_cast<float>((Now - State.StabilizeDecayAtServerTime) / HK416HeavyHydraulic::StabilizeDecaySeconds));
        return FMath::Max(0, Raw - Drop);
    }
    return Raw;
}

int32 UHK416HeavyHydraulicComponent::ShotsToNextStack() const
{
    if (StabilizeStacks() >= HK416HeavyHydraulic::MaxStabilizeStacks)
        return 0;
    return FMath::Clamp(HK416HeavyHydraulic::ShotsPerStack - State.ConsecutiveShots, 1, HK416HeavyHydraulic::ShotsPerStack);
}

float UHK416HeavyHydraulicComponent::StabilizeDecayRemainingSeconds() const
{
    const int32 Stacks = StabilizeStacks();
    if (Stacks <= 0)
        return 0.f;
    if (IsHeavyPierceActive())
        return FMath::Clamp(State.FrozenDecayRemaining > 0.f ? State.FrozenDecayRemaining : HK416HeavyHydraulic::StabilizeDecaySeconds,
                            0.f, HK416HeavyHydraulic::StabilizeDecaySeconds);
    if (State.StabilizeDecayAtServerTime <= 0.)
        return HK416HeavyHydraulic::StabilizeDecaySeconds;
    const double Now = ServerClock();
    const double Overdue = Now - State.StabilizeDecayAtServerTime;
    if (Overdue < 0.)
        return static_cast<float>(FMath::Clamp(-Overdue, 0., static_cast<double>(HK416HeavyHydraulic::StabilizeDecaySeconds)));
    const double Next = State.StabilizeDecayAtServerTime + (1 + FMath::FloorToInt(static_cast<float>(Overdue / HK416HeavyHydraulic::StabilizeDecaySeconds))) * HK416HeavyHydraulic::StabilizeDecaySeconds;
    return static_cast<float>(FMath::Clamp(Next - Now, 0., static_cast<double>(HK416HeavyHydraulic::StabilizeDecaySeconds)));
}

float UHK416HeavyHydraulicComponent::HeavyPierceRemainingSeconds() const
{
    const double Now = ServerClock();
    double End = State.HeavyPierceEndServerTime;
    if (LocalPredictedPendingUntil > Now)
        End = FMath::Max(End, LocalPredictedPierceUntil);
    return static_cast<float>(FMath::Max(0., End - Now));
}

float UHK416HeavyHydraulicComponent::CooldownRemainingSeconds() const
{
    if (NoAbilityCooldown())
        return 0.f;
    return static_cast<float>(FMath::Max(0., State.CooldownEndServerTime - ServerClock()));
}

float UHK416HeavyHydraulicComponent::CooldownFraction() const
{
    const float Rem = CooldownRemainingSeconds();
    return Rem > 0.f ? FMath::Clamp(Rem / HK416HeavyHydraulic::HeavyPierceCooldown, 0.f, 1.f) : 0.f;
}

float UHK416HeavyHydraulicComponent::RecoilMultiplier() const
{
    const int32 Stacks = StabilizeStacks();
    return FMath::Clamp(1.f - static_cast<float>(Stacks) * HK416HeavyHydraulic::RecoilReductionPerStack, 0.5f, 1.f);
}

float UHK416HeavyHydraulicComponent::ArmorPenetrationBonus() const
{
    const int32 Stacks = StabilizeStacks();
    return FMath::Clamp(static_cast<float>(Stacks) * HK416HeavyHydraulic::ArmorPenPerStack, 0.f, 0.5f);
}

void UHK416HeavyHydraulicComponent::Configure(const UColdSteelStatusModel* InProfile)
{
    Profile = InProfile;
    auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
    if (!Char)
        return;

    FString AuthInstance;
    const bool bAuthHas = Char->HasAuthority() && IsEquippedOnAuthority(&AuthInstance);

    bool bClientHas = false;
    if (const FColdSteelItem* Eq = (InProfile && !InProfile->ActiveProductionTool()) ? InProfile->ActiveFirearm() : nullptr)
    {
        if (const UGameInstance* GI = Char->GetGameInstance())
            if (const UGunsmithSystem* Gunsmith = GI->GetSubsystem<UGunsmithSystem>())
                bClientHas = HK416HeavyHydraulic::InstalledOnItem(*Eq, Gunsmith);
    }

    if (Char->HasAuthority())
    {
        const double Now = ServerClock();
        const bool bChangedEquip = (State.bEquipped != bAuthHas) || (State.EquippedInstance != AuthInstance);
        if (bChangedEquip)
        {
            // Switching away from Heavy Hydraulic ends Heavy Pierce early and starts its 15s cooldown,
            // and clears active hydraulic stabilization stacks.
            if (State.bEquipped && (!bAuthHas || State.EquippedInstance != AuthInstance))
            {
                if (State.HeavyPierceEndServerTime > Now)
                {
                    State.HeavyPierceEndServerTime = 0.;
                    State.CooldownEndServerTime = NoAbilityCooldown() ? 0. : (Now + HK416HeavyHydraulic::HeavyPierceCooldown);
                    State.LastTransitionCue = 2;
                }
                State.StabilizeStacks = 0;
                State.ConsecutiveShots = 0;
                State.StabilizeDecayAtServerTime = 0.;
                State.FrozenDecayRemaining = 0.f;
            }
            State.bEquipped = bAuthHas;
            State.EquippedInstance = bAuthHas ? AuthInstance : FString();
            ++State.Revision;
            Char->ForceNetUpdate();
        }
    }

    bLocalEquipped = Char->HasAuthority() ? bAuthHas : bClientHas;
    if (!bLocalEquipped)
    {
        LocalPredictedPierceUntil = 0.;
        LocalPredictedPendingUntil = 0.;
        FirstPersonCache = FHK416HeavyHydraulicMIDCache();
        CurrentHeatGlow = 0.f;
        ShotHeatKick = 0.f;
        PistonStrokeCM = 0.f;
        PistonVelocity = 0.f;
    }

    bWorldMeshesDirty = true;
    NotifyStatusTilesIfChanged(true);

    if (Char->HasAuthority() && (State.bEquipped || State.HeavyPierceEndServerTime > 0. || State.StabilizeStacks > 0))
        SetComponentTickEnabled(true);
    else if (!IsDedicatedServerComp(this))
        WakePresentationTick();
}

void UHK416HeavyHydraulicComponent::NotifyShotAuthority()
{
    auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
    if (!Char || !Char->HasAuthority())
        return;

    FString AuthInstance;
    if (!IsEquippedOnAuthority(&AuthInstance))
        return;

    const double Now = ServerClock();
    TickAuthorityState(Now);

    // If the player paused firing for >= 5s while still at 0 stacks, reset partial 5-shot streak.
    if (State.StabilizeStacks == 0 && State.ConsecutiveShots > 0
        && LastAuthorityShotAt > 0. && (Now - LastAuthorityShotAt) >= HK416HeavyHydraulic::StabilizeDecaySeconds)
    {
        State.ConsecutiveShots = 0;
    }
    LastAuthorityShotAt = Now;

    State.bEquipped = true;
    State.EquippedInstance = AuthInstance;

    bool bDirty = false;
    if (State.StabilizeStacks < HK416HeavyHydraulic::MaxStabilizeStacks)
    {
        ++State.ConsecutiveShots;
        if (State.ConsecutiveShots >= HK416HeavyHydraulic::ShotsPerStack)
        {
            State.ConsecutiveShots = 0;
            State.StabilizeStacks = FMath::Min(HK416HeavyHydraulic::MaxStabilizeStacks, State.StabilizeStacks + 1);
            bDirty = true;
        }
    }
    else
    {
        State.ConsecutiveShots = 0;
    }

    if (State.StabilizeStacks > 0)
    {
        if (State.HeavyPierceEndServerTime > Now)
        {
            State.FrozenDecayRemaining = HK416HeavyHydraulic::StabilizeDecaySeconds;
            State.StabilizeDecayAtServerTime = 0.;
        }
        else
        {
            State.StabilizeDecayAtServerTime = Now + HK416HeavyHydraulic::StabilizeDecaySeconds;
            State.FrozenDecayRemaining = HK416HeavyHydraulic::StabilizeDecaySeconds;
        }
        bDirty = true;
    }

    if (bDirty)
    {
        ++State.Revision;
        Char->ForceNetUpdate();
        NotifyStatusTilesIfChanged();
    }
    SetComponentTickEnabled(true);
}

void UHK416HeavyHydraulicComponent::NotifyShotVisual(bool bHeavyPierceShot)
{
    if (IsDedicatedServerComp(this))
        return;

    // Hydraulic piston recoil kick: crisp -1.15cm normal stroke, heavy -1.95cm hammer slam in Heavy Pierce Mode!
    // Keeps chrome piston rods cleanly seated inside front & rear titanium yokes at full travel.
    const float TargetSlam = bHeavyPierceShot ? 1.95f : 1.15f;
    PistonStrokeCM = FMath::Max(PistonStrokeCM, TargetSlam);
    PistonVelocity = bHeavyPierceShot ? 6.0f : 3.5f;
    ShotHeatKick = FMath::Clamp(ShotHeatKick + (bHeavyPierceShot ? 0.52f : 0.14f), 0.f, 1.f);
    bWorldMeshesDirty = true;
    WakePresentationTick();
}

void UHK416HeavyHydraulicComponent::Trigger()
{
    auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
    if (!Char || !Char->IsLocallyControlled())
        return;

    if (!CanActivateHeavyPierce())
        return;

    const double Now = ServerClock();
    if (Char->HasAuthority())
    {
        ActivateHeavyPierceAuthority();
        return;
    }

    if (Now - LastClientTriggerRpcAt < 0.15)
        return;
    LastClientTriggerRpcAt = Now;

    // 0ms client prediction for immediate feel, thermal flare & hydraulic hammer stance
    LocalPredictedPierceUntil = Now + HK416HeavyHydraulic::HeavyPierceDuration;
    LocalPredictedPendingUntil = Now + 1.25;
    ++LocalSlotFlashSerial;

    if (!IsDedicatedServerComp(this))
    {
        if (!SoundHeavyModeCue)
            SoundHeavyModeCue = LoadObject<USoundBase>(nullptr, HK416HeavyHydraulic::HeavyModeCueSoundPath);
        if (SoundHeavyModeCue)
            UGameplayStatics::PlaySound2D(this, SoundHeavyModeCue, 0.92f, 0.76f);
        bLocalPredictedCuePlayed = true;
        PistonStrokeCM = 1.65f;
        ShotHeatKick = 1.0f;
        NotifyStatusTilesIfChanged(true);
        WakePresentationTick();
    }

    ServerTriggerHeavyPierce();
}

void UHK416HeavyHydraulicComponent::ServerTriggerHeavyPierce_Implementation()
{
    if (!ActivateHeavyPierceAuthority())
        ClientHeavyPierceRejected();
}

void UHK416HeavyHydraulicComponent::ClientHeavyPierceRejected_Implementation()
{
    LocalPredictedPierceUntil = 0.;
    LocalPredictedPendingUntil = 0.;
    bLocalPredictedCuePlayed = false;
    NotifyStatusTilesIfChanged(true);
}

bool UHK416HeavyHydraulicComponent::ActivateHeavyPierceAuthority()
{
    auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
    if (!Char || !Char->HasAuthority())
        return false;

    FString AuthInstance;
    if (!IsEquippedOnAuthority(&AuthInstance))
        return false;
    if (UBoundCongregateCaptureComponent::IsCaptured(Char))
        return false;

    const double Now = ServerClock();
    TickAuthorityState(Now);
    if (State.HeavyPierceEndServerTime > Now)
        return false;
    if (!NoAbilityCooldown() && State.CooldownEndServerTime > Now)
        return false;

    // Freeze current hydraulic stabilization decay duration for the entire 15s Heavy Pierce window!
    if (State.StabilizeStacks > 0 && State.StabilizeDecayAtServerTime > Now)
        State.FrozenDecayRemaining = static_cast<float>(FMath::Clamp(State.StabilizeDecayAtServerTime - Now, 0.25, static_cast<double>(HK416HeavyHydraulic::StabilizeDecaySeconds)));
    else if (State.StabilizeStacks > 0)
        State.FrozenDecayRemaining = HK416HeavyHydraulic::StabilizeDecaySeconds;
    else
        State.FrozenDecayRemaining = 0.f;

    State.StabilizeDecayAtServerTime = 0.;
    State.bEquipped = true;
    State.EquippedInstance = AuthInstance;
    State.HeavyPierceEndServerTime = Now + HK416HeavyHydraulic::HeavyPierceDuration;
    State.LastTransitionCue = 1;
    ++State.Revision;
    ++State.SlotFlashSerial;

    LocalPredictedPierceUntil = 0.;
    LocalPredictedPendingUntil = 0.;

    Char->ForceNetUpdate();
    SetComponentTickEnabled(true);

    if (!IsDedicatedServerComp(this))
    {
        bReceivedInitialState = true;
        HandleStateTransitionCues();
        NotifyStatusTilesIfChanged(true);
        WakePresentationTick();
    }
    return true;
}

void UHK416HeavyHydraulicComponent::ReduceCooldown(float Seconds, bool bNotifyReduction)
{
    if (Seconds <= 0.f)
        return;
    auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
    if (!Char || !Char->HasAuthority())
        return;
    const double Now = ServerClock();
    if (State.CooldownEndServerTime <= Now)
        return;

    State.CooldownEndServerTime = FMath::Max(Now, State.CooldownEndServerTime - static_cast<double>(Seconds));
    ++State.Revision;
    if (bNotifyReduction)
        ++State.SlotFlashSerial;
    Char->ForceNetUpdate();
}

USoundAttenuation* UHK416HeavyHydraulicComponent::GetOrCreate3DAttenuation()
{
    if (!IsValid(Cached3DAttenuation))
    {
        Cached3DAttenuation = NewObject<USoundAttenuation>(this, TEXT("HK416HeavyHyd3DAttenuation"));
        Cached3DAttenuation->Attenuation.bAttenuate = true;
        Cached3DAttenuation->Attenuation.bSpatialize = true;
        Cached3DAttenuation->Attenuation.AttenuationShape = EAttenuationShape::Sphere;
        Cached3DAttenuation->Attenuation.AttenuationShapeExtents = FVector(160.f);
        Cached3DAttenuation->Attenuation.FalloffDistance = 2800.f;
    }
    return Cached3DAttenuation;
}

void UHK416HeavyHydraulicComponent::OnRep_State()
{
    LocalPredictedPierceUntil = 0.;
    LocalPredictedPendingUntil = 0.;
    if (!bReceivedInitialState)
    {
        bReceivedInitialState = true;
        // Late-join / re-relevance snapshot: sync state cleanly without playing stale mode-entry cue!
        if (State.Revision > 0)
        {
            const double Now = ServerClock();
            const double ModeElapsed = (State.HeavyPierceEndServerTime > 0.)
                ? (Now - (State.HeavyPierceEndServerTime - static_cast<double>(HK416HeavyHydraulic::HeavyPierceDuration)))
                : 99.0;
            if (State.LastTransitionCue != 1 || ModeElapsed > 1.0)
                PresentedRevision = State.Revision;
        }
    }
    HandleStateTransitionCues();
    NotifyStatusTilesIfChanged(true);
    WakePresentationTick();
}

void UHK416HeavyHydraulicComponent::HandleStateTransitionCues()
{
    if (IsDedicatedServerComp(this) || PresentedRevision == State.Revision)
        return;
    PresentedRevision = State.Revision;

    auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
    if (!Char)
        return;

    const bool bSkipLocalPredictedCue = Char->IsLocallyControlled() && bLocalPredictedCuePlayed;
    bLocalPredictedCuePlayed = false;

    if (State.LastTransitionCue == 1)
    {
        if (!bSkipLocalPredictedCue)
        {
            if (!SoundHeavyModeCue)
                SoundHeavyModeCue = LoadObject<USoundBase>(nullptr, HK416HeavyHydraulic::HeavyModeCueSoundPath);
            if (SoundHeavyModeCue)
            {
                if (Char->IsLocallyControlled())
                    UGameplayStatics::PlaySound2D(this, SoundHeavyModeCue, 0.92f, 0.76f);
                else
                    UGameplayStatics::PlaySoundAtLocation(this, SoundHeavyModeCue, Char->GetActorLocation(), 0.80f, 0.76f, 0.f, GetOrCreate3DAttenuation());
            }
            PistonStrokeCM = 1.65f;
            ShotHeatKick = 1.0f;
        }
    }
}

void UHK416HeavyHydraulicComponent::NotifyHeavyPierceEnemyHit(const FVector& ImpactPoint, bool bLocalShooter)
{
    auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
    if (!Char)
        return;

    if (!IsDedicatedServerComp(this) && bLocalShooter)
    {
        const double Now = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.;
        if (Now - LastMeleeHitAudioAt >= 0.032)
        {
            LastMeleeHitAudioAt = Now;
            if (!SoundMeleeHit)
                SoundMeleeHit = LoadObject<USoundBase>(nullptr, HK416HeavyHydraulic::MeleeHitSoundPath);
            if (SoundMeleeHit)
                UGameplayStatics::PlaySound2D(this, SoundMeleeHit, 1.15f, FMath::FRandRange(0.86f, 0.94f));
        }
    }

    if (Char->HasAuthority() && GetNetMode() != NM_Standalone)
        MulticastPlayHeavyPierceImpact(FVector_NetQuantize(ImpactPoint));
}

void UHK416HeavyHydraulicComponent::MulticastPlayHeavyPierceImpact_Implementation(const FVector_NetQuantize& ImpactPoint)
{
    if (IsDedicatedServerComp(this))
        return;
    const auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
    if (Char && Char->IsLocallyControlled())
        return;
    if (!SoundMeleeHit)
        SoundMeleeHit = LoadObject<USoundBase>(nullptr, HK416HeavyHydraulic::MeleeHitSoundPath);
    if (SoundMeleeHit)
        UGameplayStatics::PlaySoundAtLocation(this, SoundMeleeHit, FVector(ImpactPoint), 1.05f, FMath::FRandRange(0.86f, 0.94f), 0.f, GetOrCreate3DAttenuation());
}

void UHK416HeavyHydraulicComponent::SpawnHeavyPierceBeam(const FVector& Start, const FVector& End, float InitialAge, bool bFirstPersonOrigin)
{
    if (IsDedicatedServerComp(this))
        return;
    auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
    if (!Char || !Char->GetWorld())
        return;

    const FVector Delta = End - Start;
    const float DistCM = Delta.Size();
    if (DistCM < 12.f)
        return;

    const float ClampedDistCM = FMath::Min(DistCM, 18000.f);
    const FVector Dir = Delta / DistCM;
    const FVector ClampedEnd = Start + Dir * ClampedDistCM;

    if (!CachedBeamMesh)
        CachedBeamMesh = LoadObject<UStaticMesh>(nullptr, HK416HeavyHydraulic::BeamMeshPath);
    if (!CachedBeamMat)
        CachedBeamMat = LoadObject<UMaterialInterface>(nullptr, HK416HeavyHydraulic::BeamMatPath);
    if (!CachedBeamMesh)
        return;

    if (BeamPool.Num() < BeamPoolSize)
        BeamPool.SetNum(BeamPoolSize);

    const int32 SlotIdx = NextBeamSlot++ % BeamPoolSize;
    FHK416HeavyBeamSlot& Slot = BeamPool[SlotIdx];

    if (!IsValid(Slot.Mesh))
    {
        const FName CompName(*FString::Printf(TEXT("HK416HeavyPierceBeam_%d"), SlotIdx));
        Slot.Mesh = NewObject<UStaticMeshComponent>(Char, CompName);
        Slot.Mesh->ComponentTags.Add(TagTransientFX);
        Slot.Mesh->SetStaticMesh(CachedBeamMesh);
        Slot.Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Slot.Mesh->SetCastShadow(false);
        Slot.Mesh->bReceivesDecals = false;
        Slot.Mesh->bVisibleInRayTracing = false;
        Slot.Mesh->bAffectDynamicIndirectLighting = false;
        Slot.Mesh->bAffectDistanceFieldLighting = false;
        Slot.Mesh->SetCullDistance(9500.f);
        Slot.Mesh->SetUsingAbsoluteLocation(true);
        Slot.Mesh->SetUsingAbsoluteRotation(true);
        Slot.Mesh->SetUsingAbsoluteScale(true);
        Slot.Mesh->SetupAttachment(Char->GetRootComponent());
        Slot.Mesh->RegisterComponent();

        UMaterialInterface* Mat = CachedBeamMat ? CachedBeamMat.Get() : Slot.Mesh->GetMaterial(0);
        if (Mat)
            Slot.MID = Slot.Mesh->CreateDynamicMaterialInstance(0, Mat);
    }

    if (!IsValid(Slot.ImpactLight))
    {
        const FName LightName(*FString::Printf(TEXT("HK416HeavyBeamImpactLight_%d"), SlotIdx));
        Slot.ImpactLight = NewObject<UPointLightComponent>(Char, LightName);
        Slot.ImpactLight->SetCastShadows(false);
        Slot.ImpactLight->bAffectTranslucentLighting = false;
        Slot.ImpactLight->SetAffectGlobalIllumination(false);
        Slot.ImpactLight->SetAffectReflection(false);
        Slot.ImpactLight->SetVolumetricScatteringIntensity(0.f);
        Slot.ImpactLight->SetIntensityUnits(ELightUnits::Lumens);
        Slot.ImpactLight->SetLightColor(FLinearColor(1.0f, 0.42f, 0.08f));
        Slot.ImpactLight->SetAttenuationRadius(230.f);
        Slot.ImpactLight->SetSourceRadius(5.0f);
        Slot.ImpactLight->MaxDrawDistance = 4500.f;
        Slot.ImpactLight->MaxDistanceFadeRange = 800.f;
        Slot.ImpactLight->SetIntensity(0.f);
        Slot.ImpactLight->SetUsingAbsoluteLocation(true);
        Slot.ImpactLight->SetVisibility(false);
        Slot.ImpactLight->SetupAttachment(Char->GetRootComponent());
        Slot.ImpactLight->RegisterComponent();
    }

    const float StkAlpha = static_cast<float>(StabilizeStacks()) / static_cast<float>(HK416HeavyHydraulic::MaxStabilizeStacks);
    Slot.bActive = true;
    Slot.bFirstPersonOrigin = bFirstPersonOrigin;
    Slot.Age = FMath::Max(0.f, InitialAge);
    Slot.LengthM = FMath::Max(0.25f, ClampedDistCM * 0.01f);
    Slot.StackAlpha = StkAlpha;

    // Sleek high-kinetic molten armor-piercing tracer profile (slightly tighter in 1P ADS to keep optic clear)
    const float RadiusScale = bFirstPersonOrigin
        ? FMath::Lerp(0.92f, 1.14f, StkAlpha)
        : FMath::Lerp(1.04f, 1.30f, StkAlpha);
    const FQuat BeamRot = FRotationMatrix::MakeFromX(Dir).ToQuat();
    Slot.Mesh->SetWorldLocationAndRotation(Start, BeamRot);
    Slot.Mesh->SetWorldScale3D(FVector(Slot.LengthM, RadiusScale, RadiusScale));
    Slot.Mesh->SetVisibility(true);

    const float AdsAlpha = (bFirstPersonOrigin && Char->IsLocallyControlled())
        ? FMath::Clamp(Char->GetWeaponADSFactor(), 0.f, 1.f)
        : 0.f;
    if (IsValid(Slot.MID))
    {
        Slot.MID->SetScalarParameterValue(ParamTrailAge, Slot.Age);
        Slot.MID->SetScalarParameterValue(ParamTrailLengthM, Slot.LengthM);
        Slot.MID->SetScalarParameterValue(ParamStackAlpha, Slot.StackAlpha);
        Slot.MID->SetScalarParameterValue(ParamAdsDim, bFirstPersonOrigin ? FMath::Lerp(1.0f, 0.72f, AdsAlpha) : 1.0f);
    }

    if (IsValid(Slot.ImpactLight))
    {
        const FVector LightPos = ClampedEnd - Dir * FMath::Min(14.f, ClampedDistCM * 0.25f);
        Slot.ImpactLight->SetWorldLocation(LightPos);
        const float Flash = FMath::Exp(-Slot.Age * 14.f) * 140.f;
        Slot.ImpactLight->SetIntensity(Flash);
        Slot.ImpactLight->SetVisibility(Flash > 0.5f);
    }

    WakePresentationTick();
}

void UHK416HeavyHydraulicComponent::UpdateBeams(float DeltaTime, float AdsAlpha)
{
    for (FHK416HeavyBeamSlot& Slot : BeamPool)
    {
        if (!Slot.bActive)
            continue;
        Slot.Age += DeltaTime;
        if (Slot.Age >= HK416HeavyHydraulic::BeamTrailTotalDuration || !IsValid(Slot.Mesh))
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
            const float Flash = FMath::Exp(-Slot.Age * 14.f) * 140.f;
            Slot.ImpactLight->SetIntensity(Flash);
            Slot.ImpactLight->SetVisibility(Flash > 0.5f);
        }
    }
}

void UHK416HeavyHydraulicComponent::HideAllBeams()
{
    for (FHK416HeavyBeamSlot& Slot : BeamPool)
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

bool UHK416HeavyHydraulicComponent::HasActiveBeams() const
{
    for (const FHK416HeavyBeamSlot& Slot : BeamPool)
        if (Slot.bActive)
            return true;
    return false;
}

void UHK416HeavyHydraulicComponent::TickAuthorityState(double Now)
{
    auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
    if (!Char || !Char->HasAuthority())
        return;

    bool bDirty = false;

    // 1) Expire 15s Heavy Pierce Mode -> start 15s Cooldown & resume frozen hydraulic stabilize decay!
    if (State.HeavyPierceEndServerTime > 0. && Now >= State.HeavyPierceEndServerTime)
    {
        State.HeavyPierceEndServerTime = 0.;
        State.CooldownEndServerTime = NoAbilityCooldown() ? 0. : (Now + HK416HeavyHydraulic::HeavyPierceCooldown);
        State.LastTransitionCue = 2;
        if (State.StabilizeStacks > 0)
        {
            const float ResumeSec = State.FrozenDecayRemaining > 0.f
                ? FMath::Clamp(State.FrozenDecayRemaining, 0.25f, HK416HeavyHydraulic::StabilizeDecaySeconds)
                : HK416HeavyHydraulic::StabilizeDecaySeconds;
            State.StabilizeDecayAtServerTime = Now + static_cast<double>(ResumeSec);
        }
        bDirty = true;
    }

    // 2) Stack-by-stack decay every 5s when NOT in Heavy Pierce Mode
    if (State.HeavyPierceEndServerTime <= Now && State.StabilizeStacks > 0
        && State.StabilizeDecayAtServerTime > 0. && Now >= State.StabilizeDecayAtServerTime)
    {
        const double Overdue = Now - State.StabilizeDecayAtServerTime;
        const int32 Drop = 1 + FMath::FloorToInt(static_cast<float>(Overdue / HK416HeavyHydraulic::StabilizeDecaySeconds));
        State.StabilizeStacks = FMath::Max(0, State.StabilizeStacks - Drop);
        if (State.StabilizeStacks > 0)
            State.StabilizeDecayAtServerTime += static_cast<double>(Drop) * HK416HeavyHydraulic::StabilizeDecaySeconds;
        else
        {
            State.StabilizeDecayAtServerTime = 0.;
            State.FrozenDecayRemaining = 0.f;
            State.ConsecutiveShots = 0;
        }
        bDirty = true;
    }

    if (bDirty)
    {
        ++State.Revision;
        Char->ForceNetUpdate();
        NotifyStatusTilesIfChanged();
    }
}

void UHK416HeavyHydraulicComponent::NotifyStatusTilesIfChanged(bool bForce)
{
    if (IsDedicatedServerComp(this))
        return;
    auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
    if (!Char || !Char->IsLocallyControlled())
        return;

    const int32 CurStacks = StabilizeStacks();
    const bool bCurPierce = IsHeavyPierceActive();
    if (bForce || CurStacks != LastNotifiedStacks || bCurPierce != bLastNotifiedPierce)
    {
        LastNotifiedStacks = CurStacks;
        bLastNotifiedPierce = bCurPierce;
        UStatusEffectsComponent::Notify(Char);
    }
}

void UHK416HeavyHydraulicComponent::WakePresentationTick()
{
    if (IsDedicatedServerComp(this))
        return;
    SetComponentTickEnabled(true);
}

void UHK416HeavyHydraulicComponent::NotifyWorldWeaponChanged()
{
    if (IsDedicatedServerComp(this))
        return;
    bWorldMeshesDirty = true;
    RefreshCachedWorldMeshes();
    WakePresentationTick();
}

void UHK416HeavyHydraulicComponent::RefreshCachedWorldMeshes()
{
    CachedWorldMeshes.Reset();
    bWorldMeshesDirty = false;
    auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
    if (!Char)
        return;

    TInlineComponentArray<USkeletalMeshComponent*> Skels(Char);
    for (USkeletalMeshComponent* Skel : Skels)
    {
        if (Skel && Skel != Char->AKMViewmodel && HK416HeavyHydraulic::InstalledOn(Skel))
            CachedWorldMeshes.Add(Skel);
    }
}

void UHK416HeavyHydraulicComponent::PushParametersToMesh(USkeletalMeshComponent* Mesh, FHK416HeavyHydraulicMIDCache& Cache,
                                                         float HeatGlow, float PierceMode, float AdsDim, float InPistonStrokeCM)
{
    if (!IsValid(Mesh) || !HK416HeavyHydraulic::InstalledOn(Mesh))
        return;

    if (Cache.Mesh.Get() != Mesh)
    {
        Cache = FHK416HeavyHydraulicMIDCache();
        Cache.Mesh = Mesh;
        Cache.PistonSlotIdx = FindSlotIndexByName(Mesh, SlotHydraulicPistons);
        Cache.ThermalBarrelSlotIdx = FindSlotIndexByName(Mesh, SlotThermalBarrel);
        Cache.ThermalCoreSlotIdx = FindSlotIndexByName(Mesh, SlotThermalCore);
    }

    const FVector BoreFwd = ResolveBoreForwardWorld(Mesh);
    const FVector PistonOffset = -BoreFwd * InPistonStrokeCM;

    if (auto* PMid = EnsureCachedSlotMID(Mesh, Cache.PistonSlotIdx, Cache.PistonMID))
    {
        if (!PistonOffset.Equals(Cache.LastPistonOffset, 0.005f))
        {
            PMid->SetVectorParameterValue(ParamPistonWorldOffset, FLinearColor(PistonOffset.X, PistonOffset.Y, PistonOffset.Z, 0.f));
            Cache.LastPistonOffset = PistonOffset;
        }
    }

    const bool bHeatDirty = FMath::Abs(HeatGlow - Cache.LastHeatGlow) > 0.006f
        || FMath::Abs(PierceMode - Cache.LastPierceMode) > 0.01f
        || FMath::Abs(AdsDim - Cache.LastAdsDim) > 0.015f
        || !IsValid(Cache.ThermalBarrelMID) || !IsValid(Cache.ThermalCoreMID);

    if (bHeatDirty)
    {
        if (auto* BMid = EnsureCachedSlotMID(Mesh, Cache.ThermalBarrelSlotIdx, Cache.ThermalBarrelMID))
        {
            BMid->SetScalarParameterValue(ParamHeatGlow, HeatGlow);
            BMid->SetScalarParameterValue(ParamPierceMode, PierceMode);
            BMid->SetScalarParameterValue(ParamAdsDim, AdsDim);
        }
        if (auto* CMid = EnsureCachedSlotMID(Mesh, Cache.ThermalCoreSlotIdx, Cache.ThermalCoreMID))
        {
            CMid->SetScalarParameterValue(ParamHeatGlow, HeatGlow);
            CMid->SetScalarParameterValue(ParamPierceMode, PierceMode);
            CMid->SetScalarParameterValue(ParamAdsDim, AdsDim);
        }
        Cache.LastHeatGlow = HeatGlow;
        Cache.LastPierceMode = PierceMode;
        Cache.LastAdsDim = AdsDim;
    }
}

void UHK416HeavyHydraulicComponent::TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction)
{
    Super::TickComponent(DeltaTime, TickType, ThisTickFunction);

    auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
    if (!Char || !Char->GetWorld())
    {
        SetComponentTickEnabled(false);
        return;
    }
    if (const auto* Health = Char->FindComponentByClass<UFPSCombatHealthComponent>(); Health && Health->IsDead())
    {
        HandleOwnerDeath();
        return;
    }

    const double Now = ServerClock();
    if (Char->HasAuthority())
        TickAuthorityState(Now);

    if (IsDedicatedServerComp(this))
    {
        const bool bNeedAuthTick = State.HeavyPierceEndServerTime > Now || State.StabilizeStacks > 0;
        if (!bNeedAuthTick)
            SetComponentTickEnabled(false);
        return;
    }

    // Expire unconfirmed local prediction cleanly
    if (LocalPredictedPendingUntil > 0. && Now >= LocalPredictedPendingUntil)
    {
        LocalPredictedPierceUntil = 0.;
        LocalPredictedPendingUntil = 0.;
    }

    NotifyStatusTilesIfChanged();

    const float WorldTime = Char->GetWorld()->GetTimeSeconds();
    if (bWorldMeshesDirty || WorldTime >= NextWorldMeshScanTime)
    {
        RefreshCachedWorldMeshes();
        NextWorldMeshScanTime = WorldTime + 1.5f;
    }

    const bool bPierce = IsHeavyPierceActive();
    const float StackNorm = static_cast<float>(StabilizeStacks()) / static_cast<float>(HK416HeavyHydraulic::MaxStabilizeStacks);
    ShotHeatKick = FMath::Max(0.f, ShotHeatKick - DeltaTime * 1.45f);
    const float TargetHeat = FMath::Clamp(FMath::Max(StackNorm * 0.85f, bPierce ? 1.0f : 0.f) + ShotHeatKick * 0.25f, 0.f, 1.f);
    CurrentHeatGlow = FMath::FInterpTo(CurrentHeatGlow, TargetHeat, DeltaTime, bPierce ? 8.0f : 4.5f);

    // Damped hydraulic return stroke (primed -0.45cm tension in Heavy Pierce Mode, snappy slam-back on shot!)
    const float RestStroke = bPierce ? 0.45f : 0.0f;
    const float Stiffness = bPierce ? 105.f : 150.f;
    const float Damping = bPierce ? 16.f : 21.f;
    const float Accel = (RestStroke - PistonStrokeCM) * Stiffness - PistonVelocity * Damping;
    PistonVelocity += Accel * DeltaTime;
    PistonStrokeCM = FMath::Clamp(PistonStrokeCM + PistonVelocity * DeltaTime, 0.f, 2.05f);
    if (FMath::Abs(PistonStrokeCM - RestStroke) < 0.008f && FMath::Abs(PistonVelocity) < 0.05f)
    {
        PistonStrokeCM = RestStroke;
        PistonVelocity = 0.f;
    }

    const float PierceParam = bPierce ? 1.0f : 0.0f;
    const float AdsAlpha = Char->IsLocallyControlled() ? FMath::Clamp(Char->GetWeaponADSFactor(), 0.f, 1.f) : 0.f;
    const float AdsDim1P = FMath::Lerp(1.0f, 0.62f, AdsAlpha);

    bool bAnyVisual = false;
    if (Char->IsLocallyControlled() && Char->bInventoryWeaponReady && HK416HeavyHydraulic::InstalledOn(Char->AKMViewmodel))
    {
        PushParametersToMesh(Char->AKMViewmodel, FirstPersonCache, CurrentHeatGlow, PierceParam, AdsDim1P, PistonStrokeCM);
        bAnyVisual = true;
    }

    if (ThirdPersonCaches.Num() != CachedWorldMeshes.Num())
        ThirdPersonCaches.SetNum(CachedWorldMeshes.Num());
    for (int32 i = 0; i < CachedWorldMeshes.Num(); ++i)
    {
        USkeletalMeshComponent* WM = CachedWorldMeshes[i].Get();
        if (IsValid(WM) && HK416HeavyHydraulic::InstalledOn(WM))
        {
            PushParametersToMesh(WM, ThirdPersonCaches[i], CurrentHeatGlow, PierceParam, 1.0f, PistonStrokeCM);
            bAnyVisual = true;
        }
    }

    UpdateBeams(DeltaTime, AdsAlpha);

    const bool bNeedAuthTick = Char->HasAuthority() && (State.HeavyPierceEndServerTime > Now || State.StabilizeStacks > 0);
    const bool bTransient = bPierce || CurrentHeatGlow > 0.005f || ShotHeatKick > 0.005f
        || PistonStrokeCM > 0.005f || FMath::Abs(PistonVelocity) > 0.05f || HasActiveBeams();
    if (!bNeedAuthTick && !bTransient && !(bAnyVisual && (bPierce || StabilizeStacks() > 0)))
        SetComponentTickEnabled(false);
}

void UHK416HeavyHydraulicComponent::HandleOwnerDeath()
{
    auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
    LocalPredictedPierceUntil = 0.;
    LocalPredictedPendingUntil = 0.;
    bLocalPredictedCuePlayed = false;
    CurrentHeatGlow = 0.f;
    ShotHeatKick = 0.f;
    PistonStrokeCM = 0.f;
    PistonVelocity = 0.f;

    if (Char && Char->HasAuthority())
    {
        const bool bChanged = State.StabilizeStacks != 0 || State.HeavyPierceEndServerTime > 0. || State.CooldownEndServerTime > 0.;
        State.StabilizeStacks = 0;
        State.ConsecutiveShots = 0;
        State.StabilizeDecayAtServerTime = 0.;
        State.FrozenDecayRemaining = 0.f;
        State.HeavyPierceEndServerTime = 0.;
        State.CooldownEndServerTime = 0.;
        State.LastTransitionCue = 0;
        if (bChanged)
        {
            ++State.Revision;
            Char->ForceNetUpdate();
        }
    }

    HideAllBeams();
    FirstPersonCache = FHK416HeavyHydraulicMIDCache();
    ThirdPersonCaches.Reset();
    CachedWorldMeshes.Reset();
    NotifyStatusTilesIfChanged(true);
    SetComponentTickEnabled(false);
}

void UHK416HeavyHydraulicComponent::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
    HideAllBeams();
    Super::EndPlay(EndPlayReason);
}

// Static accessors
const UHK416HeavyHydraulicComponent* UHK416HeavyHydraulicComponent::From(const UColdSteelStatusModel* Model)
{
    const AActor* Pawn = Model ? Model->RuntimePawn() : nullptr;
    return Pawn ? Pawn->FindComponentByClass<UHK416HeavyHydraulicComponent>() : nullptr;
}

const UHK416HeavyHydraulicComponent* UHK416HeavyHydraulicComponent::FromActor(const AActor* Actor)
{
    return Actor ? Actor->FindComponentByClass<UHK416HeavyHydraulicComponent>() : nullptr;
}

bool UHK416HeavyHydraulicComponent::IsHeavyPierceActiveFor(const AActor* Actor)
{
    const auto* Comp = FromActor(Actor);
    return Comp && Comp->IsHeavyPierceActive();
}

float UHK416HeavyHydraulicComponent::RecoilMultiplierFor(const AActor* Actor)
{
    const auto* Comp = FromActor(Actor);
    return Comp ? Comp->RecoilMultiplier() : 1.f;
}

float UHK416HeavyHydraulicComponent::ArmorPenetrationBonusFor(const AActor* Actor)
{
    const auto* Comp = FromActor(Actor);
    return Comp ? Comp->ArmorPenetrationBonus() : 0.f;
}
