#include "HK416SilentHunterPulseComponent.h"
#include "HK416SilentHunter.h"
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
#include "Components/MeshComponent.h"
#include "Components/PrimitiveComponent.h"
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
    const FName SlotSilentHunterEmissive(TEXT("M_HK416_SilentHunter_Emissive"));
    const FName ParamShotWavePos(TEXT("ShotWavePos"));
    const FName ParamShotSurge(TEXT("ShotSurge"));
    const FName ParamAdsDim(TEXT("AdsDim"));
    const FName ParamHunterGlowState(TEXT("HunterGlowState"));
    const FName ParamCloakAmount(TEXT("CloakAmount"));
    const FName ParamCenterOpacity(TEXT("CenterOpacity"));
    const FName ParamRimOpacity(TEXT("RimOpacity"));
    const FName ParamJellyIOR(TEXT("JellyIOR"));
    const FName TagTransientFX(TEXT("WeaponTransientFX"));

    constexpr float CloakFadeSeconds = 0.32f;

    int32 FindPulseSlotIndex(const USkeletalMeshComponent* Mesh)
    {
        const USkeletalMesh* Skel = Mesh ? Mesh->GetSkeletalMeshAsset() : nullptr;
        if (!Skel)
            return INDEX_NONE;
        const TArray<FSkeletalMaterial>& Mats = Skel->GetMaterials();
        for (int32 i = 0; i < Mats.Num(); ++i)
        {
            if (Mats[i].MaterialSlotName == SlotSilentHunterEmissive)
                return i;
        }
        return INDEX_NONE;
    }

    bool IsDedicatedServerComponent(const UActorComponent* Comp)
    {
        return !Comp || Comp->GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer();
    }

    bool IsGroomPrimitive(const UPrimitiveComponent* Comp)
    {
        if (!Comp)
            return false;
        const FString ClassName = Comp->GetClass()->GetName();
        return ClassName.Contains(TEXT("Groom"));
    }

    bool ShouldSkipCloakMesh(const UMeshComponent* Mesh)
    {
        if (!IsValid(Mesh) || !Mesh->IsRegistered())
            return true;
        if (Mesh->ComponentHasTag(TagTransientFX))
            return true;
        if (Mesh->GetNumMaterials() <= 0)
            return true;
        // Skip hidden shadow-only helper proxies, widgets, and non-visual debug meshes
        const FString Name = Mesh->GetName();
        if (Name.Contains(TEXT("CloakShadow")) || Name.Contains(TEXT("Collision")) || Name.Contains(TEXT("Debug")))
            return true;
        const FString ClassName = Mesh->GetClass()->GetName();
        if (ClassName.Contains(TEXT("Groom")) || ClassName.Contains(TEXT("Niagara"))
            || ClassName.Contains(TEXT("Widget")) || ClassName.Contains(TEXT("TextRender"))
            || ClassName.Contains(TEXT("InstancedStaticMesh")))
            return true;
        return false;
    }

    bool IsFirstPersonMesh(const UMeshComponent* Mesh, const AFPSGAMECharacter* Char)
    {
        if (!Mesh)
            return false;
        if (Mesh->FirstPersonPrimitiveType == EFirstPersonPrimitiveType::FirstPerson || Mesh->bOnlyOwnerSee)
            return true;
        if (Char && Char->AKMViewmodel)
        {
            for (const USceneComponent* Walk = Mesh; Walk; Walk = Walk->GetAttachParent())
            {
                if (Walk == Char->AKMViewmodel)
                    return true;
            }
        }
        return false;
    }
}

UHK416SilentHunterPulseComponent::UHK416SilentHunterPulseComponent()
{
    SetIsReplicatedByDefault(true);
    PrimaryComponentTick.bCanEverTick = true;
    PrimaryComponentTick.bStartWithTickEnabled = false;
    PrimaryComponentTick.TickGroup = TG_PostUpdateWork;
}

void UHK416SilentHunterPulseComponent::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
    Super::GetLifetimeReplicatedProps(OutLifetimeProps);
    DOREPLIFETIME(UHK416SilentHunterPulseComponent, State);
}

double UHK416SilentHunterPulseComponent::ServerClock() const
{
    const UWorld* W = GetWorld();
    const AGameStateBase* GS = W ? W->GetGameState() : nullptr;
    return GS ? GS->GetServerWorldTimeSeconds() : (W ? W->GetTimeSeconds() : 0.);
}

const UColdSteelStatusModel* UHK416SilentHunterPulseComponent::ResolveModel() const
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

bool UHK416SilentHunterPulseComponent::NoAbilityCooldown() const
{
    const UColdSteelStatusModel* Model = ResolveModel();
    return Model && Model->HasNoAbilityCooldown();
}

bool UHK416SilentHunterPulseComponent::IsEquippedOnAuthority(FString* OutInstance) const
{
    const auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
    if (!Char)
        return false;
    if (const auto* Health = Char->FindComponentByClass<UFPSCombatHealthComponent>(); Health && Health->IsDead())
        return false;
    const UColdSteelStatusModel* AuthModel = ColdSteelAuthority::ForPawn(Char);
    if (!AuthModel)
        AuthModel = Char->GetNetShadowProfile();
    if (!AuthModel)
        AuthModel = Profile.Get();
    if (!AuthModel || AuthModel->ActiveProductionTool())
        return false;
    const FColdSteelItem* Item = AuthModel->ActiveFirearm();
    const UGunsmithSystem* Gunsmith = Char->GetGameInstance()
        ? Char->GetGameInstance()->GetSubsystem<UGunsmithSystem>() : nullptr;
    if (!Item || !HK416SilentHunter::InstalledOnItem(*Item, Gunsmith))
        return false;
    if (OutInstance)
        *OutInstance = Item->InstanceId;
    return true;
}

bool UHK416SilentHunterPulseComponent::IsWeaponActiveForG() const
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
        return Item && HK416SilentHunter::InstalledOnItem(*Item, Gunsmith);
    }
    return bLocalEquipped || State.bEquipped;
}

bool UHK416SilentHunterPulseComponent::CanActivateHunter() const
{
    const auto* Player = Cast<AFPSGAMECharacter>(GetOwner());
    if (!Player || !IsWeaponActiveForG())
        return false;
    if (const auto* Health = Player->FindComponentByClass<UFPSCombatHealthComponent>(); Health && Health->IsDead())
        return false;
    if (UBoundCongregateCaptureComponent::IsCaptured(Player) || Player->IsTraversing() || Player->IsLeftHandHeldForCast())
        return false;
    if (const auto* PC = Cast<APlayerController>(Player->GetController()))
    {
        if (PC->IsLocalController() && AFPSGAMEPlayerController::BlocksOngoingActions(PC))
            return false;
        if (const auto* Build = PC->FindComponentByClass<UVoxelBuildComponent>(); Build && Build->IsBuilding())
            return false;
    }
    if (IsStealthed())
        return false;
    if (!NoAbilityCooldown() && IsCooldownActive())
        return false;
    return AvailableCharges() > 0;
}

void UHK416SilentHunterPulseComponent::Configure(const UColdSteelStatusModel* InProfile)
{
    Profile = InProfile;
    const FColdSteelItem* Item = InProfile && !InProfile->ActiveProductionTool() ? InProfile->ActiveFirearm() : nullptr;
    const UGunsmithSystem* Gunsmith = InProfile && InProfile->GetGameInstance()
        ? InProfile->GetGameInstance()->GetSubsystem<UGunsmithSystem>() : nullptr;

    const bool bNowEquipped = Item && HK416SilentHunter::InstalledOnItem(*Item, Gunsmith);
    const FString NowInstance = bNowEquipped ? Item->InstanceId : FString();

    if (GetOwner() && GetOwner()->HasAuthority())
    {
        bool bDirty = false;
        if (State.bEquipped != bNowEquipped)
        {
            State.bEquipped = bNowEquipped;
            bDirty = true;
        }
        if (State.EquippedInstance != NowInstance)
        {
            State.EquippedInstance = NowInstance;
            bDirty = true;
        }

        if (bNowEquipped)
        {
            // Switching to a different Silent Hunter rifle instance resets stored charges
            // (cannot transfer stacks across rifles), while preserving any running 5s CD.
            if (!State.ChargeOwnerInstance.IsEmpty() && State.ChargeOwnerInstance != NowInstance)
            {
                State.Charges = 0;
                State.ChargeOwnerInstance = NowInstance;
                bDirty = true;
            }
            else if (State.ChargeOwnerInstance.IsEmpty())
            {
                State.ChargeOwnerInstance = NowInstance;
                bDirty = true;
            }
        }
        else if (!State.ChargeOwnerInstance.IsEmpty() && InProfile)
        {
            // Keep stored charges while the player temporarily switches to another weapon/tool,
            // as long as the Silent Hunter rifle is still owned with the Silent Hunter body installed.
            const FColdSteelItem* Kept = InProfile->FindItem(State.ChargeOwnerInstance);
            const bool bStillOwnsMod = Kept && HK416SilentHunter::InstalledOnItem(*Kept, Gunsmith);
            if (!bStillOwnsMod)
            {
                State.Charges = 0;
                State.ChargeOwnerInstance.Reset();
                bDirty = true;
            }
        }

        if (bDirty)
        {
            ++State.Revision;
            GetOwner()->ForceNetUpdate();
        }
    }

    if (bNowEquipped != bLocalEquipped)
    {
        bLocalEquipped = bNowEquipped;
        ShotWavePos = -1.f;
        ShotSurge = 0.f;
        FirstPersonCache = FHK416PulseMIDCache();
        ThirdPersonCaches.Reset();
        CachedWorldMeshes.Reset();
        bWorldMeshesDirty = true;
    }

    const double Now = ServerClock();
    if (IsDedicatedServerComponent(this))
    {
        const bool bAuthorityTimerRunning = State.StealthEndServerTime > Now
            || State.CooldownEndServerTime > Now
            || State.EmergenceEndServerTime > Now;
        SetComponentTickInterval(0.05f);
        SetComponentTickEnabled(bAuthorityTimerRunning);
        return;
    }

    if (bCloakVisualsApplied)
        RefreshCloakedMeshes();

    const bool bNeedTick = bLocalEquipped || State.bEquipped
        || IsStealthed() || IsCooldownActive() || IsEmergenceActive()
        || bCloakVisualsApplied || ShotSurge > 0.001f || ShotWavePos >= -0.5f;
    SetComponentTickInterval(0.f);
    SetComponentTickEnabled(bNeedTick);
    NotifyStatusTilesIfChanged(false);
}

void UHK416SilentHunterPulseComponent::NotifyKillAuthority(AActor* Victim)
{
    AActor* Owner = GetOwner();
    if (!Owner || !Owner->HasAuthority() || !Victim || Victim == Owner)
        return;
    // Ignore friendly/NPC/ally actors; only real enemies grant Hunter charges.
    if (Victim->ActorHasTag(TEXT("Friendly")) || Victim->ActorHasTag(TEXT("NPC")) || Victim->ActorHasTag(TEXT("PlayerAlly")))
        return;
    if (const auto* Health = Owner->FindComponentByClass<UFPSCombatHealthComponent>(); Health && Health->IsDead())
        return;
    FString HeldInstance;
    if (!IsEquippedOnAuthority(&HeldInstance))
        return;

    if (!State.ChargeOwnerInstance.IsEmpty() && State.ChargeOwnerInstance != HeldInstance)
        State.Charges = 0;
    State.ChargeOwnerInstance = HeldInstance;
    State.EquippedInstance = HeldInstance;
    State.bEquipped = true;

    if (State.Charges >= HK416SilentHunter::MaxHunterCharges)
        return;

    State.Charges = FMath::Clamp(State.Charges + 1, 0, HK416SilentHunter::MaxHunterCharges);
    State.LastTransitionCue = 4; // ChargeGained
    ++State.SlotFlashSerial;
    ++State.Revision;
    Owner->ForceNetUpdate();

    if (!IsDedicatedServerComponent(this))
    {
        bReceivedInitialState = true;
        OnRep_State();
    }
}

void UHK416SilentHunterPulseComponent::Trigger()
{
    AActor* Owner = GetOwner();
    const auto* Pawn = Cast<APawn>(Owner);
    if (!Owner || !Pawn || !Pawn->IsLocallyControlled())
        return;
    if (!CanActivateHunter())
        return;

    if (Owner->HasAuthority())
    {
        ActivateHunterStealthAuthority();
        return;
    }

    // Remote client: instant 0ms local stealth & 5s CD prediction + Reliable server RPC.
    const double Now = ServerClock();
    if (Now < LocalPredictedStealthPendingUntil || (Now - LastClientTriggerRpcAt) < 0.12)
        return;

    LocalPredictedStealthPendingUntil = Now + 0.55;
    LocalPredictedStealthUntil = Now + static_cast<double>(HK416SilentHunter::HunterStealthDuration);
    LocalPredictedCooldownUntil = NoAbilityCooldown()
        ? 0.
        : (Now + static_cast<double>(HK416SilentHunter::HunterCooldownDuration));
    LocalPredictedChargeDelta = -1;
    LocalPredictedBreakUntil = 0.;
    LastClientTriggerRpcAt = Now;

    ApplyCloakVisuals();
    PlayCloakCueSound(HK416SilentHunter::CloakEnterSoundPath, true);
    RefreshCharacterStats();
    NotifyStatusTilesIfChanged(true);
    SetComponentTickInterval(0.f);
    SetComponentTickEnabled(true);

    ServerTriggerHunterStealth();
}

bool UHK416SilentHunterPulseComponent::ActivateHunterStealthAuthority()
{
    AActor* Owner = GetOwner();
    if (!Owner || !Owner->HasAuthority())
        return false;

    const double Now = ServerClock();
    TickAuthorityState(Now);

    FString HeldInstance;
    if (!IsEquippedOnAuthority(&HeldInstance))
        return false;
    if (UBoundCongregateCaptureComponent::IsCaptured(Owner))
        return false;
    if (const auto* Char = Cast<AFPSGAMECharacter>(Owner); Char && (Char->IsTraversing() || Char->IsLeftHandHeldForCast()))
        return false;

    if (const auto* Pawn=Cast<APawn>(Owner))
        if (const auto* PC=Cast<APlayerController>(Pawn->GetController()))
            if (const auto* Build=PC->FindComponentByClass<UVoxelBuildComponent>(); Build && Build->IsBuilding())
                return false;

    // Normalize ownership if another Silent Hunter instance was swapped in before Configure ran.
    if (!State.ChargeOwnerInstance.IsEmpty() && State.ChargeOwnerInstance != HeldInstance)
    {
        State.Charges = 0;
        State.ChargeOwnerInstance = HeldInstance;
    }

    // Cannot re-enter while already in "猎手" stealth, while on 5s CD, or with 0 stored charges.
    if (Now < State.StealthEndServerTime)
        return false;
    if (!NoAbilityCooldown() && Now < State.CooldownEndServerTime)
        return false;
    if (State.Charges <= 0)
        return false;

    State.Charges = FMath::Max(0, State.Charges - 1);
    State.ChargeOwnerInstance = HeldInstance;
    State.EquippedInstance = HeldInstance;
    State.bEquipped = true;
    State.StealthEndServerTime = Now + static_cast<double>(HK416SilentHunter::HunterStealthDuration);
    // 5s cooldown begins IMMEDIATELY upon entering "猎手" stealth!
    // Preserve any active "现身" duration so re-breaking stealth refreshes it to a full 5s cleanly.
    State.CooldownEndServerTime = NoAbilityCooldown()
        ? 0.
        : (Now + static_cast<double>(HK416SilentHunter::HunterCooldownDuration));
    State.LastTransitionCue = 1; // EnterStealth
    ++State.Revision;
    Owner->ForceNetUpdate();

    SetComponentTickInterval(IsDedicatedServerComponent(this) ? 0.05f : 0.f);
    SetComponentTickEnabled(true);

    RefreshCharacterStats();
    if (!IsDedicatedServerComponent(this))
    {
        bReceivedInitialState = true;
        OnRep_State();
    }
    return true;
}

void UHK416SilentHunterPulseComponent::ServerTriggerHunterStealth_Implementation()
{
    if (!ActivateHunterStealthAuthority())
        ClientHunterTriggerRejected();
}

void UHK416SilentHunterPulseComponent::ClientHunterTriggerRejected_Implementation()
{
    LocalPredictedStealthPendingUntil = 0.;
    LocalPredictedStealthUntil = 0.;
    LocalPredictedCooldownUntil = 0.;
    LocalPredictedChargeDelta = 0;
    if (!IsStealthed())
        RestoreCloakVisuals();
    RefreshCharacterStats();
    NotifyStatusTilesIfChanged(true);
}

void UHK416SilentHunterPulseComponent::ReduceCooldown(float Seconds, bool bNotifyReduction)
{
    if (Seconds <= 0.f)
        return;
    const double Now = ServerClock();
    if (GetOwner() && GetOwner()->HasAuthority())
    {
        if (State.CooldownEndServerTime > Now)
        {
            const double NextEnd = FMath::Max(Now, State.CooldownEndServerTime - static_cast<double>(Seconds));
            if (NextEnd < State.CooldownEndServerTime)
            {
                State.CooldownEndServerTime = (NextEnd <= Now) ? 0. : NextEnd;
                if (bNotifyReduction)
                    ++State.SlotFlashSerial;
                ++State.Revision;
                GetOwner()->ForceNetUpdate();
                if (!IsDedicatedServerComponent(this))
                    OnRep_State();
            }
        }
    }
    else if (LocalPredictedCooldownUntil > Now)
    {
        LocalPredictedCooldownUntil = FMath::Max(Now, LocalPredictedCooldownUntil - static_cast<double>(Seconds));
        if (bNotifyReduction)
            ++LocalSlotFlashSerial;
    }
}

void UHK416SilentHunterPulseComponent::BreakHunterStealthAuthority()
{
    AActor* Owner = GetOwner();
    if (!Owner || !Owner->HasAuthority())
        return;

    const double Now = ServerClock();
    if (State.StealthEndServerTime <= 0.)
        return;

    // If the 10s stealth already elapsed naturally on this frame, expire without Emergence.
    if (Now >= State.StealthEndServerTime)
    {
        TickAuthorityState(Now);
        return;
    }

    // Breaking stealth grants / refreshes 5s "现身" (+50% ATK/MATK, +25% Crit Damage).
    // Preserve State.CooldownEndServerTime untouched — the 5s CD started on entering stealth!
    State.StealthEndServerTime = 0.;
    const double RefreshedEmergenceEnd = Now + static_cast<double>(HK416SilentHunter::EmergenceDuration);
    State.EmergenceEndServerTime = FMath::Max(State.EmergenceEndServerTime, RefreshedEmergenceEnd);
    State.LastTransitionCue = 2; // BreakToEmergence
    ++State.Revision;
    bAuthorityLastEmergence = true;
    Owner->ForceNetUpdate();

    SetComponentTickInterval(IsDedicatedServerComponent(this) ? 0.05f : 0.f);
    SetComponentTickEnabled(true);

    RefreshCharacterStats();
    if (!IsDedicatedServerComponent(this))
    {
        bReceivedInitialState = true;
        OnRep_State();
    }
}

void UHK416SilentHunterPulseComponent::NotifyOffensiveAction()
{
    AActor* Owner = GetOwner();
    if (!Owner)
        return;

    if (Owner->HasAuthority())
    {
        if (State.StealthEndServerTime > 0.)
            BreakHunterStealthAuthority();
        return;
    }

    // Owning client: instant 0ms local uncloak & ambush Emergence prediction + Reliable server RPC.
    const auto* Pawn = Cast<APawn>(Owner);
    if (!Pawn || !Pawn->IsLocallyControlled())
        return;
    if (!IsStealthed())
        return;

    const double Now = ServerClock();
    LocalPredictedStealthUntil = 0.;
    LocalPredictedStealthPendingUntil = 0.;
    LocalPredictedBreakUntil = Now + 0.45;
    LocalPredictedEmergenceUntil = Now + static_cast<double>(HK416SilentHunter::EmergenceDuration);

    RestoreCloakVisuals();
    PlayCloakCueSound(HK416SilentHunter::ShadowBreakSoundPath, true);
    RefreshCharacterStats();
    NotifyStatusTilesIfChanged(true);

    if (Now - LastClientBreakRpcAt >= 0.05)
    {
        LastClientBreakRpcAt = Now;
        ServerBreakHunterStealth();
    }
}

void UHK416SilentHunterPulseComponent::ServerBreakHunterStealth_Implementation()
{
    BreakHunterStealthAuthority();
}

void UHK416SilentHunterPulseComponent::OnRep_State()
{
    const double Now = ServerClock();
    // Reconcile any local client prediction against authoritative server state.
    if (State.StealthEndServerTime > Now || State.CooldownEndServerTime > Now)
    {
        LocalPredictedStealthPendingUntil = 0.;
        LocalPredictedStealthUntil = 0.;
        LocalPredictedCooldownUntil = 0.;
        LocalPredictedChargeDelta = 0;
    }
    if (State.StealthEndServerTime <= Now)
    {
        LocalPredictedBreakUntil = 0.;
        if (State.EmergenceEndServerTime > Now)
            LocalPredictedEmergenceUntil = 0.;
    }

    if (!bReceivedInitialState)
    {
        bReceivedInitialState = true;
        // Late-join / re-relevance snapshot: apply active cloak silently without playing stale audio/shot waves!
        if (State.Revision > 0)
        {
            const double StealthElapsed = (State.StealthEndServerTime > 0.)
                ? (Now - (State.StealthEndServerTime - static_cast<double>(HK416SilentHunter::HunterStealthDuration)))
                : 99.0;
            if (State.LastTransitionCue != 1 || StealthElapsed > 1.0)
            {
                PresentedRevision = State.Revision;
                if (IsStealthed() && !IsDedicatedServerComponent(this))
                {
                    CloakBlend = 1.f;
                    ApplyCloakVisuals();
                }
            }
        }
    }

    HandleStateTransitionCues();
    RefreshCharacterStats();
    NotifyStatusTilesIfChanged(true);

    if (!IsDedicatedServerComponent(this))
    {
        const float DesiredGlow = IsStealthed()
            ? HK416SilentHunter::GlowStateStealth
            : (IsHunterReady() ? HK416SilentHunter::GlowStateReady : HK416SilentHunter::GlowStateCooldown);
        const bool bNeedTick = bLocalEquipped || State.bEquipped
            || IsStealthed() || IsCooldownActive() || IsEmergenceActive() || bCloakVisualsApplied
            || ShotSurge > 0.001f || ShotWavePos >= -0.5f
            || FMath::Abs(CurrentHunterGlow - DesiredGlow) > 0.02f;
        SetComponentTickInterval(0.f);
        SetComponentTickEnabled(bNeedTick);
    }
}

bool UHK416SilentHunterPulseComponent::IsStealthed() const
{
    if (const auto* Health = GetOwner() ? GetOwner()->FindComponentByClass<UFPSCombatHealthComponent>() : nullptr; Health && Health->IsDead())
        return false;
    const double Now = ServerClock();
    if (Now < LocalPredictedBreakUntil)
        return false;
    if (Now < LocalPredictedStealthPendingUntil && Now < LocalPredictedStealthUntil)
        return true;
    return State.StealthEndServerTime > Now;
}

bool UHK416SilentHunterPulseComponent::IsEmergenceActive() const
{
    return EmergenceRemainingSeconds() > 0.f;
}

bool UHK416SilentHunterPulseComponent::IsCooldownActive() const
{
    return CooldownRemainingSeconds() > 0.f;
}

bool UHK416SilentHunterPulseComponent::IsHunterReady() const
{
    return !IsStealthed() && (NoAbilityCooldown() || !IsCooldownActive()) && AvailableCharges() > 0;
}

int32 UHK416SilentHunterPulseComponent::AvailableCharges() const
{
    if (const auto* Health = GetOwner() ? GetOwner()->FindComponentByClass<UFPSCombatHealthComponent>() : nullptr; Health && Health->IsDead())
        return 0;
    const double Now = ServerClock();
    const int32 Delta = (Now < LocalPredictedStealthPendingUntil) ? LocalPredictedChargeDelta : 0;
    return FMath::Clamp(State.Charges + Delta, 0, HK416SilentHunter::MaxHunterCharges);
}

int32 UHK416SilentHunterPulseComponent::MaxCharges() const
{
    return HK416SilentHunter::MaxHunterCharges;
}

float UHK416SilentHunterPulseComponent::StealthRemainingSeconds() const
{
    if (!IsStealthed())
        return 0.f;
    const double Now = ServerClock();
    double End = State.StealthEndServerTime;
    if (Now < LocalPredictedStealthPendingUntil)
        End = FMath::Max(End, LocalPredictedStealthUntil);
    return static_cast<float>(FMath::Max(0., End - Now));
}

float UHK416SilentHunterPulseComponent::EmergenceRemainingSeconds() const
{
    if (const auto* Health = GetOwner() ? GetOwner()->FindComponentByClass<UFPSCombatHealthComponent>() : nullptr; Health && Health->IsDead())
        return 0.f;
    const double Now = ServerClock();
    const double End = FMath::Max(State.EmergenceEndServerTime, LocalPredictedEmergenceUntil);
    return End > Now ? static_cast<float>(End - Now) : 0.f;
}

float UHK416SilentHunterPulseComponent::CooldownRemainingSeconds() const
{
    if (const auto* Health = GetOwner() ? GetOwner()->FindComponentByClass<UFPSCombatHealthComponent>() : nullptr; Health && Health->IsDead())
        return 0.f;
    if (NoAbilityCooldown())
        return 0.f;
    const double Now = ServerClock();
    double End = State.CooldownEndServerTime;
    if (Now < LocalPredictedStealthPendingUntil)
        End = FMath::Max(End, LocalPredictedCooldownUntil);
    return End > Now ? static_cast<float>(End - Now) : 0.f;
}

float UHK416SilentHunterPulseComponent::CooldownFraction() const
{
    return HK416SilentHunter::HunterCooldownDuration > 0.f
        ? FMath::Clamp(CooldownRemainingSeconds() / HK416SilentHunter::HunterCooldownDuration, 0.f, 1.f)
        : 0.f;
}

float UHK416SilentHunterPulseComponent::MoveSpeedMultiplier() const
{
    return IsStealthed() ? HK416SilentHunter::HunterMoveSpeedMultiplier : 1.f;
}

float UHK416SilentHunterPulseComponent::AttackMultiplier() const
{
    return IsEmergenceActive() ? HK416SilentHunter::EmergenceAttackMultiplier : 1.f;
}

float UHK416SilentHunterPulseComponent::CritDamageBonus() const
{
    return IsEmergenceActive() ? HK416SilentHunter::EmergenceCritDamageBonus : 0.f;
}

const UHK416SilentHunterPulseComponent* UHK416SilentHunterPulseComponent::From(const UColdSteelStatusModel* Model)
{
    const APawn* Pawn = Model ? Model->RuntimePawn() : nullptr;
    return Pawn ? Pawn->FindComponentByClass<UHK416SilentHunterPulseComponent>() : nullptr;
}

const UHK416SilentHunterPulseComponent* UHK416SilentHunterPulseComponent::FromActor(const AActor* Actor)
{
    return Actor ? Actor->FindComponentByClass<UHK416SilentHunterPulseComponent>() : nullptr;
}

bool UHK416SilentHunterPulseComponent::IsStealthedActor(const AActor* Actor)
{
    const auto* Comp = FromActor(Actor);
    return Comp && Comp->IsStealthed();
}

float UHK416SilentHunterPulseComponent::MoveSpeedMultiplierFor(const AActor* Actor)
{
    const auto* Comp = FromActor(Actor);
    return Comp ? Comp->MoveSpeedMultiplier() : 1.f;
}

float UHK416SilentHunterPulseComponent::AttackMultiplierFor(const UColdSteelStatusModel* Model)
{
    const auto* Comp = From(Model);
    return Comp ? Comp->AttackMultiplier() : 1.f;
}

float UHK416SilentHunterPulseComponent::CritDamageBonusFor(const AActor* Actor)
{
    const auto* Comp = FromActor(Actor);
    return Comp ? Comp->CritDamageBonus() : 0.f;
}

void UHK416SilentHunterPulseComponent::NotifyOffensiveActionForActor(AActor* Actor)
{
    if (!Actor)
        return;
    if (auto* Comp = Actor->FindComponentByClass<UHK416SilentHunterPulseComponent>())
        Comp->NotifyOffensiveAction();
}

void UHK416SilentHunterPulseComponent::RefreshCharacterStats()
{
    auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
    if (!Char)
        return;
    // Multiplayer guard: on a remote simulated proxy (!HasAuthority && !IsLocallyControlled),
    // never fall back to GameInstance->GetSubsystem<UColdSteelStatusModel>().
    UColdSteelStatusModel* Model = ColdSteelAuthority::ForPawn(Char);
    if (!Model && Char->HasAuthority())
        Model = Char->GetNetShadowProfile();
    if (!Model && Char->IsLocallyControlled() && Char->GetGameInstance())
        Model = Char->GetGameInstance()->GetSubsystem<UColdSteelStatusModel>();
    if (!Model)
        return;
    Char->ApplyColdSteelProfile(Model);
    if (Char->IsLocallyControlled())
        Model->OnChanged.Broadcast();
}

void UHK416SilentHunterPulseComponent::NotifyStatusTilesIfChanged(bool bForce)
{
    if (IsDedicatedServerComponent(this))
        return;
    const auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
    if (!Char || !Char->IsLocallyControlled())
        return;
    const bool bStealth = IsStealthed();
    const bool bEmergence = IsEmergenceActive();
    if (bForce || bStealth != bLastNotifiedStealth || bEmergence != bLastNotifiedEmergence)
    {
        bLastNotifiedStealth = bStealth;
        bLastNotifiedEmergence = bEmergence;
        UStatusEffectsComponent::Notify(GetOwner());
    }
}

USoundAttenuation* UHK416SilentHunterPulseComponent::GetOrCreate3DAttenuation()
{
    if (!IsValid(Cached3DAttenuation))
    {
        Cached3DAttenuation = NewObject<USoundAttenuation>(this, TEXT("HK416SilentHunter3DAttenuation"));
        Cached3DAttenuation->Attenuation.bAttenuate = true;
        Cached3DAttenuation->Attenuation.bSpatialize = true;
        Cached3DAttenuation->Attenuation.AttenuationShape = EAttenuationShape::Sphere;
        Cached3DAttenuation->Attenuation.AttenuationShapeExtents = FVector(140.f);
        Cached3DAttenuation->Attenuation.FalloffDistance = 2400.f;
    }
    return Cached3DAttenuation;
}

void UHK416SilentHunterPulseComponent::PlayCloakCueSound(const TCHAR* SoundPath, bool bLocal2D)
{
    if (IsDedicatedServerComponent(this) || !GetWorld() || !GetOwner())
        return;
    TObjectPtr<USoundBase>* Slot = nullptr;
    if (FCString::Strcmp(SoundPath, HK416SilentHunter::CloakEnterSoundPath) == 0)
        Slot = &SoundCloakEnter;
    else if (FCString::Strcmp(SoundPath, HK416SilentHunter::CloakExitSoundPath) == 0)
        Slot = &SoundCloakExit;
    else
        Slot = &SoundShadowBreak;

    if (!IsValid(*Slot))
        *Slot = Cast<USoundBase>(StaticLoadObject(USoundBase::StaticClass(), nullptr, SoundPath));
    if (!IsValid(*Slot))
        return;

    if (bLocal2D)
        UGameplayStatics::PlaySound2D(GetWorld(), *Slot, 0.72f);
    else
        UGameplayStatics::PlaySoundAtLocation(GetWorld(), *Slot, GetOwner()->GetActorLocation(), 0.78f, 1.0f, 0.f, GetOrCreate3DAttenuation());
}

void UHK416SilentHunterPulseComponent::HandleStateTransitionCues()
{
    if (IsDedicatedServerComponent(this))
        return;
    if (PresentedRevision == State.Revision)
        return;
    PresentedRevision = State.Revision;

    const auto* Pawn = Cast<APawn>(GetOwner());
    const bool bLocalOwner = Pawn && Pawn->IsLocallyControlled();

    if (State.LastTransitionCue == 1 && IsStealthed())
    {
        // Entered "猎手" optical stealth (skip double cue if owning client predicted locally)
        const bool bAlreadyCloakedLocally = bCloakVisualsApplied && bLocalOwner;
        ApplyCloakVisuals();
        if (!bAlreadyCloakedLocally)
            PlayCloakCueSound(HK416SilentHunter::CloakEnterSoundPath, bLocalOwner);
    }
    else if (State.LastTransitionCue == 2)
    {
        // Broke stealth -> 2s "现身" ambush surge
        const bool bAlreadySnappedLocally = !bCloakVisualsApplied && bLocalOwner;
        RestoreCloakVisuals();
        if (!bAlreadySnappedLocally)
            PlayCloakCueSound(HK416SilentHunter::ShadowBreakSoundPath, bLocalOwner);
        // Brief orange discharge pulse as stealth shatters into ambush
        ShotWavePos = -0.06f;
        ShotSurge = 1.0f;
    }
    else if (State.LastTransitionCue == 3)
    {
        // Natural 10s timeout -> smooth fade out
        PlayCloakCueSound(HK416SilentHunter::CloakExitSoundPath, bLocalOwner);
    }
    else if (State.LastTransitionCue == 4 && !IsStealthed())
    {
        // Stored a new Hunter charge on kill -> crisp orange pulse surge along the rifle
        ShotWavePos = -0.06f;
        ShotSurge = 0.78f;
    }
}

void UHK416SilentHunterPulseComponent::ApplyCloakToMeshComponent(UMeshComponent* Mesh)
{
    if (ShouldSkipCloakMesh(Mesh) || !IsValid(CloakMID_1P) || !IsValid(CloakMID_3P))
        return;

    // Avoid double-recording an already-cloaked mesh
    for (const FHK416CloakedMeshRecord& Existing : CloakedMeshes)
    {
        if (Existing.Comp.Get() == Mesh)
            return;
    }

    const auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
    const bool bFP = IsFirstPersonMesh(Mesh, Char);
    UMaterialInstanceDynamic* TargetMID = bFP ? CloakMID_1P.Get() : CloakMID_3P.Get();

    FHK416CloakedMeshRecord Rec;
    Rec.Comp = Mesh;
    Rec.SavedOverrides = Mesh->OverrideMaterials;
    Rec.bSavedCastShadow = Mesh->CastShadow;
    Rec.bSavedCastHiddenShadow = Mesh->bCastHiddenShadow;
    Rec.bFirstPerson = bFP;

    const auto* SkelComp = Cast<USkeletalMeshComponent>(Mesh);
    const int32 PulseSlot = (SkelComp && HK416SilentHunter::InstalledOn(SkelComp))
        ? FindPulseSlotIndex(SkelComp) : INDEX_NONE;

    const int32 NumMats = Mesh->GetNumMaterials();
    for (int32 Slot = 0; Slot < NumMats; ++Slot)
    {
        // Leave Silent Hunter's weightless additive pulse ribbon on its own MID (driven to 0.0 while cloaked)
        // so inner FX ribbons never render translucent ghost quads inside the cloaked weapon.
        if (Slot == PulseSlot)
            continue;
        Mesh->SetMaterial(Slot, TargetMID);
    }

    // Suppress ground shadows while optically invisible (restored verbatim on uncloak).
    Mesh->SetCastShadow(false);
    Mesh->bCastHiddenShadow = false;
    Mesh->MarkRenderStateDirty();

    CloakedMeshes.Add(MoveTemp(Rec));
}

void UHK416SilentHunterPulseComponent::ApplyCloakVisuals()
{
    if (IsDedicatedServerComponent(this) || !GetOwner())
        return;

    if (!IsValid(CloakBaseMaterial))
        CloakBaseMaterial = Cast<UMaterialInterface>(StaticLoadObject(
            UMaterialInterface::StaticClass(), nullptr, HK416SilentHunter::CloakMaterialPath));
    if (!IsValid(CloakBaseMaterial))
        return;

    if (!IsValid(CloakMID_1P))
    {
        CloakMID_1P = UMaterialInstanceDynamic::Create(CloakBaseMaterial, this);
        if (CloakMID_1P)
        {
            // Slightly higher 1P edge readability so owner clearly sees ghostly hands/sights while aiming
            CloakMID_1P->SetScalarParameterValue(ParamCenterOpacity, 0.085f);
            CloakMID_1P->SetScalarParameterValue(ParamRimOpacity, 0.28f);
            CloakMID_1P->SetScalarParameterValue(ParamJellyIOR, 1.024f);
            CloakMID_1P->SetScalarParameterValue(ParamCloakAmount, CloakBlend);
        }
    }
    if (!IsValid(CloakMID_3P))
    {
        CloakMID_3P = UMaterialInstanceDynamic::Create(CloakBaseMaterial, this);
        if (CloakMID_3P)
        {
            // Exact Mimic Crystal (拟态魔晶) optical camouflage opacity & refraction in 3P
            CloakMID_3P->SetScalarParameterValue(ParamCenterOpacity, 0.025f);
            CloakMID_3P->SetScalarParameterValue(ParamRimOpacity, 0.16f);
            CloakMID_3P->SetScalarParameterValue(ParamJellyIOR, 1.028f);
            CloakMID_3P->SetScalarParameterValue(ParamCloakAmount, CloakBlend);
        }
    }
    if (!IsValid(CloakMID_1P) || !IsValid(CloakMID_3P))
        return;

    bCloakVisualsApplied = true;
    RefreshCloakedMeshes();
}

void UHK416SilentHunterPulseComponent::RefreshCloakedMeshes()
{
    if (!bCloakVisualsApplied || IsDedicatedServerComponent(this) || !GetOwner())
        return;

    // Prune any destroyed components
    CloakedMeshes.RemoveAll([](const FHK416CloakedMeshRecord& R) { return !R.Comp.IsValid(); });
    HiddenGrooms.RemoveAll([](const FHK416HiddenGroomRecord& R) { return !R.Comp.IsValid(); });

    // Re-apply cloak if a recorded mesh had its materials rebuilt mid-stealth (e.g. outfit/weapon swap)
    for (FHK416CloakedMeshRecord& Rec : CloakedMeshes)
    {
        UMeshComponent* Mesh = Rec.Comp.Get();
        if (!IsValid(Mesh))
            continue;
        UMaterialInstanceDynamic* TargetMID = Rec.bFirstPerson ? CloakMID_1P.Get() : CloakMID_3P.Get();
        const auto* SkelComp = Cast<USkeletalMeshComponent>(Mesh);
        const int32 PulseSlot = (SkelComp && HK416SilentHunter::InstalledOn(SkelComp))
            ? FindPulseSlotIndex(SkelComp) : INDEX_NONE;
        const int32 NumMats = Mesh->GetNumMaterials();
        bool bNeedsRecloak = false;
        for (int32 Slot = 0; Slot < NumMats; ++Slot)
        {
            if (Slot == PulseSlot)
                continue;
            if (Mesh->GetMaterial(Slot) != TargetMID)
            {
                bNeedsRecloak = true;
                break;
            }
        }
        if (bNeedsRecloak)
        {
            // Capture the freshly-assigned real overrides before re-applying cloak MID!
            TArray<TObjectPtr<UMaterialInterface>> FreshOverrides = Mesh->OverrideMaterials;
            for (int32 Slot = 0; Slot < FreshOverrides.Num(); ++Slot)
            {
                if (FreshOverrides[Slot] == CloakMID_1P || FreshOverrides[Slot] == CloakMID_3P)
                    FreshOverrides[Slot] = Rec.SavedOverrides.IsValidIndex(Slot) ? Rec.SavedOverrides[Slot] : nullptr;
            }
            Rec.SavedOverrides = MoveTemp(FreshOverrides);
            for (int32 Slot = 0; Slot < NumMats; ++Slot)
            {
                if (Slot == PulseSlot)
                    continue;
                Mesh->SetMaterial(Slot, TargetMID);
            }
            Mesh->SetCastShadow(false);
            Mesh->bCastHiddenShadow = false;
            Mesh->MarkRenderStateDirty();
        }
    }

    // Discover any newly attached 1P/3P weapon, attachment, outfit, or groom components
    TInlineComponentArray<UPrimitiveComponent*> Primitives(GetOwner());
    for (UPrimitiveComponent* Prim : Primitives)
    {
        if (!IsValid(Prim) || !Prim->IsRegistered())
            continue;
        if (IsGroomPrimitive(Prim))
        {
            const bool bAlready = HiddenGrooms.ContainsByPredicate([Prim](const FHK416HiddenGroomRecord& R)
            { return R.Comp.Get() == Prim; });
            if (!bAlready)
            {
                FHK416HiddenGroomRecord GRec;
                GRec.Comp = Prim;
                GRec.bSavedHiddenInGame = Prim->bHiddenInGame;
                HiddenGrooms.Add(GRec);
                Prim->SetHiddenInGame(true);
            }
            continue;
        }
        if (auto* Mesh = Cast<UMeshComponent>(Prim))
            ApplyCloakToMeshComponent(Mesh);
    }

    if (const UWorld* W = GetWorld())
        NextCloakMeshScanTime = static_cast<float>(W->GetTimeSeconds()) + 0.15f;
}

void UHK416SilentHunterPulseComponent::RestoreCloakVisuals()
{
    if (!bCloakVisualsApplied && CloakedMeshes.IsEmpty() && HiddenGrooms.IsEmpty())
        return;

    for (const FHK416CloakedMeshRecord& Rec : CloakedMeshes)
    {
        UMeshComponent* Mesh = Rec.Comp.Get();
        if (!IsValid(Mesh))
            continue;
        Mesh->EmptyOverrideMaterials();
        for (int32 Slot = 0; Slot < Rec.SavedOverrides.Num(); ++Slot)
        {
            if (IsValid(Rec.SavedOverrides[Slot]))
                Mesh->SetMaterial(Slot, Rec.SavedOverrides[Slot]);
        }
        Mesh->SetCastShadow(Rec.bSavedCastShadow);
        Mesh->bCastHiddenShadow = Rec.bSavedCastHiddenShadow;
        Mesh->MarkRenderStateDirty();
    }
    CloakedMeshes.Reset();

    for (const FHK416HiddenGroomRecord& GRec : HiddenGrooms)
    {
        if (UPrimitiveComponent* Prim = GRec.Comp.Get(); IsValid(Prim))
            Prim->SetHiddenInGame(GRec.bSavedHiddenInGame);
    }
    HiddenGrooms.Reset();

    CloakBlend = 0.f;
    bCloakVisualsApplied = false;
    if (CloakMID_1P)
        CloakMID_1P->SetScalarParameterValue(ParamCloakAmount, 0.f);
    if (CloakMID_3P)
        CloakMID_3P->SetScalarParameterValue(ParamCloakAmount, 0.f);

    // Rebind pulse MID cleanly on next tick so HunterGlowState pushes immediately
    FirstPersonCache = FHK416PulseMIDCache();
    ThirdPersonCaches.Reset();
    bWorldMeshesDirty = true;
}

void UHK416SilentHunterPulseComponent::UpdateCloakFade(float DeltaTime, bool bTargetCloaked)
{
    if (bTargetCloaked && !bCloakVisualsApplied)
        ApplyCloakVisuals();
    if (!bCloakVisualsApplied)
        return;

    const float NextBlend = FMath::FInterpConstantTo(
        CloakBlend, bTargetCloaked ? 1.f : 0.f, DeltaTime, 1.f / FMath::Max(0.01f, CloakFadeSeconds));
    if (FMath::Abs(NextBlend - CloakBlend) > 0.001f)
    {
        CloakBlend = NextBlend;
        if (CloakMID_1P)
            CloakMID_1P->SetScalarParameterValue(ParamCloakAmount, CloakBlend);
        if (CloakMID_3P)
            CloakMID_3P->SetScalarParameterValue(ParamCloakAmount, CloakBlend);
    }

    if (!bTargetCloaked && CloakBlend <= 0.001f)
        RestoreCloakVisuals();
}

UMaterialInterface* UHK416SilentHunterPulseComponent::ResolveUncloakedMaterial(
    const UMeshComponent* Mesh, int32 Slot, UMaterialInterface* Fallback) const
{
    if (!Mesh || (Fallback != CloakMID_1P && Fallback != CloakMID_3P))
        return Fallback;

    for (const FHK416CloakedMeshRecord& Rec : CloakedMeshes)
    {
        if (Rec.Comp.Get() == Mesh)
        {
            if (Rec.SavedOverrides.IsValidIndex(Slot) && IsValid(Rec.SavedOverrides[Slot])
                && Rec.SavedOverrides[Slot] != CloakMID_1P && Rec.SavedOverrides[Slot] != CloakMID_3P)
                return Rec.SavedOverrides[Slot];
            break;
        }
    }

    if (const auto* Skel = Cast<USkeletalMeshComponent>(Mesh))
    {
        if (const USkeletalMesh* Asset = Skel->GetSkeletalMeshAsset(); Asset && Asset->GetMaterials().IsValidIndex(Slot))
            return Asset->GetMaterials()[Slot].MaterialInterface;
    }
    else if (const auto* StaticComp = Cast<UStaticMeshComponent>(Mesh))
    {
        if (const UStaticMesh* Asset = StaticComp->GetStaticMesh())
            return Asset->GetMaterial(Slot);
    }
    return Fallback;
}

void UHK416SilentHunterPulseComponent::NotifyShot()
{
    if (IsDedicatedServerComponent(this))
        return;

    if (ShotWavePos < -0.5f || ShotWavePos >= 0.52f)
    {
        ShotWavePos = -0.06f;
        ShotSurge = 1.0f;
    }
    else
    {
        ShotSurge = FMath::Min(1.35f, ShotSurge + 0.45f);
        ShotWavePos += 0.08f;
    }

    bWorldMeshesDirty = true;
    SetComponentTickInterval(0.f);
    SetComponentTickEnabled(true);
}

void UHK416SilentHunterPulseComponent::NotifyWorldWeaponChanged()
{
    if (IsDedicatedServerComponent(this))
        return;

    FirstPersonCache = FHK416PulseMIDCache();
    ThirdPersonCaches.Reset();
    CachedWorldMeshes.Reset();
    bWorldMeshesDirty = true;
    RefreshCachedWorldMeshes();
    if (bCloakVisualsApplied)
        RefreshCloakedMeshes();

    const auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
    const bool bLocal1P = Char && Char->IsLocallyControlled() && HK416SilentHunter::InstalledOn(Char->AKMViewmodel);
    if (bLocal1P || bLocalEquipped || State.bEquipped || bCloakVisualsApplied || ShotSurge > 0.001f
        || IsStealthed() || IsCooldownActive() || IsEmergenceActive())
    {
        SetComponentTickInterval(0.f);
        SetComponentTickEnabled(true);
    }
    else
    {
        SetComponentTickEnabled(false);
    }
}

void UHK416SilentHunterPulseComponent::HandleOwnerDeath()
{
    if (GetOwner() && GetOwner()->HasAuthority())
    {
        const bool bWasActive = State.Charges > 0 || State.StealthEndServerTime > 0.
            || State.CooldownEndServerTime > 0. || State.EmergenceEndServerTime > 0.;
        State.Charges = 0;
        State.ChargeOwnerInstance.Reset();
        State.StealthEndServerTime = 0.;
        State.CooldownEndServerTime = 0.;
        State.EmergenceEndServerTime = 0.;
        State.LastTransitionCue = 0;
        bAuthorityLastEmergence = false;
        if (bWasActive)
        {
            ++State.Revision;
            GetOwner()->ForceNetUpdate();
        }
    }

    LocalPredictedStealthPendingUntil = 0.;
    LocalPredictedStealthUntil = 0.;
    LocalPredictedChargeDelta = 0;
    LocalPredictedBreakUntil = 0.;
    LocalPredictedEmergenceUntil = 0.;
    LocalPredictedCooldownUntil = 0.;
    ShotWavePos = -1.f;
    ShotSurge = 0.f;
    CurrentHunterGlow = HK416SilentHunter::GlowStateCooldown;

    RestoreCloakVisuals();

    if (FirstPersonCache.PulseMID)
    {
        FirstPersonCache.PulseMID->SetScalarParameterValue(ParamShotWavePos, -1.f);
        FirstPersonCache.PulseMID->SetScalarParameterValue(ParamShotSurge, 0.f);
        FirstPersonCache.PulseMID->SetScalarParameterValue(ParamAdsDim, 1.f);
        FirstPersonCache.PulseMID->SetScalarParameterValue(ParamHunterGlowState, HK416SilentHunter::GlowStateCooldown);
    }
    for (FHK416PulseMIDCache& Cache : ThirdPersonCaches)
    {
        if (Cache.PulseMID)
        {
            Cache.PulseMID->SetScalarParameterValue(ParamShotWavePos, -1.f);
            Cache.PulseMID->SetScalarParameterValue(ParamShotSurge, 0.f);
            Cache.PulseMID->SetScalarParameterValue(ParamAdsDim, 1.f);
            Cache.PulseMID->SetScalarParameterValue(ParamHunterGlowState, HK416SilentHunter::GlowStateCooldown);
        }
    }

    NotifyStatusTilesIfChanged(true);
    SetComponentTickEnabled(false);
}

void UHK416SilentHunterPulseComponent::RefreshCachedWorldMeshes()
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
        if (Skel && Skel != Char->AKMViewmodel && HK416SilentHunter::InstalledOn(Skel))
            CachedWorldMeshes.Add(Skel);
    }

    if (const UWorld* W = GetWorld())
        NextWorldMeshScanTime = static_cast<float>(W->GetTimeSeconds()) + 1.5f;
}

void UHK416SilentHunterPulseComponent::PushParametersToMesh(
    USkeletalMeshComponent* Mesh, FHK416PulseMIDCache& Cache,
    float InShotWavePos, float InShotSurge, float InAdsDim, float InHunterGlow)
{
    if (!IsValid(Mesh) || !HK416SilentHunter::InstalledOn(Mesh))
        return;

    bool bFreshCache = false;
    const bool bDetached = Cache.Mesh.Get() != Mesh
        || Cache.PulseSlotIndex == INDEX_NONE
        || !IsValid(Cache.PulseMID)
        || Mesh->GetMaterial(Cache.PulseSlotIndex) != Cache.PulseMID;

    if (bDetached)
    {
        Cache = FHK416PulseMIDCache();
        Cache.Mesh = Mesh;
        Cache.PulseSlotIndex = FindPulseSlotIndex(Mesh);
        if (Cache.PulseSlotIndex == INDEX_NONE)
            return;

        UMaterialInterface* Cur = Mesh->GetMaterial(Cache.PulseSlotIndex);
        if (!Cur || Cur == CloakMID_1P || Cur == CloakMID_3P)
            return;
        if (auto* Existing = Cast<UMaterialInstanceDynamic>(Cur))
            Cache.PulseMID = Existing;
        else
            Cache.PulseMID = Mesh->CreateDynamicMaterialInstance(Cache.PulseSlotIndex, Cur);
        bFreshCache = true;
    }

    if (!IsValid(Cache.PulseMID))
        return;

    if (bFreshCache || FMath::Abs(InShotWavePos - Cache.LastShotWavePos) > 0.002f)
    {
        Cache.PulseMID->SetScalarParameterValue(ParamShotWavePos, InShotWavePos);
        Cache.LastShotWavePos = InShotWavePos;
    }
    if (bFreshCache || FMath::Abs(InShotSurge - Cache.LastShotSurge) > 0.002f)
    {
        Cache.PulseMID->SetScalarParameterValue(ParamShotSurge, InShotSurge);
        Cache.LastShotSurge = InShotSurge;
    }
    if (bFreshCache || FMath::Abs(InAdsDim - Cache.LastAdsDim) > 0.002f)
    {
        Cache.PulseMID->SetScalarParameterValue(ParamAdsDim, InAdsDim);
        Cache.LastAdsDim = InAdsDim;
    }
    if (bFreshCache || FMath::Abs(InHunterGlow - Cache.LastHunterGlow) > 0.004f)
    {
        Cache.PulseMID->SetScalarParameterValue(ParamHunterGlowState, InHunterGlow);
        Cache.LastHunterGlow = InHunterGlow;
    }
}

void UHK416SilentHunterPulseComponent::TickAuthorityState(double Now)
{
    if (!GetOwner() || !GetOwner()->HasAuthority())
        return;

    bool bStateChanged = false;
    bool bStatsNeedRefresh = false;

    if (State.StealthEndServerTime > 0. && Now >= State.StealthEndServerTime)
    {
        // Natural 10s Stealth expiry (no new "现身" buff; let any prior "现身" expire on its own clock)
        State.StealthEndServerTime = 0.;
        State.LastTransitionCue = 3; // NaturalFade
        bStateChanged = true;
        bStatsNeedRefresh = true;
    }

    if (State.CooldownEndServerTime > 0. && Now >= State.CooldownEndServerTime)
    {
        State.CooldownEndServerTime = 0.;
        if (State.LastTransitionCue != 3)
            State.LastTransitionCue = 0;
        bStateChanged = true;
    }

    const bool bNowEmergence = State.EmergenceEndServerTime > Now;
    if (bAuthorityLastEmergence && !bNowEmergence)
    {
        State.EmergenceEndServerTime = 0.;
        bAuthorityLastEmergence = false;
        bStatsNeedRefresh = true;
        bStateChanged = true;
    }
    else
    {
        bAuthorityLastEmergence = bNowEmergence;
    }

    if (bStateChanged)
    {
        ++State.Revision;
        GetOwner()->ForceNetUpdate();
        if (!IsDedicatedServerComponent(this))
            OnRep_State();
    }
    if (bStatsNeedRefresh)
        RefreshCharacterStats();
}

void UHK416SilentHunterPulseComponent::TickComponent(
    float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction)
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

    const double ServerNow = ServerClock();
    if (Char->HasAuthority())
        TickAuthorityState(ServerNow);

    // Dedicated Server runs authoritative state machine ONLY — zero MIDs, zero cloak visuals, zero audio!
    if (IsDedicatedServerComponent(this))
    {
        const bool bKeepServerTick = State.StealthEndServerTime > ServerNow
            || State.CooldownEndServerTime > ServerNow
            || State.EmergenceEndServerTime > ServerNow;
        if (!bKeepServerTick)
            SetComponentTickEnabled(false);
        return;
    }

    // Client-side: clear expired local prediction and refresh stats/HUD tiles
    const bool bPrevEmergence = bLastNotifiedEmergence;
    const bool bPrevStealth = bLastNotifiedStealth;
    NotifyStatusTilesIfChanged(false);
    if (!Char->HasAuthority() && ((bPrevEmergence && !bLastNotifiedEmergence) || (bPrevStealth && !bLastNotifiedStealth)))
        RefreshCharacterStats();

    // 1) Update 1P + 3P Mimic Crystal Cloak fade & dynamic mesh tracking
    const bool bStealthNow = IsStealthed();
    UpdateCloakFade(DeltaTime, bStealthNow);
    const float Now = static_cast<float>(Char->GetWorld()->GetTimeSeconds());
    if (bCloakVisualsApplied && Now >= NextCloakMeshScanTime)
        RefreshCloakedMeshes();

    // 2) Update Silent Hunter weapon orange pulse glow:
    //    - Stealth: 0.0 (cloaked off)
    //    - Armed & Ready to press G (Charges > 0 && !CD): 1.65 (heightened blazing orange)
    //    - 0 Charges or 5s CD active: 0.24 (dimmed dormant amber)
    if (bWorldMeshesDirty || Now >= NextWorldMeshScanTime)
        RefreshCachedWorldMeshes();

    if (ShotWavePos >= -0.5f)
    {
        ShotWavePos += DeltaTime * 5.6f;
        if (ShotWavePos > 1.45f)
            ShotWavePos = -1.f;
    }
    if (ShotSurge > 0.f)
        ShotSurge = FMath::Max(0.f, ShotSurge - DeltaTime * 3.1f);

    const float TargetHunterGlow = bStealthNow
        ? HK416SilentHunter::GlowStateStealth
        : (IsHunterReady() ? HK416SilentHunter::GlowStateReady : HK416SilentHunter::GlowStateCooldown);
    CurrentHunterGlow = FMath::FInterpTo(CurrentHunterGlow, TargetHunterGlow, DeltaTime, 6.5f);
    if (FMath::Abs(CurrentHunterGlow - TargetHunterGlow) < 0.005f)
        CurrentHunterGlow = TargetHunterGlow;

    const float AdsAlpha = Char->IsLocallyControlled() ? FMath::Clamp(Char->GetWeaponADSFactor(), 0.f, 1.f) : 0.f;
    const float AdsDim1P = FMath::Lerp(1.0f, 0.44f, AdsAlpha);

    bool bLocal1PActive = false;
    if (Char->IsLocallyControlled() && Char->bInventoryWeaponReady && HK416SilentHunter::InstalledOn(Char->AKMViewmodel))
    {
        PushParametersToMesh(Char->AKMViewmodel, FirstPersonCache, ShotWavePos, ShotSurge, AdsDim1P, CurrentHunterGlow);
        bLocal1PActive = true;
    }

    if (ThirdPersonCaches.Num() != CachedWorldMeshes.Num())
        ThirdPersonCaches.SetNum(CachedWorldMeshes.Num());

    for (int32 i = 0; i < CachedWorldMeshes.Num(); ++i)
    {
        USkeletalMeshComponent* WM = CachedWorldMeshes[i].Get();
        if (IsValid(WM) && HK416SilentHunter::InstalledOn(WM))
            PushParametersToMesh(WM, ThirdPersonCaches[i], ShotWavePos, ShotSurge, 1.0f, CurrentHunterGlow);
    }

    // Auto-sleep tick on remote 3P peers once transitions, cloak, timers, and shot waves settle!
    const bool bShotActive = ShotSurge > 0.001f || ShotWavePos >= -0.5f;
    const bool bGlowSettling = FMath::Abs(CurrentHunterGlow - TargetHunterGlow) > 0.005f;
    const bool bAnyTimer = bStealthNow || IsEmergenceActive() || IsCooldownActive() || bCloakVisualsApplied;
    if (!bLocal1PActive && !bLocalEquipped && !bShotActive && !bGlowSettling && !bAnyTimer)
        SetComponentTickEnabled(false);
}

void UHK416SilentHunterPulseComponent::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
    RestoreCloakVisuals();
    FirstPersonCache = FHK416PulseMIDCache();
    ThirdPersonCaches.Reset();
    CachedWorldMeshes.Reset();
    Super::EndPlay(EndPlayReason);
}
